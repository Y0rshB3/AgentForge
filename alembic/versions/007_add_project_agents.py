"""Add project_agents table

Revision ID: 007
Revises: 006
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_agents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_type", sa.String(100), nullable=False),
        sa.Column(
            "role",
            sa.Enum("leader", "sub_agent", name="agentrole"),
            nullable=False,
            server_default="sub_agent",
        ),
        sa.Column("model_id", sa.String(255), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("max_tokens", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true")),
        sa.Column("custom_prompt", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_project_agents_project_id", "project_agents", ["project_id"])
    op.create_index(
        "ix_project_agents_unique",
        "project_agents",
        ["project_id", "agent_type"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_project_agents_unique")
    op.drop_index("ix_project_agents_project_id")
    op.drop_table("project_agents")
    op.execute("DROP TYPE IF EXISTS agentrole")
