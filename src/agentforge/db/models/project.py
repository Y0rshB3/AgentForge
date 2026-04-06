import datetime
import enum
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentforge.db.base import Base, TimestampMixin


class GitPlatform(str, enum.Enum):
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    repo_url: Mapped[str] = mapped_column(String(512))
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    git_platform: Mapped[GitPlatform] = mapped_column(
        SAEnum(GitPlatform, values_callable=lambda e: [x.value for x in e]),
        default=GitPlatform.GITHUB,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    rag_indexed: Mapped[bool] = mapped_column(default=False)
    rag_collection_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_scan_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)

    tasks: Mapped[list["Task"]] = relationship(back_populates="project", lazy="selectin")
    credentials: Mapped[list["Credential"]] = relationship(back_populates="project", lazy="selectin")
