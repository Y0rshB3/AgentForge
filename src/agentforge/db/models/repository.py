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


class ConnectionType(str, enum.Enum):
    HTTPS = "https"
    SSH = "ssh"
    LOCAL = "local"  # Repo ya existente en el filesystem


class Repository(TimestampMixin, Base):
    """Un repositorio asociado a un proyecto.

    Un proyecto puede tener N repositorios (monorepo, microservicios, frontend+backend, etc.)
    Cada repo tiene su propia conexión (HTTPS token, SSH key, o path local),
    plataforma Git, branch default, y estado de indexación RAG.
    """
    __tablename__ = "repositories"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id"))

    # Identificación
    name: Mapped[str] = mapped_column(String(255))  # ej: "backend-api", "frontend-app"
    repo_url: Mapped[str] = mapped_column(String(512))  # URL o path local
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    git_platform: Mapped[GitPlatform] = mapped_column(
        SAEnum(GitPlatform, values_callable=lambda e: [x.value for x in e]),
        default=GitPlatform.GITHUB,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Conexión
    connection_type: Mapped[ConnectionType] = mapped_column(
        SAEnum(ConnectionType, values_callable=lambda e: [x.value for x in e]),
        default=ConnectionType.HTTPS,
    )
    local_path: Mapped[str | None] = mapped_column(String(512), nullable=True)  # Para LOCAL: path absoluto

    # RAG
    rag_indexed: Mapped[bool] = mapped_column(default=False)
    rag_collection_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_scan_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)

    # Relaciones
    project: Mapped["Project"] = relationship(back_populates="repositories")
