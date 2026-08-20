"""Add pgvector extension and code_embeddings + agent_memories tables

Revision ID: 011
Revises: 010
Create Date: 2026-04-13

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # --- code_embeddings ---
    op.execute("""
        CREATE TABLE code_embeddings (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            file_path VARCHAR(500) NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            language VARCHAR(20),
            category VARCHAR(50),
            symbols TEXT[],
            embedding vector(768) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("CREATE INDEX ix_code_embeddings_project_id ON code_embeddings (project_id)")
    op.execute("CREATE INDEX ix_code_embeddings_file_path ON code_embeddings (project_id, file_path)")
    op.execute("CREATE INDEX ix_code_embeddings_language ON code_embeddings (project_id, language)")
    op.execute("CREATE INDEX ix_code_embeddings_category ON code_embeddings (project_id, category)")
    op.execute(
        "CREATE INDEX ix_code_embeddings_content_fts ON code_embeddings "
        "USING gin(to_tsvector('english', content))"
    )
    op.execute(
        "CREATE INDEX ix_code_embeddings_embedding ON code_embeddings "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )

    # Unique constraint para upsert por proyecto + archivo + chunk
    op.execute(
        "CREATE UNIQUE INDEX uq_code_embeddings_chunk "
        "ON code_embeddings (project_id, file_path, chunk_index)"
    )

    # --- agent_memories ---
    op.execute("""
        CREATE TABLE agent_memories (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            agent_type VARCHAR(50) NOT NULL,
            project_id VARCHAR(50) NOT NULL,
            entry_type VARCHAR(30) NOT NULL,
            content TEXT NOT NULL,
            metadata JSONB,
            embedding vector(768) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)

    op.execute("CREATE INDEX ix_agent_memories_agent_project ON agent_memories (agent_type, project_id)")
    op.execute(
        "CREATE INDEX ix_agent_memories_entry_type ON agent_memories (agent_type, project_id, entry_type)"
    )
    op.execute(
        "CREATE INDEX ix_agent_memories_embedding ON agent_memories "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS agent_memories")
    op.execute("DROP TABLE IF EXISTS code_embeddings")
    op.execute("DROP EXTENSION IF EXISTS vector")
