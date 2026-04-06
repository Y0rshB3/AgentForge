import enum
import uuid

from sqlalchemy import JSON, ForeignKey, Integer, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentforge.db.base import Base, TimestampMixin


class ExecutionStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentType(str, enum.Enum):
    LEADER = "leader"
    BACKEND = "backend"
    FRONTEND = "frontend"
    QA = "qa"
    AUDITOR = "auditor"


class Execution(TimestampMixin, Base):
    __tablename__ = "executions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"))
    agent_type: Mapped[AgentType] = mapped_column(
        SAEnum(AgentType, values_callable=lambda e: [x.value for x in e]),
    )
    status: Mapped[ExecutionStatus] = mapped_column(
        SAEnum(ExecutionStatus, values_callable=lambda e: [x.value for x in e]), default=ExecutionStatus.RUNNING,
    )
    input_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped["Task"] = relationship(back_populates="executions")
