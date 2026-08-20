"""PgVector store — reemplazo de ChromaDB.

Almacena embeddings en PostgreSQL con pgvector.
Soporta:
- Búsqueda semántica (cosine similarity)
- Búsqueda full-text (BM25 via tsvector)
- Búsqueda híbrida (vector + full-text con Reciprocal Rank Fusion)
- Filtrado SQL por metadata (file_path, language, category, symbols)
"""

import logging
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from agentforge.db.engine import async_session
from agentforge.db.models.agent_memory_entry import AgentMemoryEntry
from agentforge.db.models.code_embedding import CodeEmbedding

logger = logging.getLogger(__name__)


class PgVectorStore:
    """Store de embeddings usando pgvector en PostgreSQL."""

    # ─── Code Embeddings ───

    async def upsert_chunks(
        self,
        project_id: str,
        chunks: list[dict],
        embeddings: list[list[float]],
    ) -> int:
        """Inserta o actualiza chunks de código con sus embeddings.

        Args:
            project_id: UUID del proyecto
            chunks: lista de {"file_path", "chunk_index", "content", "language", "category", "symbols"}
            embeddings: vectores de embedding correspondientes
        """
        if not chunks:
            return 0

        async with async_session() as db:
            for chunk, embedding in zip(chunks, embeddings, strict=True):
                stmt = insert(CodeEmbedding).values(
                    id=uuid.uuid4(),
                    project_id=project_id,
                    file_path=chunk["file_path"],
                    chunk_index=chunk["chunk_index"],
                    content=chunk["content"],
                    language=chunk.get("language"),
                    category=chunk.get("category"),
                    symbols=chunk.get("symbols"),
                    embedding=embedding,
                ).on_conflict_do_update(
                    index_elements=["project_id", "file_path", "chunk_index"],
                    set_={
                        "content": chunk["content"],
                        "language": chunk.get("language"),
                        "category": chunk.get("category"),
                        "symbols": chunk.get("symbols"),
                        "embedding": embedding,
                        "updated_at": func.now(),
                    },
                )
                await db.execute(stmt)

            await db.commit()

        return len(chunks)

    async def query_semantic(
        self,
        project_id: str,
        query_embedding: list[float],
        *,
        n_results: int = 10,
        language: str | None = None,
        category: str | None = None,
        file_path_pattern: str | None = None,
    ) -> list[dict]:
        """Búsqueda semántica por cosine similarity.

        Returns:
            Lista de {"content", "file_path", "language", "category", "symbols", "distance", "chunk_index"}
        """
        async with async_session() as db:
            distance_expr = CodeEmbedding.embedding.cosine_distance(query_embedding)

            stmt = (
                select(
                    CodeEmbedding.content,
                    CodeEmbedding.file_path,
                    CodeEmbedding.language,
                    CodeEmbedding.category,
                    CodeEmbedding.symbols,
                    CodeEmbedding.chunk_index,
                    distance_expr.label("distance"),
                )
                .where(CodeEmbedding.project_id == project_id)
                .order_by(distance_expr)
                .limit(n_results)
            )

            if language:
                stmt = stmt.where(CodeEmbedding.language == language)
            if category:
                stmt = stmt.where(CodeEmbedding.category == category)
            if file_path_pattern:
                stmt = stmt.where(CodeEmbedding.file_path.ilike(file_path_pattern))

            result = await db.execute(stmt)
            rows = result.all()

        return [
            {
                "content": row.content,
                "file_path": row.file_path,
                "language": row.language,
                "category": row.category,
                "symbols": row.symbols or [],
                "chunk_index": row.chunk_index,
                "distance": float(row.distance),
            }
            for row in rows
        ]

    async def query_fulltext(
        self,
        project_id: str,
        query_text: str,
        *,
        n_results: int = 10,
        language: str | None = None,
    ) -> list[dict]:
        """Búsqueda full-text con ranking BM25-like via tsvector."""
        async with async_session() as db:
            ts_query = func.plainto_tsquery("english", query_text)
            rank_expr = func.ts_rank(
                func.to_tsvector("english", CodeEmbedding.content),
                ts_query,
            )

            stmt = (
                select(
                    CodeEmbedding.content,
                    CodeEmbedding.file_path,
                    CodeEmbedding.language,
                    CodeEmbedding.category,
                    CodeEmbedding.symbols,
                    CodeEmbedding.chunk_index,
                    rank_expr.label("rank"),
                )
                .where(
                    CodeEmbedding.project_id == project_id,
                    func.to_tsvector("english", CodeEmbedding.content).op("@@")(ts_query),
                )
                .order_by(rank_expr.desc())
                .limit(n_results)
            )

            if language:
                stmt = stmt.where(CodeEmbedding.language == language)

            result = await db.execute(stmt)
            rows = result.all()

        return [
            {
                "content": row.content,
                "file_path": row.file_path,
                "language": row.language,
                "category": row.category,
                "symbols": row.symbols or [],
                "chunk_index": row.chunk_index,
                "rank": float(row.rank),
            }
            for row in rows
        ]

    async def query_hybrid(
        self,
        project_id: str,
        query_embedding: list[float],
        query_text: str,
        *,
        n_results: int = 10,
        semantic_weight: float = 0.6,
        fulltext_weight: float = 0.4,
        language: str | None = None,
        category: str | None = None,
    ) -> list[dict]:
        """Búsqueda híbrida: Reciprocal Rank Fusion (RRF) de semantic + full-text.

        Combina los rankings de ambas búsquedas con RRF para obtener lo mejor
        de cada una: precisión semántica + exactitud léxica.
        """
        k = 60  # RRF constant

        semantic_results = await self.query_semantic(
            project_id, query_embedding,
            n_results=n_results * 2, language=language, category=category,
        )
        fulltext_results = await self.query_fulltext(
            project_id, query_text,
            n_results=n_results * 2, language=language,
        )

        # Build RRF scores
        scores: dict[str, float] = {}
        result_map: dict[str, dict] = {}

        for rank, r in enumerate(semantic_results):
            key = f"{r['file_path']}::{r['chunk_index']}"
            rrf = semantic_weight * (1.0 / (k + rank + 1))
            scores[key] = scores.get(key, 0) + rrf
            result_map[key] = r

        for rank, r in enumerate(fulltext_results):
            key = f"{r['file_path']}::{r['chunk_index']}"
            rrf = fulltext_weight * (1.0 / (k + rank + 1))
            scores[key] = scores.get(key, 0) + rrf
            if key not in result_map:
                result_map[key] = r

        # Sort by RRF score
        sorted_keys = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)

        results = []
        for key in sorted_keys[:n_results]:
            r = result_map[key]
            r["rrf_score"] = scores[key]
            results.append(r)

        return results

    async def delete_project_embeddings(self, project_id: str) -> int:
        """Elimina todos los embeddings de un proyecto."""
        async with async_session() as db:
            result = await db.execute(
                delete(CodeEmbedding).where(CodeEmbedding.project_id == project_id)
            )
            await db.commit()
            return result.rowcount

    async def delete_file_embeddings(self, project_id: str, file_path: str) -> int:
        """Elimina embeddings de un archivo específico (para re-indexación incremental)."""
        async with async_session() as db:
            result = await db.execute(
                delete(CodeEmbedding).where(
                    CodeEmbedding.project_id == project_id,
                    CodeEmbedding.file_path == file_path,
                )
            )
            await db.commit()
            return result.rowcount

    async def get_indexed_files(self, project_id: str) -> list[dict]:
        """Lista archivos indexados con su timestamp de última actualización."""
        async with async_session() as db:
            result = await db.execute(
                select(
                    CodeEmbedding.file_path,
                    func.max(CodeEmbedding.updated_at).label("last_updated"),
                    func.count().label("chunk_count"),
                )
                .where(CodeEmbedding.project_id == project_id)
                .group_by(CodeEmbedding.file_path)
            )
            return [
                {"file_path": r.file_path, "last_updated": r.last_updated, "chunk_count": r.chunk_count}
                for r in result.all()
            ]

    async def get_chunk_count(self, project_id: str) -> int:
        """Cuenta total de chunks indexados para un proyecto."""
        async with async_session() as db:
            result = await db.execute(
                select(func.count()).where(CodeEmbedding.project_id == project_id)
            )
            return result.scalar() or 0

    # ─── Agent Memory ───

    async def store_memory(
        self,
        agent_type: str,
        project_id: str,
        entry_type: str,
        content: str,
        embedding: list[float],
        metadata: dict | None = None,
    ) -> str:
        """Almacena una entrada de memoria de agente."""
        entry_id = uuid.uuid4()
        async with async_session() as db:
            entry = AgentMemoryEntry(
                id=entry_id,
                agent_type=agent_type,
                project_id=project_id,
                entry_type=entry_type,
                content=content,
                metadata_=metadata,
                embedding=embedding,
            )
            db.add(entry)
            await db.commit()
        return str(entry_id)

    async def recall_memory(
        self,
        agent_type: str,
        project_id: str,
        query_embedding: list[float],
        *,
        n_results: int = 5,
        entry_type: str | None = None,
    ) -> list[dict]:
        """Recupera memorias relevantes por similitud semántica."""
        async with async_session() as db:
            distance_expr = AgentMemoryEntry.embedding.cosine_distance(query_embedding)

            stmt = (
                select(
                    AgentMemoryEntry.content,
                    AgentMemoryEntry.metadata_,
                    AgentMemoryEntry.entry_type,
                    AgentMemoryEntry.created_at,
                    distance_expr.label("distance"),
                )
                .where(
                    AgentMemoryEntry.agent_type == agent_type,
                    AgentMemoryEntry.project_id == project_id,
                )
                .order_by(distance_expr)
                .limit(n_results)
            )

            if entry_type:
                stmt = stmt.where(AgentMemoryEntry.entry_type == entry_type)

            result = await db.execute(stmt)
            rows = result.all()

        return [
            {
                "content": row.content,
                "metadata": row.metadata_ or {},
                "entry_type": row.entry_type,
                "created_at": row.created_at.isoformat() if row.created_at else "",
                "relevance": max(0, 1 - float(row.distance)),
            }
            for row in rows
        ]


# Singleton
pgvector_store = PgVectorStore()
