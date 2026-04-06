import logging

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from agentforge.config import settings

logger = logging.getLogger(__name__)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Comando /estado <task_id> — Consulta el estado de una tarea."""
    if not context.args:
        await update.message.reply_text(
            "Uso: `/estado <task_id>`",
            parse_mode="Markdown",
        )
        return

    task_id = context.args[0]

    try:
        async with httpx.AsyncClient(base_url=settings.api_base_url, timeout=15) as client:
            resp = await client.get(f"/api/v1/tasks/{task_id}")

        if resp.status_code == 404:
            await update.message.reply_text(f"❌ Tarea `{task_id[:8]}...` no encontrada", parse_mode="Markdown")
            return

        if resp.status_code != 200:
            await update.message.reply_text(f"❌ Error consultando tarea: {resp.status_code}")
            return

        task = resp.json()
        status_emoji = {
            "pending": "⏳",
            "planning": "📋",
            "in_progress": "🔧",
            "review": "👀",
            "completed": "✅",
            "failed": "❌",
            "cancelled": "🚫",
        }

        emoji = status_emoji.get(task["status"], "❓")
        text = (
            f"{emoji} *Estado de tarea*\n\n"
            f"ID: `{task['id'][:8]}...`\n"
            f"Título: {task['title']}\n"
            f"Estado: `{task['status']}`\n"
            f"Tokens: {task['total_tokens']}\n"
        )

        if task.get("branch_name"):
            text += f"Rama: `{task['branch_name']}`\n"
        if task.get("pr_url"):
            text += f"PR: {task['pr_url']}\n"
        if task.get("error_message"):
            text += f"\n⚠️ Error: {task['error_message'][:200]}\n"

        await update.message.reply_text(text, parse_mode="Markdown")

    except httpx.ConnectError:
        await update.message.reply_text("❌ No se pudo conectar con la API.")
    except Exception as e:
        logger.exception("Error in /estado handler")
        await update.message.reply_text(f"❌ Error: {str(e)[:200]}")
