"""add sample notes

Revision ID: a91c4d72e6f3
Revises: f3a9c72e4b11
"""
from alembic import op
import sqlalchemy as sa

revision = "a91c4d72e6f3"
down_revision = "f3a9c72e4b11"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("samples", sa.Column("notes", sa.Text(), nullable=True))

def downgrade():
    op.drop_column("samples", "notes")
