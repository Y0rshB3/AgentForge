import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentforge.db.base import Base, TimestampMixin


class Project(TimestampMixin, Base):
    """Un proyecto agrupa N repositorios, tareas y credenciales.

    Ejemplo: proyecto "MiApp" puede tener repos: backend-api, frontend-web, infra-terraform.
    """
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)

    # Relaciones
    repositories: Mapped[list["Repository"]] = relationship(back_populates="project", lazy="selectin")
    tasks: Mapped[list["Task"]] = relationship(back_populates="project", lazy="selectin")
    credentials: Mapped[list["Credential"]] = relationship(back_populates="project", lazy="selectin")
