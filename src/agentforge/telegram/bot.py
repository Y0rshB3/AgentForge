import asyncio
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from agentforge.config import settings
from agentforge.telegram.handlers import escanear, estado, nueva, proyectos

logger = logging.getLogger(__name__)


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 *AgentForge Bot* activo\n\n"
        "Comandos disponibles:\n"
        "/nueva `<proyecto>` `<descripción>` — Crear tarea\n"
        "/estado `<task_id>` — Ver estado de una tarea\n"
        "/proyectos — Listar proyectos\n"
        "/escanear `<repo_url>` — Indexar un repositorio\n"
        "/agentes — Ver agentes activos",
        parse_mode="Markdown",
    )


async def agentes_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🔧 *Agentes disponibles (Fase 1):*\n\n"
        "• *Líder* — Orquesta tareas, planifica, asigna\n"
        "• *Backend* — Genera código servidor, tests, migraciones",
        parse_mode="Markdown",
    )


def create_bot() -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()

    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", start_handler))
    app.add_handler(CommandHandler("nueva", nueva.handle))
    app.add_handler(CommandHandler("estado", estado.handle))
    app.add_handler(CommandHandler("proyectos", proyectos.handle))
    app.add_handler(CommandHandler("escanear", escanear.handle))
    app.add_handler(CommandHandler("agentes", agentes_handler))

    return app


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    if not settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN not set")
        return

    bot = create_bot()
    logger.info("Telegram bot starting...")
    bot.run_polling()


if __name__ == "__main__":
    main()
