import os
import tempfile

from agentforge.agents.backend.tools import list_files, read_file, write_file


def test_write_and_read_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        write_file(tmpdir, "src/main.py", "print('hello')")
        content = read_file(tmpdir, "src/main.py")
        assert content == "print('hello')"


def test_write_creates_directories():
    with tempfile.TemporaryDirectory() as tmpdir:
        write_file(tmpdir, "deep/nested/dir/file.py", "code")
        assert os.path.exists(os.path.join(tmpdir, "deep", "nested", "dir", "file.py"))


def test_read_nonexistent_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        result = read_file(tmpdir, "nonexistent.py")
        assert result is None


def test_list_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        write_file(tmpdir, "main.py", "code")
        write_file(tmpdir, "src/utils.py", "utils")
        write_file(tmpdir, "data.txt", "data")

        all_files = list_files(tmpdir)
        assert "main.py" in all_files
        assert "src/utils.py" in all_files
        assert "data.txt" in all_files


def test_list_files_with_filter():
    with tempfile.TemporaryDirectory() as tmpdir:
        write_file(tmpdir, "main.py", "code")
        write_file(tmpdir, "data.txt", "data")
        write_file(tmpdir, "style.css", "css")

        py_files = list_files(tmpdir, extensions={".py"})
        assert "main.py" in py_files
        assert "data.txt" not in py_files
