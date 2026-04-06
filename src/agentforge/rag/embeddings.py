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
    - EMBEDDING_PROVIDER=local  → sentence-transformers (gratis, default)
    - EMBEDDING_PROVIDER=openai → OpenAI API (requiere OPENAI_API_KEY)
    """
    global _provider
    if _provider is None:
        if settings.embedding_provider == "openai" and settings.openai_api_key:
            _provider = OpenAIEmbeddingProvider()
            logger.info("Using OpenAI embeddings")
        else:
            _provider = LocalEmbeddingProvider(settings.embedding_model)
            logger.info("Using local embeddings (sentence-transformers)")
    return _provider


async def get_embeddings(texts: list[str]) -> list[list[float]]:
    provider = get_embedding_provider()
    return await provider.embed(texts)
