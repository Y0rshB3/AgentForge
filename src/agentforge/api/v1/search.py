from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.project import Project
from agentforge.db.models.task import Task

router = APIRouter(tags=["search"])


class SearchProject(BaseModel):
    id: UUID
    name: str
    description: str | None
    model_config = {"from_attributes": True}


class SearchTask(BaseModel):
    id: UUID
    title: str
    status: str
    model_config = {"from_attributes": True}


class SearchResults(BaseModel):
    projects: list[SearchProject]
    tasks: list[SearchTask]


@router.get("/search", response_model=SearchResults)
async def search(q: str, db: AsyncSession = Depends(get_db)):
    pattern = f"%{q}%"

    projects_q = await db.execute(
        select(Project)
        .where(or_(Project.name.ilike(pattern), Project.description.ilike(pattern)))
        .limit(10)
    )
    tasks_q = await db.execute(
        select(Task)
        .where(Task.title.ilike(pattern))
        .limit(10)
    )

    return SearchResults(
        projects=projects_q.scalars().all(),
        tasks=tasks_q.scalars().all(),
    )
