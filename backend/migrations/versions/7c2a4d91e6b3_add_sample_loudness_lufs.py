"""Add current-range sample loudness.

Revision ID: 7c2a4d91e6b3
Revises: cc3f1a2b4d5e
"""

from alembic import op
import sqlalchemy as sa


revision = "7c2a4d91e6b3"
down_revision = "cc3f1a2b4d5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "samples",
        sa.Column("loudness_lufs", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("samples", "loudness_lufs")
