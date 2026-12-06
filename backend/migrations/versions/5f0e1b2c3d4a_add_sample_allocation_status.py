"""Separate unallocated state from reviewed state.

Revision ID: 5f0e1b2c3d4a
Revises: 7c2a4d91e6b3
"""

from alembic import op
import sqlalchemy as sa


revision = "5f0e1b2c3d4a"
down_revision = "7c2a4d91e6b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "samples",
        sa.Column("allocation_status", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("samples", "allocation_status")
