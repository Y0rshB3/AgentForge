import logging

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from agentforge.config import settings

logger = logging.getLogger(__name__)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Comando /escanear <nombre_proyecto> — Inicia el escaneo RAG de un proyecto."""
    if not context.args:
        await update.message.reply_text(
            "Uso: `/escanear <nombre_proyecto>`\n"
            "Ejemplo: `/escanear mi-api`",
            parse_mode="Markdown",
        )
        return

    project_name = context.args[0]

    try:
        async with httpx.AsyncClient(base_url=settings.api_base_url, timeout=30) as client:
            # Buscar proyecto por nombre
            resp = await client.get("/api/v1/projects/", params={"name": project_name})
            if resp.status_code != 200 or not resp.json():
                await update.message.reply_text(
                    f"❌ Proyecto `{project_name}` no encontrado.",
                    parse_mode="Markdown",
                )
                return

            project = resp.json()[0]

            # Disparar scan
            resp = await client.post(f"/api/v1/projects/{project['id']}/scan")

        if resp.status_code == 200:
            await update.message.reply_text(
                f"🔍 Escaneo RAG iniciado para `{project_name}`\n"
                f"Te notificaré cuando termine.",
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text(f"❌ Error iniciando escaneo: {resp.status_code}")

    except httpx.ConnectError:
        await update.message.reply_text("❌ No se pudo conectar con la API.")
    except Exception as e:
        logger.exception("Error in /escanear handler")
        await update.message.reply_text(f"❌ Error: {str(e)[:200]}")
