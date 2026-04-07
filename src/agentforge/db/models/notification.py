import enum
import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base, TimestampMixin


class NotificationType(str, enum.Enum):
    task_completed = "task_completed"
    task_failed = "task_failed"
    pr_created = "pr_created"
    audit_blocked = "audit_blocked"
    scan_completed = "scan_completed"
    team_invite = "team_invite"
    system = "system"


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    type: Mapped[str] = mapped_column(
        SAEnum(NotificationType, values_callable=lambda e: [x.value for x in e]),
        default=NotificationType.system,
    )
    title: Mapped[str] = mapped_column(String(500))
    message: Mapped[str] = mapped_column(Text, default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    link: Mapped[str | None] = mapped_column(String(1000), nullable=True)
