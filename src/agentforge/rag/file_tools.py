import logging
import os
import re
from pathlib import Path

logger = logging.getLogger(__name__)

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".nuxt", "target"}
MAX_READ_SIZE = 200_000


class FileTools:
    """Tools para que los agentes lean archivos y obtengan información puntual del repo.

    Complementa al RAG proporcionando acceso directo a archivos específicos,
    en lugar de depender solo de chunks/embeddings.
    """

    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)

    def read_file(self, file_path: str, start_line: int = 0, end_line: int | None = None) -> str:
        """Lee un archivo del repo, opcionalmente un rango de líneas.

        Args:
            file_path: ruta relativa al repo
            start_line: línea inicial (0-based)
            end_line: línea final (None = hasta el final)
        """
        full_path = self._resolve_path(file_path)
        if not full_path:
            return f"Error: archivo '{file_path}' no encontrado"

        try:
            content = full_path.read_text(errors="ignore")
        except Exception as e:
            return f"Error leyendo '{file_path}': {e}"

        if len(content) > MAX_READ_SIZE:
            content = content[:MAX_READ_SIZE] + "\n... (archivo truncado)"

        if start_line > 0 or end_line is not None:
            lines = content.split("\n")
            end = end_line if end_line is not None else len(lines)
            selected = lines[start_line:end]
            numbered = [f"{start_line + i + 1}: {line}" for i, line in enumerate(selected)]
            return "\n".join(numbered)

        return content

    def find_file(self, name_pattern: str, max_results: int = 20) -> list[str]:
        """Busca archivos por nombre (soporta glob patterns simples).

        Args:
            name_pattern: nombre o patrón (e.g. "user.py", "*.service.ts", "schema")
        """
        results = []

        # Convertir pattern simple a regex
        regex_pattern = name_pattern.replace(".", r"\.").replace("*", ".*")
        try:
            compiled = re.compile(regex_pattern, re.IGNORECASE)
        except re.error:
            compiled = re.compile(re.escape(name_pattern), re.IGNORECASE)

        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                if compiled.search(f):
                    path = Path(root) / f
                    relative = str(path.relative_to(self.repo_path))
                    results.append(relative)
                    if len(results) >= max_results:
                        return results

        return results

    def get_symbols(self, file_path: str) -> list[dict]:
        """Extrae funciones, clases, y sus firmas de un archivo.

        Retorna lista de {"name": str, "type": str, "line": int, "signature": str}
        """
        full_path = self._resolve_path(file_path)
        if not full_path:
            return []

        try:
            content = full_path.read_text(errors="ignore")
        except Exception:
            return []

        ext = full_path.suffix
        symbols = []

        if ext == ".py":
            symbols = self._extract_python_symbols(content)
        elif ext in (".js", ".ts", ".jsx", ".tsx"):
            symbols = self._extract_js_symbols(content)
        elif ext == ".go":
            symbols = self._extract_go_symbols(content)

        return symbols

    def get_dependencies(self, file_path: str) -> dict:
        """Analiza las dependencias (imports) de un archivo.

        Retorna {"imports": [...], "imported_by": [...]}
        """
        full_path = self._resolve_path(file_path)
        if not full_path:
            return {"imports": [], "imported_by": []}

        try:
            content = full_path.read_text(errors="ignore")
        except Exception:
            return {"imports": [], "imported_by": []}

        imports = self._extract_imports(content, full_path.suffix)

        # Buscar quién importa este archivo
        stem = full_path.stem
        imported_by = []
        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                p = Path(root) / f
                if p == full_path or p.suffix not in (".py", ".js", ".ts", ".jsx", ".tsx", ".go"):
                    continue
                try:
                    c = p.read_text(errors="ignore")
                    if stem in c and re.search(rf"(?:import|from|require).*{re.escape(stem)}", c):
                        imported_by.append(str(p.relative_to(self.repo_path)))
                except Exception:
                    continue
                if len(imported_by) >= 20:
                    break

        return {"imports": imports, "imported_by": imported_by}

    def _resolve_path(self, file_path: str) -> Path | None:
        """Resuelve ruta relativa a absoluta, validando que existe."""
        full = self.repo_path / file_path
        if full.exists() and full.is_file():
            return full
        # Intentar búsqueda parcial
        matches = self.find_file(Path(file_path).name, max_results=1)
        if matches:
            return self.repo_path / matches[0]
        return None

    def _extract_imports(self, content: str, ext: str) -> list[str]:
        imports = []
        if ext == ".py":
            for m in re.finditer(r"^(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", content, re.MULTILINE):
                imports.append(m.group(1) or m.group(2))
        elif ext in (".js", ".ts", ".jsx", ".tsx"):
            for m in re.finditer(r"""(?:import\s+.*?from\s+['"]([^'"]+)|require\s*\(\s*['"]([^'"]+))""", content):
                imports.append(m.group(1) or m.group(2))
        elif ext == ".go":
            for m in re.finditer(r'"([^"]+)"', content[:2000]):
                if "/" in m.group(1):
                    imports.append(m.group(1))
        return imports

    def _extract_python_symbols(self, content: str) -> list[dict]:
        symbols = []
        for m in re.finditer(r"^(class|def)\s+(\w+)(.*?):", content, re.MULTILINE):
            kind = "class" if m.group(1) == "class" else "function"
            line = content[:m.start()].count("\n") + 1
            sig = m.group(0).rstrip(":")
            symbols.append({"name": m.group(2), "type": kind, "line": line, "signature": sig})
        return symbols

    def _extract_js_symbols(self, content: str) -> list[dict]:
        symbols = []
        patterns = [
            (r"^(?:export\s+)?(?:default\s+)?function\s+(\w+)\s*\(([^)]*)\)", "function"),
            (r"^(?:export\s+)?(?:default\s+)?class\s+(\w+)", "class"),
            (r"^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(", "function"),
            (r"^(?:export\s+)?interface\s+(\w+)", "interface"),
            (r"^(?:export\s+)?type\s+(\w+)", "type"),
        ]
        for pat, kind in patterns:
            for m in re.finditer(pat, content, re.MULTILINE):
                line = content[:m.start()].count("\n") + 1
                symbols.append({"name": m.group(1), "type": kind, "line": line, "signature": m.group(0).strip()})
        return symbols

    def _extract_go_symbols(self, content: str) -> list[dict]:
        symbols = []
        for m in re.finditer(r"^(?:func|type)\s+(?:\([^)]*\)\s+)?(\w+)", content, re.MULTILINE):
            kind = "function" if m.group(0).startswith("func") else "type"
            line = content[:m.start()].count("\n") + 1
            symbols.append({"name": m.group(1), "type": kind, "line": line, "signature": m.group(0).strip()})
        return symbols
