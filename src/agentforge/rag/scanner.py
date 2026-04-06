import logging
import os
from pathlib import Path

from agentforge.rag.client import chroma_manager
from agentforge.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)

INDEXABLE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".md", ".txt", ".yml", ".yaml", ".toml", ".json",
    ".sql", ".sh", ".dockerfile", ".vue", ".svelte",
    ".html", ".css", ".scss",
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".nuxt", "target"}
MAX_CHUNK_SIZE = 1500
MAX_FILE_SIZE = 100_000


class ProjectScanner:
    """Escanea un repositorio clonado, genera chunks semánticos e indexa en ChromaDB."""

    def __init__(self, project_id: str, repo_path: str):
        self.project_id = project_id
        self.repo_path = Path(repo_path)
        self.collection = chroma_manager.get_collection(project_id)

    async def scan(self, since_timestamp: float | None = None) -> int:
        """Escanea el repositorio e indexa en ChromaDB.

        Args:
            since_timestamp: si se provee, solo re-indexa archivos modificados después de este timestamp.
                             Esto permite re-indexación incremental.
        """
        chunks: list[str] = []
        metadatas: list[dict] = []
        ids: list[str] = []
        files_scanned = 0

        for file_path in self._walk_files():
            # Re-indexación incremental: solo archivos modificados
            if since_timestamp is not None:
                try:
                    mtime = file_path.stat().st_mtime
                    if mtime < since_timestamp:
                        continue
                except OSError:
                    continue

            files_scanned += 1
            file_chunks = self._chunk_file(file_path)
            for i, chunk in enumerate(file_chunks):
                relative = str(file_path.relative_to(self.repo_path))
                chunk_id = f"{relative}::chunk_{i}"
                chunks.append(chunk)
                metadatas.append({
                    "file_path": relative,
                    "chunk_index": i,
                    "language": file_path.suffix.lstrip("."),
                })
                ids.append(chunk_id)

        if not chunks:
            if since_timestamp:
                logger.info("No modified files since last scan for %s", self.project_id)
            else:
                logger.warning("No indexable files found in %s", self.repo_path)
            return 0

        mode = "incremental" if since_timestamp else "full"
        logger.info("Generating embeddings for %d chunks (%s scan, %d files) from %s",
                     len(chunks), mode, files_scanned, self.repo_path)
        embeddings = await get_embeddings(chunks)

        batch_size = 100
        for start in range(0, len(chunks), batch_size):
            end = start + batch_size
            self.collection.upsert(
                ids=ids[start:end],
                documents=chunks[start:end],
                embeddings=embeddings[start:end],
                metadatas=metadatas[start:end],
            )

        logger.info("Indexed %d chunks for project %s (%s)", len(chunks), self.project_id, mode)
        return len(chunks)

    def get_project_structure(self) -> str:
        lines = []
        for file_path in sorted(self._walk_files()):
            relative = file_path.relative_to(self.repo_path)
            lines.append(str(relative))
        return "\n".join(lines[:200])

    def _walk_files(self):
        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                path = Path(root) / f
                if path.suffix in INDEXABLE_EXTENSIONS:
                    try:
                        if path.stat().st_size < MAX_FILE_SIZE:
                            yield path
                    except OSError:
                        continue

    def _chunk_file(self, path: Path) -> list[str]:
        try:
            content = path.read_text(errors="ignore")
        except Exception:
            return []

        if not content.strip():
            return []

        chunks = []
        lines = content.split("\n")
        current: list[str] = []
        current_size = 0

        for line in lines:
            current.append(line)
            current_size += len(line) + 1
            if current_size >= MAX_CHUNK_SIZE:
                chunks.append("\n".join(current))
                current = current[-3:]
                current_size = sum(len(ln) + 1 for ln in current)

        if current:
            chunks.append("\n".join(current))

        return chunks
