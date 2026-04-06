"""Add notes, todos, teams, global_models, user_api_keys, support_tickets

Revision ID: 004
Revises: 003
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "todos",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("priority", sa.Enum("low", "medium", "high", name="todopriority"), server_default="medium"),
        sa.Column("due_date", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "team_members",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("team_id", sa.Uuid(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.Enum("owner", "member", "viewer", name="teamrole"), server_default="member"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "global_models",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("max_context", sa.Integer(), nullable=False, server_default=sa.text("200000")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("cost_per_1m_tokens", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "user_api_keys",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("encrypted_key", sa.LargeBinary(), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.Enum("open", "in_progress", "resolved", name="ticketstatus"), server_default="open"),
        sa.Column("admin_response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # Indices
    op.create_index("ix_notes_user_id", "notes", ["user_id"])
    op.create_index("ix_notes_project_id", "notes", ["project_id"])
    op.create_index("ix_todos_user_id", "todos", ["user_id"])
    op.create_index("ix_team_members_team_id", "team_members", ["team_id"])
    op.create_index("ix_user_api_keys_user_id", "user_api_keys", ["user_id"])
    op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"])

    # Seed default global models
    op.execute("""
        INSERT INTO global_models (id, provider, model_id, display_name, max_context, is_active, cost_per_1m_tokens, created_at, updated_at)
        VALUES
        (gen_random_uuid(), 'anthropic', 'anthropic/claude-sonnet-4-20250514', 'Claude Sonnet 4', 200000, true, 9.0, now(), now()),
        (gen_random_uuid(), 'anthropic', 'anthropic/claude-3-5-haiku-20241022', 'Claude 3.5 Haiku', 200000, true, 1.0, now(), now()),
        (gen_random_uuid(), 'openai', 'openai/gpt-4o', 'GPT-4o', 128000, true, 7.5, now(), now()),
        (gen_random_uuid(), 'openai', 'openai/gpt-4o-mini', 'GPT-4o Mini', 128000, true, 0.3, now(), now()),
        (gen_random_uuid(), 'google', 'google/gemini-2.5-pro', 'Gemini 2.5 Pro', 1000000, true, 3.5, now(), now()),
        (gen_random_uuid(), 'google', 'google/gemini-2.5-flash', 'Gemini 2.5 Flash', 1000000, true, 0.3, now(), now())
    """)


def downgrade() -> None:
    op.drop_index("ix_support_tickets_user_id")
    op.drop_index("ix_user_api_keys_user_id")
    op.drop_index("ix_team_members_team_id")
    op.drop_index("ix_todos_user_id")
    op.drop_index("ix_notes_project_id")
    op.drop_index("ix_notes_user_id")
    op.drop_table("support_tickets")
    op.drop_table("user_api_keys")
    op.drop_table("global_models")
    op.drop_table("team_members")
    op.drop_table("teams")
    op.drop_table("todos")
    op.drop_table("notes")
    op.execute("DROP TYPE IF EXISTS todopriority")
    op.execute("DROP TYPE IF EXISTS teamrole")
    op.execute("DROP TYPE IF EXISTS ticketstatus")
