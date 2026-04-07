import enum
import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base, TimestampMixin


class DefinitionSource(str, enum.Enum):
    form = "form"
    yaml = "yaml"


class AgentCategory(str, enum.Enum):
    code = "code"
    research = "research"
    testing = "testing"
    review = "review"
    devops = "devops"
    security = "security"
    documentation = "documentation"
    custom = "custom"


class AgentDefinition(TimestampMixin, Base):
    """Definición reutilizable de un agente custom.

    Puede ser creado via formulario o via YAML (estilo claude.md/agents.md).
    Si is_global=True, está disponible para asignar a cualquier proyecto.
    """

    __tablename__ = "agent_definitions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    # Identidad
    name: Mapped[str] = mapped_column(String(100), unique=True)
    display_name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(
        SAEnum(AgentCategory, values_callable=lambda e: [x.value for x in e]),
        default=AgentCategory.custom,
    )

    # Comportamiento
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    skills: Mapped[dict | None] = mapped_column(JSONB, nullable=True, default=list)
    # skills format: [{"name": "code_generation", "description": "..."}, ...]

    # Modelo default
    model_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Config
    is_global: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=True)  # Puede ser desactivado en el proyecto
    source: Mapped[str] = mapped_column(
        SAEnum(DefinitionSource, values_callable=lambda e: [x.value for x in e]),
        default=DefinitionSource.form,
    )
    yaml_content: Mapped[str | None] = mapped_column(Text, nullable=True)  # Raw YAML si fue creado así
