import enum
import uuid

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentforge.db.base import Base, TimestampMixin


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    PLANNING = "planning"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskSource(str, enum.Enum):
    TELEGRAM = "telegram"
    API = "api"
    WEBHOOK = "webhook"


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus, values_callable=lambda e: [x.value for x in e]), default=TaskStatus.PENDING,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        SAEnum(TaskPriority, values_callable=lambda e: [x.value for x in e]), default=TaskPriority.MEDIUM,
    )
    source: Mapped[TaskSource] = mapped_column(
        SAEnum(TaskSource, values_callable=lambda e: [x.value for x in e]), default=TaskSource.API,
    )
    source_chat_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    branch_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pr_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    pr_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Claude Code session persistence
    session_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    session_status: Mapped[str | None] = mapped_column(String(50), nullable=True, default="none")
    # session_status: none | active | waiting_input | paused | closed

    project: Mapped["Project"] = relationship(back_populates="tasks")
    executions: Mapped[list["Execution"]] = relationship(back_populates="task", lazy="selectin")
