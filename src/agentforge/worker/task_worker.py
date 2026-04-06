import asyncio
import contextlib
import logging
import signal

import redis.asyncio as aioredis
from sqlalchemy import select

from agentforge.config import settings
from agentforge.db.engine import async_session
from agentforge.db.models.execution import AgentType, Execution, ExecutionStatus
from agentforge.db.models.task import Task, TaskStatus

logger = logging.getLogger(__name__)

STREAM_KEY = "tasks:pending"
GROUP_NAME = "agentforge-workers"
CONSUMER_NAME = "worker-1"


class TaskWorker:
    """Consume tareas de Redis Streams y ejecuta el grafo del Agente Líder.

    Soporta graceful shutdown: al recibir SIGTERM/SIGINT, espera a que la
    tarea actual termine, marca tareas pendientes como failed, y cierra
    conexiones limpiamente.
    """

    def __init__(self):
        self._redis: aioredis.Redis | None = None
        self._running = True
        self._current_task_id: str | None = None
        self._shutdown_event = asyncio.Event()

    async def start(self):
        self._redis = aioredis.from_url(settings.redis_url, decode_responses=True)

        # Crear consumer group si no existe
        try:
            await self._redis.xgroup_create(STREAM_KEY, GROUP_NAME, id="0", mkstream=True)
            logger.info("Created consumer group %s", GROUP_NAME)
        except aioredis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise
            logger.info("Consumer group %s already exists", GROUP_NAME)

        logger.info("Worker started, listening on %s", STREAM_KEY)

        while self._running:
            try:
                messages = await self._redis.xreadgroup(
                    GROUP_NAME,
                    CONSUMER_NAME,
                    {STREAM_KEY: ">"},
                    count=1,
                    block=5000,
                )

                if not messages:
                    continue

                for _stream, entries in messages:
                    for msg_id, data in entries:
                        task_id = data.get("task_id", "")
                        if task_id:
                            self._current_task_id = task_id
                            await self._process_task(task_id)
                            self._current_task_id = None
                        await self._redis.xack(STREAM_KEY, GROUP_NAME, msg_id)

            except asyncio.CancelledError:
                break
            except Exception:
                logger.exception("Error processing message")
                await asyncio.sleep(2)

        await self._cleanup()

    async def _cleanup(self):
        """Limpieza al cerrar el worker: marca tarea actual como failed si existe."""
        logger.info("Worker shutting down, cleaning up...")

        # Si hay una tarea en progreso, marcarla como failed
        if self._current_task_id:
            logger.warning("Worker interrupted while processing task %s, marking as failed", self._current_task_id)
            try:
                async with async_session() as db:
                    result = await db.execute(select(Task).where(Task.id == self._current_task_id))
                    task = result.scalar_one_or_none()
                    if task and task.status == TaskStatus.IN_PROGRESS:
                        task.status = TaskStatus.FAILED
                        task.error_message = "Worker shutdown during processing"
                        await db.commit()

                    # Marcar ejecuciones running como failed
                    exec_result = await db.execute(
                        select(Execution).where(
                            Execution.task_id == self._current_task_id,
                            Execution.status == ExecutionStatus.RUNNING,
                        )
                    )
                    for execution in exec_result.scalars().all():
                        execution.status = ExecutionStatus.FAILED
                        execution.error_message = "Worker shutdown during processing"
                    await db.commit()
            except Exception:
                logger.exception("Failed to cleanup task %s during shutdown", self._current_task_id)

        # Cerrar conexión Redis
        if self._redis:
            with contextlib.suppress(Exception):
                await self._redis.aclose()

        logger.info("Worker cleanup complete")

    async def _process_task(self, task_id: str):
        logger.info("Processing task %s", task_id)

        async with async_session() as db:
            result = await db.execute(select(Task).where(Task.id == task_id))
            task = result.scalar_one_or_none()
            if not task:
                logger.error("Task %s not found", task_id)
                return

            # Actualizar estado
            task.status = TaskStatus.IN_PROGRESS
            await db.commit()

            # Cargar proyecto
            from agentforge.db.models.project import Project

            proj_result = await db.execute(select(Project).where(Project.id == task.project_id))
            project = proj_result.scalar_one_or_none()
            if not project:
                logger.error("Project not found for task %s", task_id)
                task.status = TaskStatus.FAILED
                task.error_message = "Project not found"
                await db.commit()
                return

            # Crear registro de ejecución
            execution = Execution(
                task_id=task.id,
                agent_type=AgentType.LEADER,
                status=ExecutionStatus.RUNNING,
                input_data={"title": task.title, "description": task.description},
            )
            db.add(execution)
            await db.commit()

        # Preparar workspace: clonar repo si no existe
        repo_name = project.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        workspace_path = f"{settings.workspace_dir}/{repo_name}"

        github_token = await self._get_project_token(str(project.id))
        if github_token:
            try:
                from agentforge.git.operations import GitOperations

                git_ops = GitOperations(settings.workspace_dir)
                workspace_path = str(git_ops.clone(
                    project.repo_url, project.default_branch, github_token,
                ))
                logger.info("Repo cloned/updated at %s", workspace_path)
            except Exception as e:
                logger.warning("Git clone failed, using existing workspace: %s", e)
        else:
            logger.info("No git token for project, assuming repo pre-cloned at %s", workspace_path)

        # Ejecutar el grafo del Leader
        from agentforge.agents.leader.graph import leader_graph

        initial_state = {
            "task_id": str(task.id),
            "task_title": task.title,
            "task_description": task.description,
            "project_id": str(project.id),
            "project_repo_url": project.repo_url,
            "project_branch": project.default_branch,
            "rag_context": "",
            "project_structure": "",
            "clarification_needed": False,
            "clarification_questions": [],
            "subtasks": [],
            "branch_name": "",
            "current_subtask_index": 0,
            "results": [],
            "audit_passed": False,
            "audit_summary": "",
            "workspace_path": workspace_path,
            "pr_url": "",
            "source_chat_id": task.source_chat_id or "",
            "messages": [],
            "tokens_used": 0,
            "error": None,
        }

        try:
            final_state = await leader_graph.ainvoke(initial_state)

            async with async_session() as db:
                result = await db.execute(select(Task).where(Task.id == task_id))
                task = result.scalar_one_or_none()
                exec_result = await db.execute(select(Execution).where(Execution.id == execution.id))
                execution = exec_result.scalar_one_or_none()

                if task and execution:
                    if final_state.get("error"):
                        task.status = TaskStatus.FAILED
                        task.error_message = final_state["error"]
                        execution.status = ExecutionStatus.FAILED
                        execution.error_message = final_state["error"]
                    else:
                        task.status = TaskStatus.COMPLETED
                        task.branch_name = final_state.get("branch_name", "")
                        task.pr_url = final_state.get("pr_url", "")
                        execution.status = ExecutionStatus.COMPLETED

                    task.total_tokens = final_state.get("tokens_used", 0)
                    task.llm_model_used = settings.default_model
                    execution.tokens_used = final_state.get("tokens_used", 0)
                    execution.output_data = {
                        "results": final_state.get("results", []),
                        "branch_name": final_state.get("branch_name", ""),
                        "audit_passed": final_state.get("audit_passed", False),
                        "audit_summary": final_state.get("audit_summary", ""),
                    }

                    await db.commit()

            logger.info("Task %s completed: error=%s", task_id, final_state.get("error"))

            # Notificar via Telegram si hay chat_id
            chat_id = final_state.get("source_chat_id")
            if chat_id:
                await self._notify_telegram(chat_id, task_id, final_state)

        except Exception as e:
            logger.exception("Task %s failed with exception", task_id)
            async with async_session() as db:
                result = await db.execute(select(Task).where(Task.id == task_id))
                task = result.scalar_one_or_none()
                if task:
                    task.status = TaskStatus.FAILED
                    task.error_message = str(e)
                    await db.commit()

    async def _get_project_token(self, project_id: str) -> str:
        """Obtiene el token de Git del proyecto (descifrado)."""
        try:
            from agentforge.db.models.credential import Credential
            from agentforge.utils.crypto import decrypt_value

            async with async_session() as db:
                result = await db.execute(
                    select(Credential).where(
                        Credential.project_id == project_id,
                        Credential.name == "github_token",
                    )
                )
                cred = result.scalar_one_or_none()
                if cred:
                    return decrypt_value(cred.encrypted_value)
        except Exception:
            logger.debug("No git token found for project %s", project_id)
        return ""

    async def _notify_telegram(self, chat_id: str, task_id: str, state: dict):
        try:
            from agentforge.telegram.notifications import (
                notify_task_completed,
                notify_task_failed,
            )

            if state.get("error"):
                await notify_task_failed(chat_id, task_id, state["error"])
            else:
                pr_url = state.get("pr_url", "No PR created")
                await notify_task_completed(chat_id, task_id, pr_url)
        except Exception:
            logger.warning("Failed to send Telegram notification for task %s", task_id)

    def stop(self):
        """Señal de parada: el worker termina su tarea actual y se cierra."""
        logger.info("Stop signal received, finishing current task...")
        self._running = False
        self._shutdown_event.set()


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    worker = TaskWorker()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, worker.stop)

    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())
