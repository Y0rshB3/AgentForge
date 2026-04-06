"""Add repositories table, project now has N repos

Revision ID: 003
Revises: 002
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "repositories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("repo_url", sa.String(512), nullable=False),
        sa.Column("default_branch", sa.String(100), nullable=False, server_default="main"),
        sa.Column(
            "git_platform",
            sa.Enum("github", "gitlab", "bitbucket", name="repo_gitplatform", create_type=False),
            nullable=False, server_default="github",
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "connection_type",
            sa.Enum("https", "ssh", "local", name="connectiontype"),
            nullable=False, server_default="https",
        ),
        sa.Column("local_path", sa.String(512), nullable=True),
        sa.Column("rag_indexed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("rag_collection_name", sa.String(255), nullable=True),
        sa.Column("last_scan_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_repositories_project_id", "repositories", ["project_id"])

    # Migrar datos: mover repo_url de projects a repositories
    op.execute("""
        INSERT INTO repositories (id, project_id, name, repo_url, default_branch, git_platform, rag_indexed, rag_collection_name, last_scan_at, created_at, updated_at)
        SELECT gen_random_uuid(), id, name, repo_url, default_branch, git_platform::text::repo_gitplatform, rag_indexed, rag_collection_name, last_scan_at, created_at, updated_at
        FROM projects
        WHERE repo_url IS NOT NULL AND repo_url != ''
    """)

    # Quitar columnas migradas de projects
    op.drop_column("projects", "repo_url")
    op.drop_column("projects", "default_branch")
    op.drop_column("projects", "git_platform")
    op.drop_column("projects", "rag_indexed")
    op.drop_column("projects", "rag_collection_name")
    op.drop_column("projects", "last_scan_at")


def downgrade() -> None:
    op.add_column("projects", sa.Column("repo_url", sa.String(512), nullable=True))
    op.add_column("projects", sa.Column("default_branch", sa.String(100), server_default="main"))
    op.add_column("projects", sa.Column("git_platform", sa.Enum("github", "gitlab", "bitbucket", name="gitplatform"), server_default="github"))
    op.add_column("projects", sa.Column("rag_indexed", sa.Boolean(), server_default=sa.text("false")))
    op.add_column("projects", sa.Column("rag_collection_name", sa.String(255), nullable=True))
    op.add_column("projects", sa.Column("last_scan_at", sa.DateTime(), nullable=True))

    op.drop_index("ix_repositories_project_id")
    op.drop_table("repositories")
    op.execute("DROP TYPE IF EXISTS connectiontype")
