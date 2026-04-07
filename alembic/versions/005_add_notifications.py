"""Add notifications table

Revision ID: 005
Revises: 004
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "task_completed", "task_failed", "pr_created",
                "audit_blocked", "scan_completed", "team_invite", "system",
                name="notificationtype",
            ),
            nullable=False,
            server_default="system",
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("message", sa.Text(), server_default=""),
        sa.Column("read", sa.Boolean(), server_default=sa.text("false")),
        sa.Column("link", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_read", "notifications", ["user_id", "read"])


def downgrade() -> None:
    op.drop_index("ix_notifications_read")
    op.drop_index("ix_notifications_user_id")
    op.drop_table("notifications")
    op.execute("DROP TYPE IF EXISTS notificationtype")
