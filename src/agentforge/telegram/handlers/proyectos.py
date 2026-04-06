import logging

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from agentforge.config import settings

logger = logging.getLogger(__name__)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Comando /proyectos — Lista los proyectos registrados."""
    try:
        async with httpx.AsyncClient(base_url=settings.api_base_url, timeout=15) as client:
            resp = await client.get("/api/v1/projects/")

        if resp.status_code != 200:
            await update.message.reply_text(f"❌ Error consultando proyectos: {resp.status_code}")
            return

        projects = resp.json()
        if not projects:
            await update.message.reply_text(
                "📁 No hay proyectos registrados.\n\n"
                "Registra uno via la API:\n"
                "`POST /api/v1/projects/`",
                parse_mode="Markdown",
            )
            return

        lines = ["📁 *Proyectos registrados:*\n"]
        for p in projects:
            rag_status = "✅ RAG" if p.get("rag_indexed") else "⏳ Sin indexar"
            lines.append(f"• `{p['name']}` — {rag_status}")
            lines.append(f"  {p['repo_url']}")

        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    except httpx.ConnectError:
        await update.message.reply_text("❌ No se pudo conectar con la API.")
    except Exception as e:
        logger.exception("Error in /proyectos handler")
        await update.message.reply_text(f"❌ Error: {str(e)[:200]}")
