from fastapi import APIRouter

from agentforge.api.v1 import (
    agents,
    auth,
    executions,
    health,
    metrics,
    oauth,
    plugins,
    projects,
    repositories,
    tasks,
    terminal,
    webhooks,
    worker_ws,
    ws,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(oauth.router)
api_router.include_router(health.router)
api_router.include_router(projects.router)
api_router.include_router(repositories.router)
api_router.include_router(tasks.router)
api_router.include_router(executions.router)
api_router.include_router(agents.router)
api_router.include_router(webhooks.router)
api_router.include_router(metrics.router)
api_router.include_router(plugins.router)
api_router.include_router(terminal.router)
api_router.include_router(ws.router)
api_router.include_router(worker_ws.router)
