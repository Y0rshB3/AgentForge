"""WebSocket endpoint para streaming en tiempo real de logs de agentes.

El dashboard se conecta a /api/v1/ws/tasks/{task_id} y recibe eventos
del pipeline conforme ocurren: agent_started, agent_completed, tokens, etc.
"""

import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from agentforge.hooks.events import Event, event_bus

router = APIRouter(tags=["websocket"])

logger = logging.getLogger(__name__)

# Conexiones activas por task_id
_connections: dict[str, list[WebSocket]] = {}


async def _broadcast(task_id: str, data: dict) -> None:
    """Envía data a todos los WebSocket conectados a un task_id."""
    sockets = _connections.get(task_id, [])
    dead = []
    for ws in sockets:
        try:
            await ws.send_text(json.dumps(data))
        except Exception:
            dead.append(ws)
    for ws in dead:
        sockets.remove(ws)


# Registrar hooks que broadcastean a WebSocket
async def _on_agent_started(data: dict) -> None:
    task_id = data.get("task_id", "")
    if task_id:
        await _broadcast(task_id, {
            "type": "agent_started",
            "agent": data.get("agent_type"),
            "subtask_id": data.get("subtask_id"),
            "title": data.get("title"),
        })


async def _on_agent_completed(data: dict) -> None:
    task_id = data.get("task_id", "")
    if task_id:
        await _broadcast(task_id, {
            "type": "agent_completed",
            "agent": data.get("agent_type"),
            "subtask_id": data.get("subtask_id"),
            "summary": data.get("summary"),
            "tokens": data.get("tokens_used", 0),
        })


async def _on_agent_failed(data: dict) -> None:
    task_id = data.get("task_id", "")
    if task_id:
        await _broadcast(task_id, {
            "type": "agent_failed",
            "agent": data.get("agent_type"),
            "error": data.get("error"),
        })


async def _on_audit(data: dict) -> None:
    task_id = data.get("task_id", "")
    if task_id:
        event_type = data.get("event", "")
        await _broadcast(task_id, {
            "type": "audit_passed" if "passed" in event_type else "audit_blocked",
            "summary": data.get("summary"),
        })


async def _on_pr_created(data: dict) -> None:
    task_id = data.get("task_id", "")
    if task_id:
        await _broadcast(task_id, {
            "type": "pr_created",
            "pr_url": data.get("pr_url"),
            "pr_number": data.get("pr_number"),
        })


def register_ws_hooks() -> None:
    """Registra los hooks de WebSocket en el event bus. Llamar una vez al startup."""
    event_bus.register(Event.AGENT_STARTED, _on_agent_started)
    event_bus.register(Event.AGENT_COMPLETED, _on_agent_completed)
    event_bus.register(Event.AGENT_FAILED, _on_agent_failed)
    event_bus.register(Event.AUDIT_PASSED, _on_audit)
    event_bus.register(Event.AUDIT_BLOCKED, _on_audit)
    event_bus.register(Event.PR_CREATED, _on_pr_created)
    logger.info("WebSocket hooks registered")


@router.websocket("/ws/tasks/{task_id}")
async def task_websocket(websocket: WebSocket, task_id: str, token: str = ""):
    """WebSocket para recibir eventos en tiempo real de una tarea. Requiere JWT."""
    from agentforge.auth.jwt import verify_token

    try:
        verify_token(token)
    except Exception:
        await websocket.close(code=4001, reason="Authentication required")
        return

    # Connection limits to prevent DoS
    max_per_task = 10
    if task_id in _connections and len(_connections[task_id]) >= max_per_task:
        await websocket.close(code=4008, reason="Too many connections for this task")
        return

    await websocket.accept()

    if task_id not in _connections:
        _connections[task_id] = []
    _connections[task_id].append(websocket)

    logger.info("WebSocket connected for task %s (total: %d)", task_id, len(_connections[task_id]))

    try:
        while True:
            # Mantener conexión viva, el cliente puede enviar pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if task_id in _connections and websocket in _connections[task_id]:
            _connections[task_id].remove(websocket)
            if not _connections[task_id]:
                del _connections[task_id]
        logger.info("WebSocket disconnected for task %s", task_id)
