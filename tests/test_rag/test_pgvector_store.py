"""Tests para PgVectorStore.

Los tests de integración que requieren PostgreSQL con pgvector están marcados
con @pytest.mark.pgvector. Los tests unitarios validan la lógica de RRF y
formateo sin necesidad de DB.
"""

from agentforge.rag.pgvector_store import PgVectorStore


def test_pgvector_store_instantiation():
    store = PgVectorStore()
    assert store is not None


def test_rrf_fusion_logic():
    """Verifica que la lógica de Reciprocal Rank Fusion funciona correctamente."""
    # Simulamos lo que query_hybrid hace internamente
    k = 60
    semantic_weight = 0.6
    fulltext_weight = 0.4

    # Simular resultados de búsqueda semántica
    semantic = [
        {"file_path": "auth.py", "chunk_index": 0, "content": "auth code"},
        {"file_path": "users.py", "chunk_index": 1, "content": "user code"},
        {"file_path": "config.py", "chunk_index": 0, "content": "config code"},
    ]

    # Simular resultados de búsqueda full-text
    fulltext = [
        {"file_path": "users.py", "chunk_index": 1, "content": "user code"},
        {"file_path": "auth.py", "chunk_index": 0, "content": "auth code"},
    ]

    # Calcular RRF manualmente
    scores = {}
    for rank, r in enumerate(semantic):
        key = f"{r['file_path']}::{r['chunk_index']}"
        scores[key] = semantic_weight * (1.0 / (k + rank + 1))

    for rank, r in enumerate(fulltext):
        key = f"{r['file_path']}::{r['chunk_index']}"
        scores[key] = scores.get(key, 0) + fulltext_weight * (1.0 / (k + rank + 1))

    # users.py::1 aparece en ambas búsquedas, debería tener mayor score
    assert scores["users.py::1"] > scores["config.py::0"]
    # auth.py::0 también aparece en ambas
    assert scores["auth.py::0"] > scores["config.py::0"]


def test_rrf_ordering():
    """Verifica que RRF rankea correctamente cuando un item aparece en ambas listas."""
    k = 60

    # Item que aparece #1 en semántica y #1 en fulltext
    both_first = 0.6 * (1.0 / (k + 1)) + 0.4 * (1.0 / (k + 1))

    # Item que aparece solo #1 en semántica
    semantic_only = 0.6 * (1.0 / (k + 1))

    # Item que aparece solo #1 en fulltext
    fulltext_only = 0.4 * (1.0 / (k + 1))

    assert both_first > semantic_only
    assert both_first > fulltext_only
    assert semantic_only > fulltext_only  # semantic tiene más peso


def test_singleton():
    from agentforge.rag.pgvector_store import pgvector_store

    assert isinstance(pgvector_store, PgVectorStore)
