import logging

import chromadb

from agentforge.config import settings
from agentforge.rag.embeddings import get_embedding_provider

logger = logging.getLogger(__name__)


class ChromaManager:
    """Gestiona la conexión a ChromaDB y las colecciones por proyecto."""

    def __init__(self):
        self._client: chromadb.HttpClient | None = None

    @property
    def client(self) -> chromadb.HttpClient:
        if self._client is None:
            self._client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
            )
        return self._client

    def get_collection(self, project_id: str) -> chromadb.Collection:
        collection_name = f"project_{project_id.replace('-', '_')}"
        provider = get_embedding_provider()
        return self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine", "dimension": provider.dimension},
        )

    def delete_collection(self, project_id: str) -> None:
        collection_name = f"project_{project_id.replace('-', '_')}"
        try:
            self.client.delete_collection(collection_name)
        except Exception:
            logger.warning("Collection %s not found for deletion", collection_name)


chroma_manager = ChromaManager()
