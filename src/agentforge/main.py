from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentforge.api.router import api_router
from agentforge.config import settings
from agentforge.db.engine import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    from agentforge.api.v1.ws import register_ws_hooks
    from agentforge.hooks.notification_hooks import register_notification_hooks
    from agentforge.observability.tracing import init_langsmith, init_tracing
    from agentforge.plugins.registry import plugin_registry

    await init_db()
    init_tracing()
    init_langsmith()
    plugin_registry.load_from_yaml("agents.yml")
    register_ws_hooks()
    register_notification_hooks()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AgentForge API",
        version="0.1.0",
        description="Sistema multi-agente de desarrollo autónomo",
        lifespan=lifespan,
    )

    origins = [
        settings.dashboard_url,
        f"http://localhost:{settings.dashboard_port}",
        "http://localhost:5173",  # vite default
    ]
    if settings.app_domain not in ("localhost", "127.0.0.1"):
        origins.append(f"https://{settings.app_domain}")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
