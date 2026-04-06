from fastapi import APIRouter

from agentforge.api.v1 import executions, health, projects, tasks

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(executions.router)
