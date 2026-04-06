from fastapi import APIRouter

from agentforge.api.v1 import (
    admin,
    agents,
    ai_assist,
    auth,
    executions,
    file_browser,
    health,
    metrics,
    notes,
    oauth,
    plugins,
    projects,
    repositories,
    tasks,
    teams,
    terminal,
    todos,
    user_keys,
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
api_router.include_router(file_browser.router)
api_router.include_router(tasks.router)
api_router.include_router(executions.router)
api_router.include_router(agents.router)
api_router.include_router(notes.router)
api_router.include_router(todos.router)
api_router.include_router(teams.router)
api_router.include_router(admin.router)
api_router.include_router(user_keys.router)
api_router.include_router(webhooks.router)
api_router.include_router(metrics.router)
api_router.include_router(plugins.router)
api_router.include_router(terminal.router)
api_router.include_router(ws.router)
api_router.include_router(worker_ws.router)
api_router.include_router(ai_assist.router)
