"""WebSocket endpoint para workers remotos (CLI).

Flujo:
1. CLI hace: ws://api/ws/worker?token=JWT
2. API valida token y registra el worker
3. Cuando hay tareas pendientes → envía al worker
4. Worker ejecuta localmente → reporta resultado
"""

import asyncio
import json
import logging
import time

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from agentforge.auth.jwt import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(tags=["worker-ws"])

# Workers conectados: {worker_id: {ws, user_id, connected_at, hostname, status}}
_workers: dict[str, dict] = {}


@router.websocket("/ws/worker")
async def worker_websocket(websocket: WebSocket, token: str = ""):
    """WebSocket para workers remotos (CLI)."""
    try:
        payload = verify_token(token)
        user_id = payload.sub
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    import secrets as _secrets

    await websocket.accept()
    worker_id = f"worker-{user_id[:8]}-{_secrets.token_hex(4)}"
    _workers[worker_id] = {
        "ws": websocket,
        "user_id": user_id,
        "connected_at": time.time(),
        "hostname": "",
        "status": "idle",
        "tasks_completed": 0,
    }

    logger.info("Worker connected: %s", worker_id)

    try:
        while True:
            try:
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                data = json.loads(msg)

                msg_type = data.get("type", "")

                if msg_type == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))

                elif msg_type == "worker_info":
                    _workers[worker_id]["hostname"] = data.get("hostname", "")

                elif msg_type == "task_result":
                    logger.info("Worker %s completed task: %s", worker_id, data.get("task_id", ""))
                    _workers[worker_id]["status"] = "idle"
                    _workers[worker_id]["tasks_completed"] += 1
                    await _handle_task_result(data)

                elif msg_type == "scan_result":
                    logger.info("Worker %s scan result: %s", worker_id, data.get("success"))
                    _workers[worker_id]["status"] = "idle"

                elif msg_type in ("task_started", "planning", "context_loaded",
                                  "agent_started", "agent_completed", "agent_failed",
                                  "thinking", "code_generated", "task_completed", "task_failed"):
                    # Reenviar eventos de ejecución al dashboard via WebSocket de tarea
                    from agentforge.api.v1.ws import _broadcast
                    task_id = data.get("task_id", "")
                    if task_id:
                        await _broadcast(task_id, data)
                    logger.debug("Forwarded %s for task %s", msg_type, task_id[:8] if task_id else "?")

            except TimeoutError:
                await websocket.send_text(json.dumps({"type": "heartbeat"}))

                task = await _get_pending_task()
                if task:
                    _workers[worker_id]["status"] = "busy"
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


# ─── REST endpoints para gestionar workers ───────────────────────────

@router.get("/workers", tags=["workers"])
async def list_workers():
    """Lista workers conectados con su estado."""
    now = time.time()
    result = []
    for wid, info in _workers.items():
        uptime = int(now - info["connected_at"])
        hours, remainder = divmod(uptime, 3600)
        minutes, seconds = divmod(remainder, 60)
        result.append({
            "id": wid,
            "user_id": info["user_id"][:8] + "...",
            "hostname": info.get("hostname", "unknown"),
            "status": info["status"],
            "connected_at": info["connected_at"],
            "uptime": f"{hours}h {minutes}m {seconds}s",
            "tasks_completed": info["tasks_completed"],
        })
    return result


@router.delete("/workers/{worker_id}", tags=["workers"])
async def disconnect_worker(worker_id: str):
    """Desconecta un worker remotamente."""
    info = _workers.get(worker_id)
    if not info:
        raise HTTPException(404, "Worker not found")
    import contextlib
    with contextlib.suppress(Exception):
        await info["ws"].close(code=1000, reason="Disconnected by admin")
    _workers.pop(worker_id, None)
    return {"message": f"Worker {worker_id} disconnected"}


# ─── Helpers ─────────────────────────────────────────────────────────

async def _get_pending_task() -> dict | None:
    from sqlalchemy import text

    from agentforge.db.engine import async_session

    try:
        async with async_session() as db:
            # Atomic: SELECT FOR UPDATE SKIP LOCKED prevents double-assignment
            result = await db.execute(
                text(
                    "UPDATE tasks SET status = 'in_progress', updated_at = now() "
                    "WHERE id = ("
                    "  SELECT id FROM tasks WHERE status = 'pending' "
                    "  ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED"
                    ") RETURNING id, title, description, project_id"
                )
            )
            row = result.fetchone()
            await db.commit()
            if row:
                return {
                    "id": str(row.id),
                    "title": row.title,
                    "description": row.description or "",
                    "project_id": str(row.project_id),
                }
    except Exception:
        logger.debug("Error fetching pending task")
    return None


async def _handle_task_result(data: dict):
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
                # Success → review (not completed — user must approve)
                # Failed → failed
                task.status = TaskStatus.REVIEW if success else TaskStatus.FAILED
                task.pr_url = data.get("pr_url", "")
                task.branch_name = data.get("branch_name", "")
                task.total_tokens = data.get("tokens_used", 0)
                task.error_message = data.get("error")
                if data.get("session_id"):
                    task.session_id = data["session_id"]
                    task.session_status = "paused"  # Keep session alive for resume
                await db.commit()
    except Exception:
        logger.exception("Error updating task result: %s", task_id)


def get_connected_workers() -> list[str]:
    return list(_workers.keys())


async def send_to_worker(message: dict) -> bool:
    """Envía un mensaje al primer worker disponible. Retorna True si se envió."""
    import json as _json

    for wid, info in _workers.items():
        if info["status"] == "idle":
            try:
                await info["ws"].send_text(_json.dumps(message))
                info["status"] = "busy"
                logger.info("Sent %s to worker %s", message.get("type"), wid)
                return True
            except Exception:
                logger.warning("Failed to send to worker %s", wid)
    # Si ninguno idle, enviar al primero que exista
    for wid, info in _workers.items():
        try:
            await info["ws"].send_text(_json.dumps(message))
            logger.info("Sent %s to worker %s (busy)", message.get("type"), wid)
            return True
        except Exception:
            logger.warning("Failed to send to worker %s", wid)
    return False
