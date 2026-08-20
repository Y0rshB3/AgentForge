"""Legacy ChromaDB client — DEPRECATED.

ChromaDB ha sido reemplazado por pgvector (PostgreSQL).
Este módulo se mantiene temporalmente para compatibilidad.
Usar agentforge.rag.pgvector_store en su lugar.
"""

import logging

logger = logging.getLogger(__name__)

logger.warning(
    "agentforge.rag.client (ChromaDB) is deprecated. Use agentforge.rag.pgvector_store instead."
)
