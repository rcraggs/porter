"""Add sample BPM provenance.

Revision ID: cc3f1a2b4d5e
Revises: a8c6e4b19d72
"""

from alembic import op
import sqlalchemy as sa

revision = "cc3f1a2b4d5e"
down_revision = "a8c6e4b19d72"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("samples", sa.Column("bpm_source", sa.String(), nullable=True))
    op.execute(
        """
        UPDATE samples
        SET bpm_source = CASE
            WHEN bpm IS NULL THEN NULL
            WHEN beat_confidence IS NOT NULL THEN 'analysis'
            ELSE 'manual'
        END
        """
    )


def downgrade() -> None:
    op.drop_column("samples", "bpm_source")
