import logging

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from agentforge.config import settings

logger = logging.getLogger(__name__)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Comando /nueva <proyecto> <descripción de la tarea>
    Crea una tarea via la API interna y notifica al usuario.
    """
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "Uso: `/nueva <proyecto> <descripción>`\n"
            "Ejemplo: `/nueva mi-api Agregar endpoint de autenticación JWT`",
            parse_mode="Markdown",
        )
        return

    project_name = context.args[0]
    description = " ".join(context.args[1:])
    chat_id = str(update.effective_chat.id)

    try:
        async with httpx.AsyncClient(base_url=settings.api_base_url, timeout=30) as client:
            # Buscar proyecto por nombre
            resp = await client.get(f"/api/v1/projects/", params={"name": project_name})
            if resp.status_code != 200:
                await update.message.reply_text(f"❌ Error buscando proyecto: {resp.status_code}")
                return

            projects = resp.json()
            if not projects:
                await update.message.reply_text(
                    f"❌ Proyecto `{project_name}` no encontrado.\n"
                    f"Usa `/proyectos` para ver los proyectos disponibles.",
                    parse_mode="Markdown",
                )
                return

            project = projects[0]

            # Crear la tarea
            resp = await client.post(
                "/api/v1/tasks/",
                json={
                    "project_id": project["id"],
                    "title": description[:100],
                    "description": description,
                    "source": "telegram",
                    "source_chat_id": chat_id,
                },
            )

        if resp.status_code == 201:
            task = resp.json()
            await update.message.reply_text(
                f"✅ *Tarea creada*\n\n"
                f"ID: `{task['id'][:8]}...`\n"
                f"Proyecto: `{project_name}`\n"
                f"Estado: `{task['status']}`\n\n"
                f"Te notificaré cuando haya novedades.",
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text(f"❌ Error al crear tarea: {resp.status_code}")

    except httpx.ConnectError:
        await update.message.reply_text("❌ No se pudo conectar con la API. ¿Está corriendo el servidor?")
    except Exception as e:
        logger.exception("Error in /nueva handler")
        await update.message.reply_text(f"❌ Error inesperado: {str(e)[:200]}")
