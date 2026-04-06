"""Sistema de memoria persistente por agente.

Cada agente tiene su propia memoria aislada donde acumula:
- Decisiones técnicas tomadas (Decision Log)
- Patrones aprendidos del proyecto
- Errores previos y cómo se resolvieron
- Convenciones descubiertas

La memoria se almacena en ChromaDB con colecciones separadas por agente+proyecto,
y en la base de datos como registros estructurados para consulta rápida.

Ámbitos (siguiendo el patrón de Claude Code):
- Project: memoria específica del proyecto (compartida entre ejecuciones)
- Agent: memoria específica del tipo de agente (backend, frontend, etc.)
"""

import datetime
import json
import logging
import uuid

from agentforge.rag.client import chroma_manager
from agentforge.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)


class AgentMemory:
    """Memoria persistente para un agente específico en un proyecto."""

    def __init__(self, agent_type: str, project_id: str):
        self.agent_type = agent_type
        self.project_id = project_id
        self._collection_name = f"memory_{agent_type}_{project_id.replace('-', '_')}"

    def _get_collection(self):
        return chroma_manager.client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    async def store(self, entry_type: str, content: str, metadata: dict | None = None) -> str:
        """Almacena un recuerdo en la memoria del agente.

        Args:
            entry_type: Tipo de entrada (decision, pattern, error, convention)
            content: Contenido textual del recuerdo
            metadata: Metadata adicional (archivo, contexto, etc.)
        """
        entry_id = str(uuid.uuid4())
        meta = {
            "entry_type": entry_type,
            "agent_type": self.agent_type,
            "project_id": self.project_id,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            **(metadata or {}),
        }

        embeddings = await get_embeddings([content])

        collection = self._get_collection()
        collection.upsert(
            ids=[entry_id],
            documents=[content],
            embeddings=embeddings,
            metadatas=[meta],
        )

        logger.info("Stored memory [%s/%s]: %s (type=%s)",
                     self.agent_type, self.project_id[:8], content[:80], entry_type)
        return entry_id

    async def recall(self, query: str, n_results: int = 5, entry_type: str | None = None) -> list[dict]:
        """Recupera recuerdos relevantes para una consulta.

        Args:
            query: Texto de búsqueda
            n_results: Número máximo de resultados
            entry_type: Filtrar por tipo (decision, pattern, error, convention)
        """
        embeddings = await get_embeddings([query])

        where_filter = None
        if entry_type:
            where_filter = {"entry_type": entry_type}

        collection = self._get_collection()
        results = collection.query(
            query_embeddings=embeddings,
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        memories = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                memories.append({
                    "content": doc,
                    "metadata": results["metadatas"][0][i],
                    "relevance": 1 - results["distances"][0][i],  # cosine similarity
                })

        return memories

    async def recall_as_context(self, query: str, n_results: int = 5) -> str:
        """Recupera recuerdos formateados como contexto inyectable en prompts."""
        memories = await self.recall(query, n_results)
        if not memories:
            return ""

        parts = ["--- Memoria del agente ---"]
        for m in memories:
            entry_type = m["metadata"].get("entry_type", "unknown")
            timestamp = m["metadata"].get("timestamp", "")[:10]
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
