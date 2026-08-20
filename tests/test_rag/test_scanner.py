import os
import tempfile
from pathlib import Path

from agentforge.rag.scanner import INDEXABLE_EXTENSIONS, SKIP_DIRS, ProjectScanner


def test_indexable_extensions():
    assert ".py" in INDEXABLE_EXTENSIONS
    assert ".js" in INDEXABLE_EXTENSIONS
    assert ".ts" in INDEXABLE_EXTENSIONS
    assert ".md" in INDEXABLE_EXTENSIONS
    assert ".exe" not in INDEXABLE_EXTENSIONS


def test_skip_dirs():
    assert ".git" in SKIP_DIRS
    assert "node_modules" in SKIP_DIRS
    assert "__pycache__" in SKIP_DIRS
    assert "src" not in SKIP_DIRS


def test_chunk_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = os.path.join(tmpdir, "test.py")
        content = "\n".join([f"line {i}" for i in range(200)])
        with open(test_file, "w") as f:
            f.write(content)

        scanner = ProjectScanner("test-project", tmpdir)
        chunks = scanner._chunk_file(Path(test_file))
        assert len(chunks) > 0
        combined = "\n".join(chunks)
        assert "line 0" in combined
        assert "line 199" in combined


def test_walk_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        os.makedirs(os.path.join(tmpdir, "src"))
        os.makedirs(os.path.join(tmpdir, ".git"))
        os.makedirs(os.path.join(tmpdir, "node_modules"))

        with open(os.path.join(tmpdir, "src", "main.py"), "w") as f:
            f.write("print('hello')")
        with open(os.path.join(tmpdir, ".git", "config"), "w") as f:
            f.write("git config")
        with open(os.path.join(tmpdir, "node_modules", "pkg.js"), "w") as f:
            f.write("module")
        with open(os.path.join(tmpdir, "image.png"), "wb") as f:
            f.write(b"\x89PNG")

        scanner = ProjectScanner("test-project", tmpdir)
        files = list(scanner._walk_files())

        file_names = [f.name for f in files]
        assert "main.py" in file_names
        assert "config" not in file_names
        assert "pkg.js" not in file_names
        assert "image.png" not in file_names


def test_get_project_structure():
    with tempfile.TemporaryDirectory() as tmpdir:
        os.makedirs(os.path.join(tmpdir, "src"))
        with open(os.path.join(tmpdir, "src", "main.py"), "w") as f:
            f.write("def main():\n    print('hello')\n")
        with open(os.path.join(tmpdir, "README.md"), "w") as f:
            f.write("# Test")

        scanner = ProjectScanner("test-project", tmpdir)
        structure = scanner.get_project_structure()

        assert "main.py" in structure
        assert "README.md" in structure


def test_extract_symbols():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = os.path.join(tmpdir, "models.py")
        with open(test_file, "w") as f:
            f.write("class UserModel:\n    pass\n\ndef get_user():\n    pass\n")

        scanner = ProjectScanner("test-project", tmpdir)
        symbols = scanner._extract_symbols(Path(test_file))
        assert "UserModel" in symbols
        assert "get_user" in symbols
