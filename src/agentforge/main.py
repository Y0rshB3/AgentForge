from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentforge.api.router import api_router
from agentforge.db.engine import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    from agentforge.observability.tracing import init_langsmith, init_tracing
    from agentforge.plugins.registry import plugin_registry

    await init_db()
    init_tracing()
    init_langsmith()
    plugin_registry.load_from_yaml("agents.yml")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AgentForge API",
        version="0.1.0",
        description="Sistema multi-agente de desarrollo autónomo",
        lifespan=lifespan,
    )
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
