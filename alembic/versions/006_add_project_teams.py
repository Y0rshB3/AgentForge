"""Add project_teams table

Revision ID: 006
Revises: 005
Create Date: 2026-04-06

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_teams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("team_id", sa.Uuid(), sa.ForeignKey("teams.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("project_id", "team_id", name="uq_project_team"),
    )
    op.create_index("ix_project_teams_project_id", "project_teams", ["project_id"])
    op.create_index("ix_project_teams_team_id", "project_teams", ["team_id"])


def downgrade() -> None:
    op.drop_index("ix_project_teams_team_id")
    op.drop_index("ix_project_teams_project_id")
    op.drop_table("project_teams")
