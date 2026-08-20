import logging
import os
from pathlib import Path

from agentforge.rag.embeddings import get_document_embeddings
from agentforge.rag.pgvector_store import pgvector_store
from agentforge.rag.structural_map import StructuralMap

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
    """Escanea un repositorio, genera chunks semánticos e indexa en PostgreSQL (pgvector)."""

    def __init__(self, project_id: str, repo_path: str):
        self.project_id = project_id
        self.repo_path = Path(repo_path)
        self._structure = StructuralMap(repo_path)

    async def scan(self, since_timestamp: float | None = None) -> int:
        """Escanea el repositorio e indexa en pgvector.

        Args:
            since_timestamp: si se provee, solo re-indexa archivos modificados después.
        """
        # Generar mapa estructural para categorizar archivos
        categories = self._structure.generate()
        file_categories = {}
        for cat_name, cat in categories.items():
            for f in cat.files:
                file_categories[f.path] = cat_name

        chunks: list[dict] = []
        texts: list[str] = []
        files_scanned = 0

        for file_path in self._walk_files():
            if since_timestamp is not None:
                try:
                    mtime = file_path.stat().st_mtime
                    if mtime < since_timestamp:
                        continue
                except OSError:
                    continue

            files_scanned += 1
            relative = str(file_path.relative_to(self.repo_path))
            language = file_path.suffix.lstrip(".")
            category = file_categories.get(relative, "other")
            symbols = self._extract_symbols(file_path)

            file_chunks = self._chunk_file(file_path)
            for i, chunk_text in enumerate(file_chunks):
                chunks.append({
                    "file_path": relative,
                    "chunk_index": i,
                    "content": chunk_text,
                    "language": language,
                    "category": category,
                    "symbols": symbols,
                })
                texts.append(chunk_text)

        if not chunks:
            mode = "incremental" if since_timestamp else "full"
            if since_timestamp:
                logger.info("No modified files since last scan for %s", self.project_id)
            else:
                logger.warning("No indexable files found in %s", self.repo_path)
            return 0

        mode = "incremental" if since_timestamp else "full"
        logger.info(
            "Generating embeddings for %d chunks (%s scan, %d files) from %s",
            len(chunks), mode, files_scanned, self.repo_path,
        )

        # Generar embeddings con nomic-embed-code (document prefix)
        embeddings = await get_document_embeddings(texts)

        # Upsert en PostgreSQL via pgvector
        batch_size = 100
        total_stored = 0
        for start in range(0, len(chunks), batch_size):
            end = start + batch_size
            stored = await pgvector_store.upsert_chunks(
                project_id=self.project_id,
                chunks=chunks[start:end],
                embeddings=embeddings[start:end],
            )
            total_stored += stored

        logger.info("Indexed %d chunks for project %s (%s)", total_stored, self.project_id, mode)
        return total_stored

    def get_project_structure(self) -> str:
        """Retorna el mapa estructural categorizado del proyecto."""
        return self._structure.generate_summary()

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

    def _extract_symbols(self, path: Path) -> list[str]:
        """Extrae nombres de funciones y clases principales."""
        return self._structure._extract_symbols(path)
