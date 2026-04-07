from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload
from agentforge.db.models.todo import Todo, TodoPriority

router = APIRouter(prefix="/todos", tags=["todos"])


class TodoCreate(BaseModel):
    title: str
    project_id: UUID | None = None
    priority: TodoPriority = TodoPriority.MEDIUM
    due_date: str | None = None


class TodoUpdate(BaseModel):
    title: str | None = None
    completed: bool | None = None
    priority: TodoPriority | None = None


class TodoResponse(BaseModel):
    id: UUID
    user_id: UUID
    project_id: UUID | None
    title: str
    completed: bool
    priority: TodoPriority
    model_config = {"from_attributes": True}


@router.post("/", response_model=TodoResponse, status_code=201)
async def create_todo(payload: TodoCreate, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    todo = Todo(user_id=user.sub, title=payload.title, project_id=payload.project_id, priority=payload.priority)
    db.add(todo)
    await db.commit()
    await db.refresh(todo)
    return todo


@router.get("/", response_model=list[TodoResponse])
async def list_todos(project_id: UUID | None = None, completed: bool | None = None, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    query = select(Todo).where(Todo.user_id == user.sub)
    if project_id:
        query = query.where(Todo.project_id == project_id)
    if completed is not None:
        query = query.where(Todo.completed == completed)
    result = await db.execute(query.order_by(Todo.completed, Todo.created_at.desc()))
    return result.scalars().all()


@router.put("/{todo_id}", response_model=TodoResponse)
async def update_todo(todo_id: UUID, payload: TodoUpdate, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Todo).where(Todo.id == todo_id, Todo.user_id == user.sub))
    todo = result.scalar_one_or_none()
    if not todo:
        raise HTTPException(404, "Todo not found")
    if payload.title is not None:
        todo.title = payload.title
    if payload.completed is not None:
        todo.completed = payload.completed
    if payload.priority is not None:
        todo.priority = payload.priority
    await db.commit()
    await db.refresh(todo)
    return todo


@router.delete("/{todo_id}", status_code=204)
async def delete_todo(todo_id: UUID, db: AsyncSession = Depends(get_db),
    user: TokenPayload = Depends(require_auth),
):
    result = await db.execute(select(Todo).where(Todo.id == todo_id, Todo.user_id == user.sub))
    todo = result.scalar_one_or_none()
    if not todo:
        raise HTTPException(404, "Todo not found")
    await db.delete(todo)
    await db.commit()
