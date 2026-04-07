"""Add claude_session_id to tasks

Revision ID: 009
Revises: 008
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("session_id", sa.String(255), nullable=True))
    op.add_column("tasks", sa.Column("session_status", sa.String(50), nullable=True, server_default="none"))


def downgrade() -> None:
    op.drop_column("tasks", "session_status")
    op.drop_column("tasks", "session_id")
