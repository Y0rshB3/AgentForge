from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.execution import AgentType, Execution, ExecutionStatus

router = APIRouter(prefix="/executions", tags=["executions"])


class ExecutionResponse(BaseModel):
    id: UUID
    task_id: UUID
    agent_type: AgentType
    status: ExecutionStatus
    input_data: dict | None
    output_data: dict | None
    tokens_used: int
    error_message: str | None

    model_config = {"from_attributes": True}


@router.get("/by-task/{task_id}", response_model=list[ExecutionResponse])
async def list_executions_by_task(task_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Execution).where(Execution.task_id == task_id).order_by(Execution.created_at.desc())
    )
    return result.scalars().all()
