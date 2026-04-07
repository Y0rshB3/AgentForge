from fastapi import APIRouter, Depends

from agentforge.api.v1 import (
    admin,
    agent_definitions,
    agents,
    ai_assist,
    auth,
    cli_auth,
    cli_download,
    executions,
    file_browser,
    health,
    metrics,
    notes,
    notifications,
    oauth,
    plugins,
    project_agents,
    projects,
    repositories,
    search,
    task_chat,
    tasks,
    teams,
    terminal,
    todos,
    user_keys,
    webhooks,
    worker_ws,
    ws,
)
from agentforge.auth.deps import require_admin, require_auth

api_router = APIRouter()

# ─── Public routes (no auth required) ────────────────────────────────
api_router.include_router(auth.router)
api_router.include_router(oauth.router)
api_router.include_router(health.router)
api_router.include_router(cli_download.router)    # CLI download is public
api_router.include_router(cli_auth.router)         # Device-flow request/poll are public, approve is protected inside

# ─── WebSocket routes (auth validated inside each handler) ───────────
api_router.include_router(ws.router)
api_router.include_router(worker_ws.router)
api_router.include_router(terminal.router)

# ─── Protected routes (require authentication) ──────────────────────
_auth = [Depends(require_auth)]

api_router.include_router(projects.router, dependencies=_auth)
api_router.include_router(project_agents.router, dependencies=_auth)
api_router.include_router(repositories.router, dependencies=_auth)
api_router.include_router(file_browser.router, dependencies=_auth)
api_router.include_router(tasks.router, dependencies=_auth)
api_router.include_router(task_chat.router, dependencies=_auth)
api_router.include_router(executions.router, dependencies=_auth)
api_router.include_router(agents.router, dependencies=_auth)
api_router.include_router(notes.router, dependencies=_auth)
api_router.include_router(todos.router, dependencies=_auth)
api_router.include_router(teams.router, dependencies=_auth)
api_router.include_router(user_keys.router, dependencies=_auth)
api_router.include_router(notifications.router, dependencies=_auth)
api_router.include_router(search.router, dependencies=_auth)
api_router.include_router(agent_definitions.router, dependencies=_auth)
api_router.include_router(ai_assist.router, dependencies=_auth)
api_router.include_router(metrics.router, dependencies=_auth)
api_router.include_router(plugins.router, dependencies=_auth)
api_router.include_router(webhooks.router, dependencies=_auth)

# ─── Admin routes (require admin role) ───────────────────────────────
api_router.include_router(admin.router, dependencies=[Depends(require_admin)])
