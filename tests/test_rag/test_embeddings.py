"""Tests para el módulo de embeddings."""

from unittest.mock import patch

from agentforge.rag.embeddings import (
    EmbeddingProvider,
    LocalEmbeddingProvider,
    NomicCodeEmbeddingProvider,
    get_embedding_provider,
)


def test_embedding_provider_is_abstract():
    """EmbeddingProvider no se puede instanciar directamente."""
    try:
        EmbeddingProvider()
        raise AssertionError("Should have raised TypeError")
    except TypeError:
        pass


def test_get_embedding_provider_returns_provider():
    """Factory retorna un provider válido."""
    # Reset singleton
    import agentforge.rag.embeddings as mod
    mod._provider = None

    with (
        patch.object(mod.settings, "embedding_provider", "local"),
        patch.object(mod.settings, "embedding_model", "all-MiniLM-L6-v2"),
    ):
        provider = get_embedding_provider()
        assert isinstance(provider, EmbeddingProvider)

    mod._provider = None  # cleanup


def test_nomic_provider_dimension():
    """NomicCodeEmbeddingProvider tiene dimensión 768."""
    # Solo verificamos la clase, no instanciamos (requiere descarga de modelo)
    assert NomicCodeEmbeddingProvider.__doc__ is not None
    assert "768" in NomicCodeEmbeddingProvider.__doc__


def test_local_provider_has_embed_method():
    """LocalEmbeddingProvider tiene método embed."""
    assert hasattr(LocalEmbeddingProvider, "embed")
    assert hasattr(LocalEmbeddingProvider, "dimension")


def test_provider_factory_local():
    """Factory con 'local' retorna LocalEmbeddingProvider."""
    import agentforge.rag.embeddings as mod
    mod._provider = None

    with (
        patch.object(mod.settings, "embedding_provider", "local"),
        patch.object(mod.settings, "embedding_model", "all-MiniLM-L6-v2"),
    ):
        provider = get_embedding_provider()
        assert isinstance(provider, LocalEmbeddingProvider)

    mod._provider = None


def test_provider_factory_nomic():
    """Factory con 'nomic' retorna NomicCodeEmbeddingProvider."""
    import agentforge.rag.embeddings as mod
    mod._provider = None

    # Mock the SentenceTransformer to avoid downloading the model
    with (
        patch("agentforge.rag.embeddings.NomicCodeEmbeddingProvider.__init__", return_value=None),
        patch.object(mod.settings, "embedding_provider", "nomic"),
    ):
        provider = get_embedding_provider()
        assert isinstance(provider, NomicCodeEmbeddingProvider)

    mod._provider = None
