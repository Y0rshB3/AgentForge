"""WebSocket endpoint para workers remotos (CLI).

El CLI se conecta aquí como worker. Cuando hay tareas pendientes,
el API envía la tarea al worker conectado para que la ejecute
en la máquina local del usuario.

Flujo:
1. CLI hace: ws://api/ws/worker?token=JWT
2. API valida token y registra el worker
3. Cuando hay tareas pendientes → envía al worker
4. Worker ejecuta localmente → reporta resultado
"""

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from agentforge.auth.jwt import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(tags=["worker-ws"])

# Workers conectados: {worker_id: WebSocket}
_workers: dict[str, WebSocket] = {}


@router.websocket("/ws/worker")
async def worker_websocket(websocket: WebSocket, token: str = ""):
    """WebSocket para workers remotos (CLI)."""
    # Validar token
    try:
        payload = verify_token(token)
        user_id = payload.sub
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    await websocket.accept()
    worker_id = f"worker-{user_id[:8]}"
    _workers[worker_id] = websocket

    logger.info("Worker connected: %s", worker_id)

    try:
        # Loop: escuchar mensajes del worker y asignar tareas
        while True:
            try:
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                data = json.loads(msg)

                if data.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))

                elif data.get("type") == "task_result":
                    logger.info("Worker %s completed task: %s", worker_id, data.get("task_id", ""))
                    # Actualizar DB con resultado
                    await _handle_task_result(data)

            except TimeoutError:
                # Enviar heartbeat
                await websocket.send_text(json.dumps({"type": "heartbeat"}))

                # Buscar tareas pendientes para asignar
                task = await _get_pending_task()
                if task:
                    await websocket.send_text(json.dumps({
                        "type": "task_assigned",
                        "task_id": task["id"],
                        "title": task["title"],
                        "description": task["description"],
                        "project_id": task["project_id"],
                    }))

    except WebSocketDisconnect:
        pass
    finally:
        _workers.pop(worker_id, None)
        logger.info("Worker disconnected: %s", worker_id)


async def _get_pending_task() -> dict | None:
    """Busca una tarea pendiente para asignar a un worker."""
    from sqlalchemy import select

    from agentforge.db.engine import async_session
    from agentforge.db.models.task import Task, TaskStatus

    try:
        async with async_session() as db:
            result = await db.execute(
                select(Task)
                .where(Task.status == TaskStatus.PENDING)
                .order_by(Task.created_at)
                .limit(1)
            )
            task = result.scalar_one_or_none()
            if task:
                task.status = TaskStatus.IN_PROGRESS
                await db.commit()
                return {
                    "id": str(task.id),
                    "title": task.title,
                    "description": task.description,
                    "project_id": str(task.project_id),
                }
    except Exception:
        logger.debug("Error fetching pending task")
    return None


async def _handle_task_result(data: dict):
    """Procesa el resultado de una tarea ejecutada por un worker remoto."""
    from sqlalchemy import select

    from agentforge.db.engine import async_session
    from agentforge.db.models.task import Task, TaskStatus

    task_id = data.get("task_id", "")
    success = data.get("success", False)

    try:
        async with async_session() as db:
            result = await db.execute(select(Task).where(Task.id == task_id))
            task = result.scalar_one_or_none()
            if task:
                task.status = TaskStatus.COMPLETED if success else TaskStatus.FAILED
                task.pr_url = data.get("pr_url", "")
                task.branch_name = data.get("branch_name", "")
                task.total_tokens = data.get("tokens_used", 0)
                task.error_message = data.get("error")
                await db.commit()
    except Exception:
        logger.exception("Error updating task result: %s", task_id)


def get_connected_workers() -> list[str]:
    """Retorna IDs de workers conectados."""
    return list(_workers.keys())
