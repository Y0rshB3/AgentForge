from contextlib import asynccontextmanager

from fastapi import FastAPI

from agentforge.api.router import api_router
from agentforge.db.engine import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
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
