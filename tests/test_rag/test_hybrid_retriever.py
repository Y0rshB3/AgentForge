"""Tests para HybridRetriever.

Los tests de integración que necesitan pgvector están marcados con @pytest.mark.pgvector.
Los tests unitarios validan la lógica de extracción de keywords, deduplicación, y grep.
"""

import os
import tempfile

from agentforge.rag.hybrid_retriever import HybridRetriever, RetrievalResult


def _create_test_repo():
    tmpdir = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmpdir, "src", "api"))
    os.makedirs(os.path.join(tmpdir, "src", "models"))

    with open(os.path.join(tmpdir, "src", "api", "users.py"), "w") as f:
        f.write(
            "from fastapi import APIRouter\n"
            "from src.models.user import User\n\n"
            "router = APIRouter()\n\n"
            "@router.get('/users')\n"
            "async def list_users():\n"
            "    return User.query.all()\n\n"
            "@router.post('/users')\n"
            "async def create_user(data: dict):\n"
            "    user = User(**data)\n"
            "    return user\n"
        )

    with open(os.path.join(tmpdir, "src", "models", "user.py"), "w") as f:
        f.write(
            "class User:\n"
            "    def __init__(self, name: str, email: str):\n"
            "        self.name = name\n"
            "        self.email = email\n\n"
            "    def validate_email(self):\n"
            "        return '@' in self.email\n"
        )

    return tmpdir


def test_extract_keywords_code_identifiers():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    keywords = retriever._extract_keywords("buscar la función validate_email en User model")
    assert "validate_email" in keywords
    assert "User" in keywords
    # Stopwords should be filtered
    assert "buscar" not in keywords
    assert "función" not in keywords


def test_extract_keywords_quoted_strings():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    keywords = retriever._extract_keywords('find "getProfile" method')
    assert "getProfile" in keywords


def test_extract_keywords_empty():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    keywords = retriever._extract_keywords("el de la en")
    assert len(keywords) == 0


def test_grep_search_finds_functions():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    results = retriever._grep_search(["validate_email"], weight=1.0)
    assert len(results) >= 1
    assert results[0].source == "grep"
    assert results[0].file_path.endswith("user.py")


def test_grep_search_finds_imports():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    results = retriever._grep_search(["APIRouter"], weight=1.0)
    assert len(results) >= 1
    assert any("users.py" in r.file_path for r in results)


def test_deduplicate_same_file_line():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    results = [
        RetrievalResult(content="code1", source="grep", file_path="a.py", relevance=0.8, line_number=10),
        RetrievalResult(content="code2", source="hybrid", file_path="a.py", relevance=0.9, line_number=11),
    ]

    deduped = retriever._deduplicate(results)
    assert len(deduped) == 1
    assert deduped[0].relevance == 0.9  # higher relevance wins


def test_deduplicate_different_files():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    results = [
        RetrievalResult(content="code1", source="grep", file_path="a.py", relevance=0.8, line_number=10),
        RetrievalResult(content="code2", source="grep", file_path="b.py", relevance=0.7, line_number=10),
    ]

    deduped = retriever._deduplicate(results)
    assert len(deduped) == 2


def test_deduplicate_boost_multi_source():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    results = [
        RetrievalResult(content="code1", source="grep", file_path="a.py", relevance=0.9, line_number=10),
        RetrievalResult(content="code2", source="hybrid", file_path="a.py", relevance=0.5, line_number=11),
    ]

    deduped = retriever._deduplicate(results)
    assert len(deduped) == 1
    # Winner gets boosted because it appeared in multiple sources
    assert deduped[0].relevance >= 0.9


def test_search_code_via_retriever():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    result = retriever.search_code("list_users")
    assert "users.py" in result
    assert "list_users" in result


def test_read_file_via_retriever():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    content = retriever.read_file("src/models/user.py")
    assert "class User" in content


def test_find_file_via_retriever():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    files = retriever.find_file("user.py")
    assert any("user.py" in f for f in files)


def test_get_symbols_via_retriever():
    tmpdir = _create_test_repo()
    retriever = HybridRetriever("test-project", tmpdir)

    symbols = retriever.get_symbols("src/models/user.py")
    names = [s["name"] for s in symbols]
    assert "User" in names  # class-level symbol
