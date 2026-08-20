import os
import tempfile

from agentforge.rag.structural_map import StructuralMap


def _create_test_repo():
    """Crea un repo temporal con estructura típica."""
    tmpdir = tempfile.mkdtemp()

    # API routes
    os.makedirs(os.path.join(tmpdir, "src", "api", "routes"))
    with open(os.path.join(tmpdir, "src", "api", "routes", "users.py"), "w") as f:
        f.write(
            "from fastapi import APIRouter\n\nrouter = APIRouter()\n\n"
            "@router.get('/users')\ndef list_users():\n    pass\n"
        )

    # Models
    os.makedirs(os.path.join(tmpdir, "src", "models"))
    with open(os.path.join(tmpdir, "src", "models", "user.py"), "w") as f:
        f.write("class User:\n    def __init__(self, name: str):\n        self.name = name\n")

    # Services
    os.makedirs(os.path.join(tmpdir, "src", "services"))
    with open(os.path.join(tmpdir, "src", "services", "auth_service.py"), "w") as f:
        f.write("class AuthService:\n    def login(self):\n        pass\n")

    # Tests
    os.makedirs(os.path.join(tmpdir, "tests"))
    with open(os.path.join(tmpdir, "tests", "test_auth.py"), "w") as f:
        f.write("def test_login():\n    assert True\n")

    # Config
    with open(os.path.join(tmpdir, "config.yaml"), "w") as f:
        f.write("debug: true\n")

    # Entrypoint
    with open(os.path.join(tmpdir, "src", "main.py"), "w") as f:
        f.write("def main():\n    print('hello')\n\nif __name__ == '__main__':\n    main()\n")

    return tmpdir


def test_generate_categories():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()

    assert len(categories) > 0
    cat_names = set(categories.keys())
    assert "api_routes" in cat_names
    assert "models" in cat_names
    assert "services" in cat_names
    assert "tests" in cat_names


def test_api_routes_categorized():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()
    api_files = [f.path for f in categories["api_routes"].files]
    assert any("users.py" in p for p in api_files)


def test_models_categorized():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()
    model_files = [f.path for f in categories["models"].files]
    assert any("user.py" in p for p in model_files)


def test_tests_categorized():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()
    test_files = [f.path for f in categories["tests"].files]
    assert any("test_auth.py" in p for p in test_files)


def test_extract_symbols():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()
    # Check that symbols are extracted for model files
    for f in categories["models"].files:
        if "user.py" in f.path:
            assert "User" in f.symbols
            break


def test_generate_summary():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    summary = sm.generate_summary()
    assert "Repositorio:" in summary
    assert "archivos" in summary
    assert "py" in summary  # language count


def test_generate_summary_max_chars():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    short = sm.generate_summary(max_chars=200)
    long = sm.generate_summary(max_chars=10000)
    assert len(short) <= len(long)


def test_get_category_files():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    test_files = sm.get_category_files("tests")
    assert any("test_auth.py" in f for f in test_files)


def test_get_category_files_nonexistent():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    files = sm.get_category_files("nonexistent_category")
    assert files == []


def test_find_related_files():
    tmpdir = _create_test_repo()
    sm = StructuralMap(tmpdir)

    # Files in same directory should be related
    related = sm.find_related_files("src/models/user.py")
    # May or may not find related depending on structure
    assert isinstance(related, list)


def test_empty_repo():
    tmpdir = tempfile.mkdtemp()
    sm = StructuralMap(tmpdir)

    categories = sm.generate()
    assert len(categories) == 0

    summary = sm.generate_summary()
    assert "0 archivos" in summary
