import logging

from telegram import Bot

from agentforge.config import settings

logger = logging.getLogger(__name__)

_bot: Bot | None = None


def _get_bot() -> Bot:
    global _bot
    if _bot is None:
        _bot = Bot(token=settings.telegram_bot_token)
    return _bot


async def notify_task_started(chat_id: str, task_id: str, branch: str) -> None:
    if not settings.telegram_bot_token:
        return
    bot = _get_bot()
    await bot.send_message(
        chat_id=int(chat_id),
        text=f"🔧 Tarea `{task_id[:8]}...` iniciada\nRama: `{branch}`",
        parse_mode="Markdown",
    )


async def notify_task_completed(chat_id: str, task_id: str, pr_url: str) -> None:
    if not settings.telegram_bot_token:
        return
    bot = _get_bot()
    await bot.send_message(
        chat_id=int(chat_id),
        text=f"✅ Tarea `{task_id[:8]}...` completada!\nPR: {pr_url}",
        parse_mode="Markdown",
    )


async def notify_task_failed(chat_id: str, task_id: str, error: str) -> None:
    if not settings.telegram_bot_token:
        return
    bot = _get_bot()
    await bot.send_message(
        chat_id=int(chat_id),
        text=f"❌ Tarea `{task_id[:8]}...` falló\nError: {error[:200]}",
        parse_mode="Markdown",
    )
