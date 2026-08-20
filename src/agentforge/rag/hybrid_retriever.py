import logging
import re
from dataclasses import dataclass, field

from agentforge.rag.embeddings import get_query_embedding
from agentforge.rag.file_tools import FileTools
from agentforge.rag.grep_search import GrepSearch
from agentforge.rag.pgvector_store import pgvector_store
from agentforge.rag.structural_map import StructuralMap

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    content: str
    source: str  # "grep", "semantic", "fulltext", "hybrid"
    file_path: str
    relevance: float  # 0.0 - 1.0
    line_number: int | None = None
    metadata: dict = field(default_factory=dict)


class HybridRetriever:
    """Retriever híbrido que combina múltiples estrategias de búsqueda.

    Flujo:
    1. Búsqueda exacta (grep) — funciones, imports, strings específicos
    2. Búsqueda híbrida pgvector (semantic + full-text con RRF) — lo mejor de ambos mundos
    3. Mapa estructural — visión global del proyecto
    4. Archivos específicos — lectura directa cuando se necesita contexto completo
    """

    def __init__(self, project_id: str, repo_path: str):
        self.project_id = project_id
        self.repo_path = repo_path
        self.grep = GrepSearch(repo_path)
        self.structure = StructuralMap(repo_path)
        self.file_tools = FileTools(repo_path)

    async def retrieve(
        self,
        query: str,
        *,
        n_results: int = 10,
        grep_weight: float = 1.0,
        semantic_weight: float = 0.6,
        fulltext_weight: float = 0.4,
    ) -> list[RetrievalResult]:
        """Ejecuta retrieval híbrido y retorna resultados fusionados y rankeados."""
        results: list[RetrievalResult] = []

        # 1. Extraer keywords para grep
        keywords = self._extract_keywords(query)

        # 2. Grep: búsqueda exacta (rápida, alta precisión)
        grep_results = self._grep_search(keywords, grep_weight)
        results.extend(grep_results)

        # 3. pgvector: búsqueda híbrida (semantic + full-text con RRF)
        pgvector_results = await self._pgvector_hybrid_search(
            query, n_results, semantic_weight, fulltext_weight,
        )
        results.extend(pgvector_results)

        # 4. Fusionar, deduplicar y rankear
        results = self._deduplicate(results)
        results.sort(key=lambda r: r.relevance, reverse=True)

        return results[:n_results]

    async def get_context(
        self,
        query: str,
        *,
        n_results: int = 10,
        include_structure: bool = True,
        max_chars: int = 8000,
    ) -> str:
        """Genera un string de contexto completo para inyectar en el prompt del agente."""
        results = await self.retrieve(query, n_results=n_results)

        parts = []
        total = 0

        # Sección 1: Resultados de búsqueda (grep + pgvector fusionados)
        if results:
            search_section = "## Código relevante encontrado\n\n"
            for r in results:
                source_tag = f"[{r.source}]"
                line_info = f":{r.line_number}" if r.line_number else ""
                block = f"### {r.file_path}{line_info} {source_tag}\n```\n{r.content}\n```\n\n"

                if total + len(block) > max_chars * 0.7:
                    break
                search_section += block
                total += len(block)

            parts.append(search_section)

        # Sección 2: Mapa estructural (visión global)
        if include_structure:
            remaining = max_chars - total
            if remaining > 500:
                structure_summary = self.structure.generate_summary(max_chars=min(remaining, 3000))
                structure_section = f"## Estructura del proyecto\n\n{structure_summary}\n"
                parts.append(structure_section)

        if not parts:
            return "No hay contexto disponible para este proyecto."

        return "\n".join(parts)

    def read_file(self, file_path: str, start_line: int = 0, end_line: int | None = None) -> str:
        return self.file_tools.read_file(file_path, start_line, end_line)

    def find_file(self, name_pattern: str) -> list[str]:
        return self.file_tools.find_file(name_pattern)

    def get_symbols(self, file_path: str) -> list[dict]:
        return self.file_tools.get_symbols(file_path)

    def get_dependencies(self, file_path: str) -> dict:
        return self.file_tools.get_dependencies(file_path)

    def search_code(self, pattern: str, file_glob: str | None = None) -> str:
        matches = self.grep.search(pattern, file_glob=file_glob, max_results=20)
        return self.grep.format_results(matches)

    def _extract_keywords(self, query: str) -> list[str]:
        """Extrae términos clave del query para búsqueda grep."""
        stopwords = {
            "el", "la", "los", "las", "un", "una", "de", "del", "en", "con", "para", "por",
            "the", "a", "an", "in", "on", "at", "to", "for", "of", "with", "and", "or",
            "is", "are", "was", "were", "be", "been", "has", "have", "had", "do", "does",
            "que", "como", "donde", "cuando", "this", "that", "these", "those",
            "code", "file", "function", "class", "method", "module", "implement",
            "crear", "modificar", "agregar", "buscar", "encontrar", "archivo", "función",
            "código", "proyecto", "cambiar", "necesito", "quiero",
        }

        code_terms = re.findall(r'[a-zA-Z_]\w*(?:\.\w+)*', query)
        code_terms = [t for t in code_terms if len(t) > 2 and t.lower() not in stopwords]

        quoted = re.findall(r'["\']([^"\']+)["\']', query)

        return list(dict.fromkeys(quoted + code_terms))

    def _grep_search(self, keywords: list[str], weight: float) -> list[RetrievalResult]:
        results = []
        seen_lines = set()

        for keyword in keywords[:5]:
            matches = self.grep.search(keyword, max_results=10, context_lines=3)
            for m in matches:
                key = (m.file_path, m.line_number)
                if key in seen_lines:
                    continue
                seen_lines.add(key)

                results.append(RetrievalResult(
                    content=m.context_block,
                    source="grep",
                    file_path=m.file_path,
                    relevance=weight,
                    line_number=m.line_number,
                    metadata={"keyword": keyword},
                ))

        return results

    async def _pgvector_hybrid_search(
        self, query: str, n_results: int, semantic_weight: float, fulltext_weight: float,
    ) -> list[RetrievalResult]:
        """Búsqueda híbrida via pgvector (semantic + full-text con RRF)."""
        results = []
        try:
            query_embedding = await get_query_embedding(query)
            hybrid_results = await pgvector_store.query_hybrid(
                project_id=self.project_id,
                query_embedding=query_embedding,
                query_text=query,
                n_results=n_results,
                semantic_weight=semantic_weight,
                fulltext_weight=fulltext_weight,
            )

            for r in hybrid_results:
                rrf_score = r.get("rrf_score", 0)
                # Normalizar RRF score a 0-1
                relevance = min(1.0, rrf_score * 60)

                results.append(RetrievalResult(
                    content=r["content"],
                    source="hybrid",
                    file_path=r["file_path"],
                    relevance=relevance,
                    metadata={
                        "language": r.get("language"),
                        "category": r.get("category"),
                        "symbols": r.get("symbols", []),
                    },
                ))
        except Exception as e:
            logger.warning("pgvector hybrid search failed: %s", e)

        return results

    def _deduplicate(self, results: list[RetrievalResult]) -> list[RetrievalResult]:
        """Deduplica resultados que apuntan al mismo archivo y rango de líneas."""
        seen = {}
        deduped = []

        for r in results:
            line_bucket = (r.line_number or 0) // 5
            key = (r.file_path, line_bucket)

            if key in seen:
                existing = seen[key]
                if r.relevance > existing.relevance:
                    deduped.remove(existing)
                    deduped.append(r)
                    seen[key] = r
                else:
                    existing.relevance = min(1.0, existing.relevance + 0.1)
            else:
                seen[key] = r
                deduped.append(r)

        return deduped
