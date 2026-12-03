"""Add persistent sample/song membership rejections.

Revision ID: f37db920c641
Revises: e91c44a7b2d1
"""
from alembic import op
import sqlalchemy as sa
revision = "f37db920c641"
down_revision = "e91c44a7b2d1"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "sample_song_match_rejections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sample_id", sa.Integer(), sa.ForeignKey("samples.id", ondelete="CASCADE"), nullable=False),
        sa.Column("song_id", sa.Integer(), sa.ForeignKey("songs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("sample_id", "song_id", name="uq_sample_song_match_rejection"),
    )
    op.create_index("ix_match_rejection_sample", "sample_song_match_rejections", ["sample_id"])
    op.create_index("ix_match_rejection_song", "sample_song_match_rejections", ["song_id"])

def downgrade():
    op.drop_table("sample_song_match_rejections")
