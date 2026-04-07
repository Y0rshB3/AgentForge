"""Hooks que generan notificaciones automáticas al emitirse eventos del pipeline."""

import logging

from agentforge.db.engine import async_session
from agentforge.db.models.notification import Notification, NotificationType
from agentforge.hooks.events import Event, event_bus

logger = logging.getLogger(__name__)

EVENT_TO_NOTIFICATION = {
    Event.TASK_COMPLETED: (NotificationType.task_completed, "Task completed"),
    Event.TASK_FAILED: (NotificationType.task_failed, "Task failed"),
    Event.PR_CREATED: (NotificationType.pr_created, "Pull request created"),
    Event.AUDIT_BLOCKED: (NotificationType.audit_blocked, "Audit blocked"),
    Event.SCAN_COMPLETED: (NotificationType.scan_completed, "RAG scan completed"),
}


async def _create_notification(data: dict) -> None:
    event_name = data.get("event", "")
    event = None
    for e in EVENT_TO_NOTIFICATION:
        if e.value == event_name:
            event = e
            break
    if not event:
        return

    user_id = data.get("user_id")
    if not user_id:
        return

    ntype, default_title = EVENT_TO_NOTIFICATION[event]
    title = data.get("title", default_title)
    message = data.get("message", data.get("summary", ""))
    link = data.get("link")

    try:
        async with async_session() as db:
            notif = Notification(
                user_id=user_id,
                type=ntype,
                title=title,
                message=message,
                link=link,
            )
            db.add(notif)
            await db.commit()
            logger.debug("Notification created: %s for user %s", ntype.value, str(user_id)[:8])
    except Exception:
        logger.exception("Failed to create notification")


def register_notification_hooks() -> None:
    for event in EVENT_TO_NOTIFICATION:
        event_bus.register(event, _create_notification)
    logger.info("Notification hooks registered for %d events", len(EVENT_TO_NOTIFICATION))
