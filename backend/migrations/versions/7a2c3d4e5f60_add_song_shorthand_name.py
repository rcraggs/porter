"""Add shorthand names for songs.

Revision ID: 7a2c3d4e5f60
Revises: 0f4a1c8d7e25
"""

from alembic import op
import sqlalchemy as sa


revision = "7a2c3d4e5f60"
down_revision = "0f4a1c8d7e25"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "songs",
        sa.Column("shorthand_name", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("songs", "shorthand_name")
