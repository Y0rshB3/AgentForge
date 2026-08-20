import logging

from agentforge.rag.embeddings import get_query_embedding
from agentforge.rag.pgvector_store import pgvector_store

logger = logging.getLogger(__name__)


class RetrievalEngine:
    """Recupera los chunks más relevantes de pgvector para enriquecer el prompt de los agentes."""

    def __init__(self, project_id: str):
        self.project_id = project_id

    async def query(self, query_text: str, n_results: int = 10) -> list[dict]:
        query_embedding = await get_query_embedding(query_text)
        return await pgvector_store.query_semantic(
            self.project_id, query_embedding, n_results=n_results,
        )

    async def get_context_string(self, query: str, n_results: int = 8) -> str:
        chunks = await self.query(query, n_results)
        if not chunks:
            return "No hay contexto previo indexado para este proyecto."

        parts = []
        for c in chunks:
            file_path = c.get("file_path", "unknown")
            parts.append(f"--- {file_path} ---\n{c['content']}")
        return "\n\n".join(parts)
