import logging

from agentforge.rag.client import chroma_manager
from agentforge.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)


class RetrievalEngine:
    """Recupera los chunks más relevantes de ChromaDB para enriquecer el prompt de los agentes."""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.collection = chroma_manager.get_collection(project_id)

    async def query(self, query_text: str, n_results: int = 10) -> list[dict]:
        query_embedding = await get_embeddings([query_text])
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        chunks = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                chunks.append({
                    "content": doc,
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                })
        return chunks

    async def get_context_string(self, query: str, n_results: int = 8) -> str:
        chunks = await self.query(query, n_results)
        if not chunks:
            return "No hay contexto previo indexado para este proyecto."

        parts = []
        for c in chunks:
            file_path = c["metadata"].get("file_path", "unknown")
            parts.append(f"--- {file_path} ---\n{c['content']}")
        return "\n\n".join(parts)
