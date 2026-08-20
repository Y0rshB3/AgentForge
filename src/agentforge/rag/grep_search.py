import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".nuxt", "target"}
SEARCHABLE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".md", ".txt", ".yml", ".yaml", ".toml", ".json",
    ".sql", ".sh", ".vue", ".svelte", ".html", ".css", ".scss",
}
MAX_FILE_SIZE = 500_000
MAX_RESULTS = 50
CONTEXT_LINES = 3


@dataclass
class GrepMatch:
    file_path: str
    line_number: int
    line_content: str
    context_before: list[str] = field(default_factory=list)
    context_after: list[str] = field(default_factory=list)

    @property
    def context_block(self) -> str:
        parts = []
        for i, line in enumerate(self.context_before):
            ln = self.line_number - len(self.context_before) + i
            parts.append(f"  {ln}: {line}")
        parts.append(f"> {self.line_number}: {self.line_content}")
        for i, line in enumerate(self.context_after):
            ln = self.line_number + 1 + i
            parts.append(f"  {ln}: {line}")
        return "\n".join(parts)


class GrepSearch:
    """Búsqueda exacta y regex en archivos del repositorio.

    Más preciso que embeddings para: nombres de funciones, imports, strings exactos,
    variables, rutas de archivos, patrones de código.
    """

    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)

    def search(
        self,
        pattern: str,
        *,
        file_glob: str | None = None,
        case_sensitive: bool = True,
        max_results: int = MAX_RESULTS,
        context_lines: int = CONTEXT_LINES,
    ) -> list[GrepMatch]:
        """Busca un patrón (texto o regex) en el repositorio.

        Args:
            pattern: texto exacto o regex a buscar
            file_glob: filtrar por extensión (e.g. "*.py", "*.ts")
            case_sensitive: si False, ignora mayúsculas
            max_results: máximo de coincidencias a retornar
            context_lines: líneas de contexto antes/después
        """
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            compiled = re.compile(pattern, flags)
        except re.error:
            compiled = re.compile(re.escape(pattern), flags)

        matches: list[GrepMatch] = []

        for file_path in self._walk_files(file_glob):
            if len(matches) >= max_results:
                break
            file_matches = self._search_file(file_path, compiled, context_lines)
            for m in file_matches:
                matches.append(m)
                if len(matches) >= max_results:
                    break

        return matches

    def search_function(self, function_name: str, language: str | None = None) -> list[GrepMatch]:
        """Busca definiciones de funciones/métodos por nombre."""
        patterns = {
            "py": rf"(?:def|class)\s+{re.escape(function_name)}\s*[\(:]",
            "js": rf"(?:function|const|let|var|class)\s+{re.escape(function_name)}\s*[\(={{]",
            "ts": rf"(?:function|const|let|var|class|interface|type|export)\s+{re.escape(function_name)}\s*[\(<{{=:]",
            "go": rf"func\s+(?:\([^)]*\)\s+)?{re.escape(function_name)}\s*\(",
            "rs": rf"(?:fn|struct|enum|trait|impl)\s+{re.escape(function_name)}\s*[<({{]",
            "java": rf"(?:public|private|protected|static|\s)+\w+\s+{re.escape(function_name)}\s*\(",
        }

        if language and language in patterns:
            return self.search(patterns[language], file_glob=f"*.{language}", context_lines=5)

        all_matches: list[GrepMatch] = []
        for lang, pat in patterns.items():
            all_matches.extend(self.search(pat, file_glob=f"*.{lang}", context_lines=5, max_results=10))
        return all_matches[:MAX_RESULTS]

    def search_imports(self, module_name: str) -> list[GrepMatch]:
        """Busca imports/requires de un módulo."""
        patterns = [
            rf"from\s+{re.escape(module_name)}\s+import",
            rf"import\s+{re.escape(module_name)}",
            rf"require\s*\(\s*['\"].*{re.escape(module_name)}",
            rf"from\s+['\"].*{re.escape(module_name)}",
        ]
        combined = "|".join(f"(?:{p})" for p in patterns)
        return self.search(combined, max_results=30)

    def format_results(self, matches: list[GrepMatch], max_chars: int = 4000) -> str:
        """Formatea resultados de búsqueda para incluir en el contexto del agente."""
        if not matches:
            return ""

        parts = []
        total = 0
        for m in matches:
            block = f"--- {m.file_path}:{m.line_number} ---\n{m.context_block}\n"
            if total + len(block) > max_chars:
                parts.append(f"... (+{len(matches) - len(parts)} resultados más)")
                break
            parts.append(block)
            total += len(block)

        return "\n".join(parts)

    def _walk_files(self, file_glob: str | None = None):
        glob_ext = None
        if file_glob and file_glob.startswith("*."):
            glob_ext = file_glob[1:]  # ".py", ".ts", etc.

        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                path = Path(root) / f
                if glob_ext:
                    if path.suffix != glob_ext:
                        continue
                elif path.suffix not in SEARCHABLE_EXTENSIONS:
                    continue
                try:
                    if path.stat().st_size < MAX_FILE_SIZE:
                        yield path
                except OSError:
                    continue

    def _search_file(
        self, path: Path, pattern: re.Pattern, context_lines: int
    ) -> list[GrepMatch]:
        try:
            content = path.read_text(errors="ignore")
        except Exception:
            return []

        lines = content.split("\n")
        matches = []

        for i, line in enumerate(lines):
            if pattern.search(line):
                relative = str(path.relative_to(self.repo_path))
                ctx_before = lines[max(0, i - context_lines) : i]
                ctx_after = lines[i + 1 : i + 1 + context_lines]
                matches.append(GrepMatch(
                    file_path=relative,
                    line_number=i + 1,
                    line_content=line,
                    context_before=ctx_before,
                    context_after=ctx_after,
                ))

        return matches
