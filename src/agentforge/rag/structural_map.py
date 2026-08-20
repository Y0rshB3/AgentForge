import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".nuxt", "target"}

# Categorías por convención de nombres y rutas
CATEGORY_PATTERNS: list[tuple[str, str]] = [
    ("entrypoints", r"(?:main|app|index|server|manage)\.\w+$"),
    ("api_routes", r"(?:routes?|endpoints?|controllers?|views?|api|handlers?)/"),
    ("models", r"(?:models?|schemas?|entities|types)/"),
    ("services", r"(?:services?|usecases?|domain|business)/"),
    ("database", r"(?:migrations?|alembic|db|database|seeds?|fixtures?)/"),
    ("tests", r"(?:tests?|spec|__tests__|e2e|cypress)/"),
    ("config", r"(?:config|settings|\.env|docker|nginx|\.ya?ml$|\.toml$|\.ini$)"),
    ("frontend_components", r"(?:components?|pages?|views?|layouts?|widgets?)/.*\.(?:vue|tsx|jsx|svelte)$"),
    ("frontend_state", r"(?:stores?|state|redux|pinia|context)/"),
    ("frontend_styles", r"(?:styles?|css|scss|themes?)/"),
    ("utils", r"(?:utils?|helpers?|lib|common|shared)/"),
    ("workers", r"(?:workers?|jobs?|tasks?|queues?|consumers?|celery)/"),
    ("integrations", r"(?:integrations?|adapters?|connectors?|plugins?|providers?)/"),
    ("auth", r"(?:auth|security|permissions?|rbac|jwt)/"),
    ("docs", r"(?:docs?|documentation|README|CHANGELOG)"),
    ("ci_cd", r"(?:\.github|\.gitlab|\.circleci|Jenkinsfile|Makefile|Dockerfile)"),
]


@dataclass
class FileEntry:
    path: str
    language: str
    size: int
    symbols: list[str] = field(default_factory=list)


@dataclass
class StructuralCategory:
    name: str
    files: list[FileEntry] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.files)


class StructuralMap:
    """Genera un mapa categorizado e inteligente del repositorio.

    En lugar de una lista plana de archivos, clasifica por categoría (api, models,
    services, tests, etc.) y extrae símbolos principales (funciones, clases).
    """

    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)

    def generate(self) -> dict[str, StructuralCategory]:
        """Escanea el repo y genera el mapa estructural categorizado."""
        categories: dict[str, StructuralCategory] = {}
        for name, _ in CATEGORY_PATTERNS:
            categories[name] = StructuralCategory(name=name)
        categories["other"] = StructuralCategory(name="other")

        for file_path in self._walk_files():
            relative = str(file_path.relative_to(self.repo_path))
            language = file_path.suffix.lstrip(".")
            size = file_path.stat().st_size

            symbols = self._extract_symbols(file_path)
            entry = FileEntry(path=relative, language=language, size=size, symbols=symbols)

            categorized = False
            for cat_name, pattern in CATEGORY_PATTERNS:
                if re.search(pattern, relative, re.IGNORECASE):
                    categories[cat_name].files.append(entry)
                    categorized = True
                    break

            if not categorized:
                categories["other"].files.append(entry)

        # Eliminar categorías vacías
        return {k: v for k, v in categories.items() if v.files}

    def generate_summary(self, max_chars: int = 6000) -> str:
        """Genera un resumen legible del mapa estructural para incluir en el contexto."""
        categories = self.generate()

        parts = []
        total = 0

        # Resumen general
        total_files = sum(c.count for c in categories.values())
        languages = {}
        for cat in categories.values():
            for f in cat.files:
                languages[f.language] = languages.get(f.language, 0) + 1

        top_langs = sorted(languages.items(), key=lambda x: x[1], reverse=True)[:5]
        lang_str = ", ".join(f"{lang}({count})" for lang, count in top_langs)
        header = f"Repositorio: {total_files} archivos | Lenguajes: {lang_str}\n"
        parts.append(header)
        total += len(header)

        # Detalle por categoría
        for cat_name, cat in sorted(categories.items(), key=lambda x: x[1].count, reverse=True):
            if total > max_chars:
                parts.append(f"... (+{len(categories) - len(parts) + 1} categorías más)")
                break

            section = f"\n## {cat_name} ({cat.count} archivos)\n"

            # Mostrar archivos con sus símbolos principales
            file_lines = []
            for f in cat.files[:20]:  # max 20 por categoría
                if f.symbols:
                    syms = ", ".join(f.symbols[:5])
                    file_lines.append(f"  {f.path} [{syms}]")
                else:
                    file_lines.append(f"  {f.path}")

            if cat.count > 20:
                file_lines.append(f"  ... (+{cat.count - 20} más)")

            section += "\n".join(file_lines) + "\n"

            if total + len(section) > max_chars:
                # Versión compacta: solo nombres
                section = f"\n## {cat_name} ({cat.count} archivos)\n"
                section += "\n".join(f"  {f.path}" for f in cat.files[:10]) + "\n"
                if cat.count > 10:
                    section += f"  ... (+{cat.count - 10} más)\n"

            parts.append(section)
            total += len(section)

        return "\n".join(parts)

    def get_category_files(self, category: str) -> list[str]:
        """Retorna rutas de archivos de una categoría específica."""
        categories = self.generate()
        cat = categories.get(category)
        if not cat:
            return []
        return [f.path for f in cat.files]

    def find_related_files(self, file_path: str) -> list[str]:
        """Encuentra archivos relacionados (mismo directorio, mismo nombre base, tests)."""
        target = Path(file_path)
        stem = target.stem
        parent = str(target.parent)

        related = []
        for fp in self._walk_files():
            rel = str(fp.relative_to(self.repo_path))
            # Mismo directorio
            same_dir = str(Path(rel).parent) == parent and rel != file_path
            same_base = fp.stem in (stem, f"{stem}_test", f"test_{stem}", f"{stem}.test", f"{stem}.spec")
            if same_dir or same_base:
                related.append(rel)

        return related[:20]

    def _walk_files(self):
        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                path = Path(root) / f
                if path.suffix and not path.name.startswith("."):
                    try:
                        if path.stat().st_size < 500_000:
                            yield path
                    except OSError:
                        continue

    def _extract_symbols(self, path: Path) -> list[str]:
        """Extrae nombres de funciones, clases y exports principales."""
        try:
            content = path.read_text(errors="ignore")
        except Exception:
            return []

        symbols = []
        ext = path.suffix

        if ext == ".py":
            for m in re.finditer(r"^(?:class|def)\s+(\w+)", content, re.MULTILINE):
                symbols.append(m.group(1))
        elif ext in (".js", ".ts", ".jsx", ".tsx"):
            for m in re.finditer(
                r"^(?:export\s+)?(?:default\s+)?(?:function|class|const|interface|type)\s+(\w+)",
                content, re.MULTILINE,
            ):
                symbols.append(m.group(1))
        elif ext == ".go":
            for m in re.finditer(r"^(?:func|type)\s+(\w+)", content, re.MULTILINE):
                symbols.append(m.group(1))
        elif ext in (".java", ".rs"):
            for m in re.finditer(
                r"^(?:pub\s+)?(?:fn|struct|enum|trait|class|interface)\s+(\w+)",
                content, re.MULTILINE,
            ):
                symbols.append(m.group(1))

        return symbols[:15]
