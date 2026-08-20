import os
import tempfile

from agentforge.rag.file_tools import FileTools


def _create_test_repo():
    tmpdir = tempfile.mkdtemp()

    os.makedirs(os.path.join(tmpdir, "src", "api"))
    with open(os.path.join(tmpdir, "src", "api", "users.py"), "w") as f:
        f.write(
            "from fastapi import APIRouter\n\n"
            "router = APIRouter()\n\n"
            "class UserController:\n"
            "    def list_users(self):\n"
            "        pass\n\n"
            "    def get_user(self, id: int):\n"
            "        pass\n\n"
            "def create_user(data: dict):\n"
            "    pass\n"
        )

    with open(os.path.join(tmpdir, "src", "api", "auth.py"), "w") as f:
        f.write(
            "from src.api.users import UserController\n\n"
            "class AuthService:\n"
            "    pass\n"
        )

    with open(os.path.join(tmpdir, "config.json"), "w") as f:
        f.write('{"debug": true}')

    return tmpdir


def test_read_file():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    content = ft.read_file("src/api/users.py")
    assert "UserController" in content
    assert "list_users" in content


def test_read_file_with_line_range():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    content = ft.read_file("src/api/users.py", start_line=0, end_line=3)
    assert "from fastapi" in content
    # Should have line numbers
    assert "1:" in content


def test_read_file_not_found():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    result = ft.read_file("nonexistent.py")
    assert "Error" in result or "no encontrado" in result


def test_find_file():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    results = ft.find_file("users.py")
    assert len(results) >= 1
    assert any("users.py" in r for r in results)


def test_find_file_pattern():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    results = ft.find_file("*.py")
    assert len(results) >= 2  # users.py, auth.py


def test_find_file_no_results():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    results = ft.find_file("nonexistent_xyz.rb")
    assert len(results) == 0


def test_get_symbols():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    symbols = ft.get_symbols("src/api/users.py")
    assert len(symbols) >= 2  # UserController (class) + create_user (top-level def)
    names = [s["name"] for s in symbols]
    assert "UserController" in names
    assert "create_user" in names  # top-level function

    # Check structure
    for s in symbols:
        assert "name" in s
        assert "type" in s
        assert "line" in s
        assert "signature" in s


def test_get_symbols_class_type():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    symbols = ft.get_symbols("src/api/users.py")
    class_symbols = [s for s in symbols if s["type"] == "class"]
    assert len(class_symbols) >= 1
    assert class_symbols[0]["name"] == "UserController"


def test_get_symbols_nonexistent():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    symbols = ft.get_symbols("nonexistent.py")
    assert symbols == []


def test_get_dependencies():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    deps = ft.get_dependencies("src/api/users.py")
    assert "imports" in deps
    assert "imported_by" in deps
    assert "fastapi" in deps["imports"]


def test_get_dependencies_imported_by():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    deps = ft.get_dependencies("src/api/users.py")
    # auth.py imports from users
    assert any("auth.py" in f for f in deps["imported_by"])


def test_resolve_path_partial():
    tmpdir = _create_test_repo()
    ft = FileTools(tmpdir)

    # Should resolve even with partial path via find
    result = ft._resolve_path("src/api/users.py")
    assert result is not None
    assert result.exists()
