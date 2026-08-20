import datetime
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from agentforge.db.base import Base


class CodeEmbedding(Base):
    """Embedding vectorial de un chunk de código indexado por el RAG.

    Almacena el contenido, metadata estructural (archivo, lenguaje, categoría,
    símbolos) y el vector de embedding para búsqueda semántica con pgvector.
    """

    __tablename__ = "code_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(String(20))
    category: Mapped[str | None] = mapped_column(String(50))
    symbols: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    embedding = mapped_column(Vector(768), nullable=False)

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )

    __table_args__ = (
        Index("ix_code_embeddings_project_id", "project_id"),
        Index("ix_code_embeddings_file_path", "project_id", "file_path"),
        Index("ix_code_embeddings_language", "project_id", "language"),
        Index("ix_code_embeddings_category", "project_id", "category"),
        Index(
            "ix_code_embeddings_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )
