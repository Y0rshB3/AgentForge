"""Sistema de memoria persistente por agente.

Cada agente tiene su propia memoria aislada donde acumula:
- Decisiones técnicas tomadas (Decision Log)
- Patrones aprendidos del proyecto
- Errores previos y cómo se resolvieron
- Convenciones descubiertas

La memoria se almacena en PostgreSQL con pgvector para búsqueda semántica,
con colecciones lógicas separadas por agent_type + project_id.

Ámbitos (siguiendo el patrón de Claude Code):
- Project: memoria específica del proyecto (compartida entre ejecuciones)
- Agent: memoria específica del tipo de agente (backend, frontend, etc.)
"""

import json
import logging

from agentforge.rag.embeddings import get_document_embeddings, get_query_embedding
from agentforge.rag.pgvector_store import pgvector_store

logger = logging.getLogger(__name__)


class AgentMemory:
    """Memoria persistente para un agente específico en un proyecto."""

    def __init__(self, agent_type: str, project_id: str):
        self.agent_type = agent_type
        self.project_id = project_id

    async def store(self, entry_type: str, content: str, metadata: dict | None = None) -> str:
        """Almacena un recuerdo en la memoria del agente.

        Args:
            entry_type: Tipo de entrada (decision, pattern, error, convention)
            content: Contenido textual del recuerdo
            metadata: Metadata adicional (archivo, contexto, etc.)
        """
        import datetime

        meta = {
            "entry_type": entry_type,
            "agent_type": self.agent_type,
            "project_id": self.project_id,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            **(metadata or {}),
        }

        embeddings = await get_document_embeddings([content])

        entry_id = await pgvector_store.store_memory(
            agent_type=self.agent_type,
            project_id=self.project_id,
            entry_type=entry_type,
            content=content,
            embedding=embeddings[0],
            metadata=meta,
        )

        logger.info(
            "Stored memory [%s/%s]: %s (type=%s)",
            self.agent_type, self.project_id[:8], content[:80], entry_type,
        )
        return entry_id

    async def recall(self, query: str, n_results: int = 5, entry_type: str | None = None) -> list[dict]:
        """Recupera recuerdos relevantes para una consulta."""
        query_embedding = await get_query_embedding(query)

        memories = await pgvector_store.recall_memory(
            agent_type=self.agent_type,
            project_id=self.project_id,
            query_embedding=query_embedding,
            n_results=n_results,
            entry_type=entry_type,
        )

        return memories

    async def recall_as_context(self, query: str, n_results: int = 5) -> str:
        """Recupera recuerdos formateados como contexto inyectable en prompts."""
        memories = await self.recall(query, n_results)
        if not memories:
            return ""

        parts = ["--- Memoria del agente ---"]
        for m in memories:
            entry_type = m.get("entry_type", "unknown")
            timestamp = m.get("created_at", "")[:10]
            parts.append(f"[{entry_type}] ({timestamp}) {m['content']}")

        return "\n".join(parts)

    async def store_decision(self, decision: str, context: str, files: list[str] | None = None) -> str:
        """Atajo para almacenar una decisión técnica."""
        return await self.store(
            entry_type="decision",
            content=f"Decisión: {decision}\nContexto: {context}",
            metadata={"files": json.dumps(files or [])},
        )

    async def store_error(self, error: str, resolution: str, file_path: str | None = None) -> str:
        """Atajo para almacenar un error y su resolución."""
        return await self.store(
            entry_type="error",
            content=f"Error: {error}\nResolución: {resolution}",
            metadata={"file_path": file_path or ""},
        )

    async def store_pattern(self, pattern: str, example: str | None = None) -> str:
        """Atajo para almacenar un patrón descubierto en el proyecto."""
        content = f"Patrón: {pattern}"
        if example:
            content += f"\nEjemplo: {example}"
        return await self.store(entry_type="pattern", content=content)

    async def store_convention(self, convention: str, source: str | None = None) -> str:
        """Atajo para almacenar una convención del proyecto."""
        content = f"Convención: {convention}"
        if source:
            content += f"\nFuente: {source}"
        return await self.store(entry_type="convention", content=content)

    async def get_all_decisions(self) -> list[dict]:
        """Obtiene todas las decisiones almacenadas (para el Auditor)."""
        return await self.recall("decisiones técnicas del proyecto", n_results=20, entry_type="decision")
