import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def write_file(workspace_path: str, relative_path: str, content: str) -> str:
    """Escribe un archivo en el workspace. Crea directorios intermedios si no existen."""
    full_path = Path(workspace_path) / relative_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(content, encoding="utf-8")
    logger.info("Written file: %s", relative_path)
    return str(full_path)


def read_file(workspace_path: str, relative_path: str) -> str | None:
    """Lee un archivo del workspace. Retorna None si no existe."""
    full_path = Path(workspace_path) / relative_path
    if not full_path.exists():
        return None
    return full_path.read_text(encoding="utf-8", errors="ignore")


def list_files(workspace_path: str, extensions: set[str] | None = None) -> list[str]:
    """Lista archivos del workspace, opcionalmente filtrados por extensión."""
    result = []
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv"}
    for root, dirs, files in os.walk(workspace_path):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            path = Path(root) / f
            if extensions is None or path.suffix in extensions:
                result.append(str(path.relative_to(workspace_path)))
    return sorted(result)
