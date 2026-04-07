import enum
import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base, TimestampMixin


class AgentRole(str, enum.Enum):
    leader = "leader"
    sub_agent = "sub_agent"


class ProjectAgent(TimestampMixin, Base):
    """Agente asignado a un proyecto con su rol y configuración de modelo."""

    __tablename__ = "project_agents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    agent_type: Mapped[str] = mapped_column(String(100))  # leader, backend, frontend, qa, auditor, custom
    role: Mapped[AgentRole] = mapped_column(
        SAEnum(AgentRole, values_callable=lambda e: [x.value for x in e]),
        default=AgentRole.sub_agent,
    )
    model_id: Mapped[str | None] = mapped_column(String(255), nullable=True)  # override del modelo global
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False)  # Reutilizable en otros proyectos
    custom_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills_override: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    agent_definition_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)  # Ref a AgentDefinition
