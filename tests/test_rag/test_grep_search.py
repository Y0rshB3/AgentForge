import os
import tempfile

from agentforge.rag.grep_search import GrepSearch


def _create_test_repo():
    """Crea un repo temporal con archivos para testing."""
    tmpdir = tempfile.mkdtemp()

    # Python file
    os.makedirs(os.path.join(tmpdir, "src"))
    with open(os.path.join(tmpdir, "src", "auth.py"), "w") as f:
        f.write(
            "from fastapi import Depends\n"
            "from jwt import decode\n\n"
            "class AuthService:\n"
            "    def verify_token(self, token: str) -> dict:\n"
            "        return decode(token, 'secret')\n\n"
            "    def get_current_user(self, token: str):\n"
            "        payload = self.verify_token(token)\n"
            "        return payload['sub']\n"
        )

    # JS file
    with open(os.path.join(tmpdir, "src", "api.js"), "w") as f:
        f.write(
            "import axios from 'axios';\n\n"
            "export function fetchUsers() {\n"
            "    return axios.get('/api/users');\n"
            "}\n\n"
            "export function createUser(data) {\n"
            "    return axios.post('/api/users', data);\n"
            "}\n"
        )

    # Config file
    with open(os.path.join(tmpdir, "config.yaml"), "w") as f:
        f.write("database:\n  host: localhost\n  port: 5432\n")

    return tmpdir


def test_search_exact_text():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("verify_token")
    assert len(results) >= 1
    assert any("auth.py" in m.file_path for m in results)
    assert any("verify_token" in m.line_content for m in results)


def test_search_regex():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search(r"def \w+\(self")
    assert len(results) >= 2  # verify_token, get_current_user


def test_search_case_insensitive():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("authservice", case_sensitive=False)
    assert len(results) >= 1
    assert any("AuthService" in m.line_content for m in results)


def test_search_with_file_glob():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("import", file_glob="*.py")
    assert all(m.file_path.endswith(".py") for m in results)


def test_search_no_results():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("nonexistent_function_xyz123")
    assert len(results) == 0


def test_search_context_lines():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("verify_token", context_lines=2)
    assert len(results) >= 1
    match = results[0]
    assert len(match.context_before) <= 2
    assert len(match.context_after) <= 2


def test_search_function():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search_function("verify_token", language="py")
    assert len(results) >= 1
    assert any("def" in m.line_content for m in results)


def test_search_function_js():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search_function("fetchUsers", language="js")
    assert len(results) >= 1
    assert any("function" in m.line_content for m in results)


def test_search_imports():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search_imports("jwt")
    assert len(results) >= 1
    assert any("jwt" in m.line_content for m in results)


def test_format_results():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    matches = grep.search("verify_token")
    formatted = grep.format_results(matches)
    assert "auth.py" in formatted
    assert "verify_token" in formatted


def test_format_results_empty():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    formatted = grep.format_results([])
    assert formatted == ""


def test_max_results():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("import", max_results=1)
    assert len(results) <= 1


def test_context_block():
    tmpdir = _create_test_repo()
    grep = GrepSearch(tmpdir)

    results = grep.search("AuthService")
    assert len(results) >= 1
    block = results[0].context_block
    assert ">" in block  # la línea matcheada tiene >
    assert str(results[0].line_number) in block
