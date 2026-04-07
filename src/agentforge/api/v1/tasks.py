import logging
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.config import settings
from agentforge.db.models.task import Task, TaskPriority, TaskSource, TaskStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskCreate(BaseModel):
    project_id: UUID
    title: str
    description: str
    priority: TaskPriority = TaskPriority.MEDIUM
    source: TaskSource = TaskSource.API
    source_chat_id: str | None = None


class TaskResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    source: TaskSource
    branch_name: str | None
    pr_url: str | None
    pr_number: int | None
    total_tokens: int
    error_message: str | None
    session_id: str | None = None
    session_status: str | None = None

    model_config = {"from_attributes": True}


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(payload: TaskCreate, db: AsyncSession = Depends(get_db)):
    task = Task(
        project_id=payload.project_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        source=payload.source,
        source_chat_id=payload.source_chat_id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Publicar en Redis Streams para que el worker lo procese
    try:
        r = aioredis.from_url(settings.redis_url, decode_responses=True)
        await r.xadd("tasks:pending", {"task_id": str(task.id)})
        await r.aclose()
    except Exception:
        logger.warning("Failed to publish task %s to Redis, worker won't pick it up automatically", task.id)

    return task


@router.get("/", response_model=list[TaskResponse])
async def list_tasks(
    project_id: UUID | None = None,
    status: TaskStatus | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Task)
    if project_id:
        query = query.where(Task.project_id == project_id)
    if status:
        query = query.where(Task.status == status)
    result = await db.execute(query.order_by(Task.created_at.desc()).limit(50))
    return result.scalars().all()


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


class StartTaskRequest(BaseModel):
    mode: str = "terminal"  # "terminal" (code runner) or "api" (analysis only)


@router.post("/{task_id}/start")
async def start_task(
    task_id: UUID,
    payload: StartTaskRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Envía la tarea al worker inmediatamente."""
    from agentforge.api.v1.worker_ws import get_connected_workers, send_to_worker

    mode = payload.mode if payload else "terminal"

    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    workers = get_connected_workers()
    if not workers:
        raise HTTPException(status_code=400, detail="No worker connected. Run 'agentforge connect' first.")

    task.status = TaskStatus.IN_PROGRESS
    await db.commit()

    # If resuming an existing session
    resume_session = task.session_id if task.session_id and task.session_status != "closed" else None

    sent = await send_to_worker({
        "type": "task_assigned",
        "task_id": str(task.id),
        "title": task.title,
        "description": task.description or "",
        "project_id": str(task.project_id),
        "mode": mode,
        "resume_session": resume_session,
    })

    if not sent:
        task.status = TaskStatus.PENDING
        await db.commit()
        raise HTTPException(status_code=503, detail="Failed to send task to worker. Try again.")

    task.session_status = "active"
    await db.commit()

    action = "Resumed" if resume_session else "Started"
    mode_label = "Code Runner (terminal)" if mode == "terminal" else "API analysis"
    return {"message": f"Task {action} — {mode_label}", "task_id": str(task.id)}


class UserResponse(BaseModel):
    message: str


@router.post("/{task_id}/respond")
async def respond_to_task(
    task_id: UUID,
    payload: UserResponse,
    db: AsyncSession = Depends(get_db),
):
    """Envía una respuesta del usuario a la sesión activa de Claude Code."""
    from agentforge.api.v1.worker_ws import send_to_worker

    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")

    if task.session_status != "waiting_input":
        raise HTTPException(400, "Task is not waiting for input")

    sent = await send_to_worker({
        "type": "user_response",
        "task_id": str(task.id),
        "message": payload.message,
        "session_id": task.session_id,
    })

    if not sent:
        raise HTTPException(503, "No worker available to receive response")

    task.session_status = "active"
    await db.commit()
    return {"message": "Response sent to worker"}


class ReviewAction(BaseModel):
    action: str  # "approve" or "request_changes"
    feedback: str = ""


@router.post("/{task_id}/review")
async def review_task(
    task_id: UUID,
    payload: ReviewAction,
    db: AsyncSession = Depends(get_db),
):
    """Aprobar o pedir cambios en una tarea que está en review."""
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")

    if task.status != TaskStatus.REVIEW:
        raise HTTPException(400, f"Task is not in review (status: {task.status.value})")

    if payload.action == "approve":
        task.status = TaskStatus.COMPLETED
        task.session_status = "closed"
        await db.commit()
        return {"message": "Task approved and completed", "status": "completed"}

    elif payload.action == "request_changes":
        # Send feedback back to worker to continue working
        from agentforge.api.v1.worker_ws import get_connected_workers, send_to_worker

        task.status = TaskStatus.IN_PROGRESS
        task.session_status = "active"
        task.error_message = None
        await db.commit()

        workers = get_connected_workers()
        if workers and task.session_id:
            await send_to_worker({
                "type": "task_assigned",
                "task_id": str(task.id),
                "title": task.title,
                "description": f"FEEDBACK: {payload.feedback}\n\nOriginal task: {task.description}",
                "project_id": str(task.project_id),
                "mode": "terminal",
                "resume_session": task.session_id,
            })
            return {"message": "Feedback sent to worker, task resumed", "status": "in_progress"}
        else:
            return {
                "message": "Changes requested. Start the task again with a worker connected.",
                "status": "in_progress",
            }
