import datetime
import enum
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base, TimestampMixin


class TodoPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Todo(TimestampMixin, Base):
    __tablename__ = "todos"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projects.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(500))
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[TodoPriority] = mapped_column(
        SAEnum(TodoPriority, values_callable=lambda e: [x.value for x in e]), default=TodoPriority.MEDIUM,
    )
    due_date: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
