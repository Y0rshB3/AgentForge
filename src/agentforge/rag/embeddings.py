import logging
from abc import ABC, abstractmethod

from agentforge.config import settings

logger = logging.getLogger(__name__)


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        ...

    @property
    @abstractmethod
    def dimension(self) -> int:
        ...


class LocalEmbeddingProvider(EmbeddingProvider):
    """Embeddings gratuitos usando sentence-transformers (local, sin API key)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        self._dimension = self._model.get_sentence_embedding_dimension()
        logger.info("Local embedding model loaded: %s (dim=%d)", model_name, self._dimension)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    @property
    def dimension(self) -> int:
        return self._dimension


class NomicCodeEmbeddingProvider(EmbeddingProvider):
    """Embeddings optimizados para código usando nomic-embed-code (local, gratis).

    Significativamente mejor que all-MiniLM-L6-v2 para búsqueda de código:
    entiende nombres de funciones, patrones sintácticos, imports, y estructura.
    768 dimensiones.
    """

    def __init__(self, model_name: str = "nomic-ai/nomic-embed-code"):
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name, trust_remote_code=True, device="cpu")
        self._dimension = 768
        logger.info("Nomic code embedding model loaded: %s (dim=%d)", model_name, self._dimension)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        # Truncate to 768 dims (Matryoshka dimensionality reduction)
        return embeddings[:, :self._dimension].tolist()

    async def embed_query(self, text: str) -> list[float]:
        """Embeds a search query (uses 'search_query: ' prefix for nomic)."""
        prefixed = f"search_query: {text}"
        result = await self.embed([prefixed])
        return result[0]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embeds documents/code chunks (uses 'search_document: ' prefix)."""
        prefixed = [f"search_document: {t}" for t in texts]
        return await self.embed(prefixed)

    @property
    def dimension(self) -> int:
        return self._dimension


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """Embeddings via OpenAI API (text-embedding-3-small). Requiere OPENAI_API_KEY."""

    def __init__(self, model: str = "text-embedding-3-small"):
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._model = model
        self._dimension = 1536

    async def embed(self, texts: list[str]) -> list[list[float]]:
        all_embeddings = []
        batch_size = 2048
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = await self._client.embeddings.create(model=self._model, input=batch)
            all_embeddings.extend([item.embedding for item in response.data])
        return all_embeddings

    @property
    def dimension(self) -> int:
        return self._dimension


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    """Factory que retorna el provider según configuración.
    - EMBEDDING_PROVIDER=nomic  → nomic-embed-code (gratis, optimizado para código, default)
    - EMBEDDING_PROVIDER=local  → sentence-transformers genérico
    - EMBEDDING_PROVIDER=openai → OpenAI API (requiere OPENAI_API_KEY)
    """
    global _provider
    if _provider is None:
        if settings.embedding_provider == "openai" and settings.openai_api_key:
            _provider = OpenAIEmbeddingProvider()
            logger.info("Using OpenAI embeddings")
        elif settings.embedding_provider == "local":
            _provider = LocalEmbeddingProvider(settings.embedding_model)
            logger.info("Using local embeddings (sentence-transformers)")
        else:
            # Default: nomic-embed-code (optimizado para código)
            _provider = NomicCodeEmbeddingProvider(settings.embedding_model)
            logger.info("Using Nomic code embeddings")
    return _provider


async def get_embeddings(texts: list[str]) -> list[list[float]]:
    provider = get_embedding_provider()
    return await provider.embed(texts)


async def get_query_embedding(text: str) -> list[float]:
    """Genera embedding para un query de búsqueda (con prefijo si el provider lo soporta)."""
    provider = get_embedding_provider()
    if hasattr(provider, "embed_query"):
        return await provider.embed_query(text)
    result = await provider.embed([text])
    return result[0]


async def get_document_embeddings(texts: list[str]) -> list[list[float]]:
    """Genera embeddings para documentos/chunks (con prefijo si el provider lo soporta)."""
    provider = get_embedding_provider()
    if hasattr(provider, "embed_documents"):
        return await provider.embed_documents(texts)
    return await provider.embed(texts)
