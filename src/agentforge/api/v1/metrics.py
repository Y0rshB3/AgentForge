from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.execution import Execution
from agentforge.db.models.task import Task, TaskStatus

router = APIRouter(prefix="/metrics", tags=["metrics"])

# Costos aproximados por 1M tokens (input+output promedio)
COST_PER_MILLION = {
    "anthropic/claude-sonnet-4-20250514": 9.0,
    "anthropic/claude-3-5-haiku-20241022": 1.0,
    "openai/gpt-4o": 7.5,
    "openai/gpt-4o-mini": 0.3,
    "google/gemini-2.5-pro": 3.5,
    "google/gemini-2.5-flash": 0.3,
}


class TaskMetrics(BaseModel):
    total_tasks: int
    completed: int
    failed: int
    in_progress: int
    total_tokens: int
    estimated_cost_usd: float


class AgentMetrics(BaseModel):
    agent_type: str
    total_executions: int
    total_tokens: int
    avg_tokens_per_execution: float
    estimated_cost_usd: float


class ProjectMetrics(BaseModel):
    project_id: UUID
    task_metrics: TaskMetrics
    agent_metrics: list[AgentMetrics]


@router.get("/overview", response_model=TaskMetrics)
async def get_overview_metrics(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task))
    tasks = result.scalars().all()

    total_tokens = sum(t.total_tokens for t in tasks)
    completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
    failed = sum(1 for t in tasks if t.status == TaskStatus.FAILED)
    in_progress = sum(1 for t in tasks if t.status == TaskStatus.IN_PROGRESS)

    cost = _estimate_cost(total_tokens, tasks)

    return TaskMetrics(
        total_tasks=len(tasks),
        completed=completed,
        failed=failed,
        in_progress=in_progress,
        total_tokens=total_tokens,
        estimated_cost_usd=round(cost, 4),
    )


@router.get("/by-project/{project_id}", response_model=ProjectMetrics)
async def get_project_metrics(project_id: UUID, db: AsyncSession = Depends(get_db)):
    # Task metrics
    result = await db.execute(select(Task).where(Task.project_id == project_id))
    tasks = result.scalars().all()

    total_tokens = sum(t.total_tokens for t in tasks)
    completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
    failed = sum(1 for t in tasks if t.status == TaskStatus.FAILED)
    in_progress = sum(1 for t in tasks if t.status == TaskStatus.IN_PROGRESS)
    cost = _estimate_cost(total_tokens, tasks)

    task_ids = [t.id for t in tasks]

    # Agent metrics
    agent_metrics = []
    if task_ids:
        result = await db.execute(
            select(
                Execution.agent_type,
                func.count(Execution.id).label("count"),
                func.sum(Execution.tokens_used).label("tokens"),
            )
            .where(Execution.task_id.in_(task_ids))
            .group_by(Execution.agent_type)
        )
        for row in result.all():
            agent_type, count, tokens = row
            tokens = tokens or 0
            avg = tokens / count if count > 0 else 0
            agent_metrics.append(AgentMetrics(
                agent_type=agent_type.value if hasattr(agent_type, "value") else str(agent_type),
                total_executions=count,
                total_tokens=tokens,
                avg_tokens_per_execution=round(avg, 1),
                estimated_cost_usd=round(tokens / 1_000_000 * 9.0, 4),
            ))

    return ProjectMetrics(
        project_id=project_id,
        task_metrics=TaskMetrics(
            total_tasks=len(tasks),
            completed=completed,
            failed=failed,
            in_progress=in_progress,
            total_tokens=total_tokens,
            estimated_cost_usd=round(cost, 4),
        ),
        agent_metrics=agent_metrics,
    )


def _estimate_cost(total_tokens: int, tasks: list) -> float:
    """Estima costo basado en modelo usado. Default: Claude Sonnet pricing."""
    cost = 0.0
    for t in tasks:
        model = t.llm_model_used or "anthropic/claude-sonnet-4-20250514"
        rate = COST_PER_MILLION.get(model, 9.0)
        cost += t.total_tokens / 1_000_000 * rate
    return cost
