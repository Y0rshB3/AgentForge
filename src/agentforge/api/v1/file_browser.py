"""File browser API — navegar y editar archivos de repos via Monaco editor.

Path traversal protection: todas las rutas se resuelven y se verifica
que están contenidas dentro del directorio base del repo.
"""

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from agentforge.config import settings
from agentforge.db.engine import async_session
from agentforge.db.models.repository import Repository

router = APIRouter(prefix="/repositories", tags=["file-browser"])
logger = logging.getLogger(__name__)

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2",
    ".ttf", ".eot", ".zip", ".tar", ".gz", ".pdf",
}


async def _get_repo_path(repo_id: str) -> str:
    async with async_session() as db:
        result = await db.execute(select(Repository).where(Repository.id == repo_id))
        repo = result.scalar_one_or_none()
        if not repo:
            raise HTTPException(404, "Repository not found")
        if repo.local_path:
            return repo.local_path
        repo_name = repo.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        return str(Path(settings.workspace_dir) / repo_name)


def _safe_resolve(base: str, user_path: str) -> Path:
    """Resuelve un path de usuario y verifica que esté dentro del base.

    Previene path traversal (../../etc/passwd).
    """
    base_resolved = Path(base).resolve()
    target = (base_resolved / user_path.lstrip("/")).resolve()

    if not str(target).startswith(str(base_resolved)):
        raise HTTPException(403, "Path traversal detected: access denied")

    return target


class FileEntry(BaseModel):
    name: str
    path: str
    is_dir: bool
    size: int = 0


class FileContent(BaseModel):
    path: str
    content: str
    language: str


class FileSave(BaseModel):
    content: str


@router.get("/{repo_id}/files", response_model=list[FileEntry])
async def list_files(repo_id: str, path: str = "/"):
    """Lista archivos y carpetas en un path del repo."""
    base = await _get_repo_path(repo_id)
    target = _safe_resolve(base, path)

    if not target.exists():
        raise HTTPException(404, f"Path not found: {path}")
    if not target.is_dir():
        raise HTTPException(400, "Path is not a directory")

    entries = []
    skip = {".git", "node_modules", "__pycache__", ".venv", "venv"}
    for item in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name)):
        if item.name in skip or item.name.startswith("."):
            continue
        rel = str(item.relative_to(Path(base).resolve()))
        entries.append(FileEntry(
            name=item.name,
            path=rel,
            is_dir=item.is_dir(),
            size=item.stat().st_size if item.is_file() else 0,
        ))
    return entries


@router.get("/{repo_id}/files/content", response_model=FileContent)
async def get_file_content(repo_id: str, path: str):
    """Lee el contenido de un archivo (para Monaco editor)."""
    base = await _get_repo_path(repo_id)
    target = _safe_resolve(base, path)

    if not target.exists() or not target.is_file():
        raise HTTPException(404, f"File not found: {path}")

    if target.suffix in BINARY_EXTENSIONS:
        raise HTTPException(400, "Binary files not supported")

    if target.stat().st_size > 1_000_000:
        raise HTTPException(400, "File too large (>1MB)")

    content = target.read_text(errors="replace")
    lang = _detect_language(target.suffix)

    return FileContent(path=path, content=content, language=lang)


@router.put("/{repo_id}/files/content")
async def save_file_content(repo_id: str, path: str, payload: FileSave):
    """Guarda cambios a un archivo (desde Monaco editor)."""
    base = await _get_repo_path(repo_id)
    target = _safe_resolve(base, path)

    if len(payload.content) > 1_000_000:
        raise HTTPException(400, "Content too large (>1MB)")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")

    logger.info("File saved: %s in repo %s", path, repo_id[:8])
    return {"message": "File saved", "path": path}


def _detect_language(ext: str) -> str:
    lang_map = {
        ".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript",
        ".tsx": "typescript", ".json": "json", ".yml": "yaml", ".yaml": "yaml",
        ".md": "markdown", ".html": "html", ".css": "css", ".scss": "scss",
        ".sql": "sql", ".sh": "shell", ".bash": "shell", ".go": "go",
        ".rs": "rust", ".java": "java", ".rb": "ruby", ".php": "php",
        ".vue": "vue", ".svelte": "svelte", ".toml": "toml", ".xml": "xml",
        ".dockerfile": "dockerfile", ".env": "dotenv",
    }
    return lang_map.get(ext, "plaintext")
