"""Drop obsolete sample time-signature confidence.

Revision ID: a8c6e4b19d72
Revises: f37db920c641
"""

from alembic import op
import sqlalchemy as sa

revision = "a8c6e4b19d72"
down_revision = "f37db920c641"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Native DROP COLUMN avoids rebuilding samples and affecting referenced rows.
    # SQLite requires version 3.35 or later for this operation.
    op.drop_column("samples", "time_signature_confidence")


def downgrade() -> None:
    # Restore the schema, not the deleted confidence values.
    op.add_column("samples", sa.Column("time_signature_confidence", sa.Float(), nullable=True))
