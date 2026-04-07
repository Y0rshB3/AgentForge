"""Add agent_definitions table

Revision ID: 008
Revises: 007
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_definitions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), server_default=""),
        sa.Column(
            "category",
            sa.Enum(
                "code", "research", "testing", "review", "devops",
                "security", "documentation", "custom",
                name="agentcategory",
            ),
            nullable=False,
            server_default="custom",
        ),
        sa.Column("system_prompt", sa.Text(), server_default=""),
        sa.Column("skills", JSONB, nullable=True),
        sa.Column("model_id", sa.String(255), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("max_tokens", sa.Integer(), nullable=True),
        sa.Column("is_global", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("is_optional", sa.Boolean(), server_default=sa.text("true")),
        sa.Column(
            "source",
            sa.Enum("form", "yaml", name="definitionsource"),
            nullable=False,
            server_default="form",
        ),
        sa.Column("yaml_content", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    # Add skills column to project_agents too
    op.add_column("project_agents", sa.Column("skills_override", JSONB, nullable=True))
    op.add_column("project_agents", sa.Column("is_global", sa.Boolean(), server_default=sa.text("false")))
    op.add_column("project_agents", sa.Column("agent_definition_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("project_agents", "agent_definition_id")
    op.drop_column("project_agents", "is_global")
    op.drop_column("project_agents", "skills_override")
    op.drop_table("agent_definitions")
    op.execute("DROP TYPE IF EXISTS agentcategory")
    op.execute("DROP TYPE IF EXISTS definitionsource")
