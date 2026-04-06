import uuid

from sqlalchemy import Boolean, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base, TimestampMixin


class GlobalModel(TimestampMixin, Base):
    """Modelos LLM disponibles globalmente, gestionados por el admin."""
    __tablename__ = "global_models"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(50))  # anthropic, openai, google, ollama
    model_id: Mapped[str] = mapped_column(String(255), unique=True)  # anthropic/claude-sonnet-4-20250514
    display_name: Mapped[str] = mapped_column(String(255))  # Claude Sonnet 4
    max_context: Mapped[int] = mapped_column(Integer, default=200000)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    cost_per_1m_tokens: Mapped[float] = mapped_column(Float, default=0.0)
