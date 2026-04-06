import logging

from fastapi import APIRouter, Request

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

logger = logging.getLogger(__name__)


@router.post("/clickup")
async def clickup_webhook(request: Request):
    """Recibe webhooks de ClickUp cuando cambia el estado de una tarea.

    Eventos soportados:
    - taskStatusUpdated: cuando una tarea cambia a 'Para hacer', dispara el pipeline
    - taskCreated: cuando se crea una tarea asignada al equipo de agentes
    """
    payload = await request.json()
    event = payload.get("event")
    task_id = payload.get("task_id")

    logger.info("ClickUp webhook received: event=%s task=%s", event, task_id)

    if event == "taskStatusUpdated":
        history_items = payload.get("history_items", [])
        for item in history_items:
            if item.get("field") == "status":
                new_status = item.get("after", {}).get("status", "")
                if new_status.lower() in ("to do", "para hacer", "open"):
                    logger.info("Task %s moved to '%s', triggering pipeline", task_id, new_status)
                    # TODO: crear tarea en AgentForge y publicar en Redis

    return {"ok": True}


@router.post("/gitlab")
async def gitlab_webhook(request: Request):
    """Recibe webhooks de GitLab para eventos de merge requests."""
    payload = await request.json()
    event_type = payload.get("object_kind")
    logger.info("GitLab webhook received: %s", event_type)
    return {"ok": True}


@router.post("/bitbucket")
async def bitbucket_webhook(request: Request):
    """Recibe webhooks de Bitbucket para eventos de pull requests."""
    await request.json()
    logger.info("Bitbucket webhook received")
    return {"ok": True}
