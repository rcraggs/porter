"""Add persistent ordering for active samples within songs.

Revision ID: 0f4a1c8d7e25
Revises: 5f0e1b2c3d4a
"""

from alembic import op
import sqlalchemy as sa


revision = "0f4a1c8d7e25"
down_revision = "5f0e1b2c3d4a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "samples",
        sa.Column("song_order", sa.Integer(), nullable=True),
    )

    bind = op.get_bind()
    songs = bind.execute(sa.text("SELECT id FROM songs ORDER BY id")).fetchall()
    for (song_id,) in songs:
        samples = bind.execute(
            sa.text(
                """
                SELECT id, created_at
                FROM samples
                WHERE song_id = :song_id
                ORDER BY created_at ASC, id ASC
                """
            ),
            {"song_id": song_id},
        ).fetchall()

        position = 1
        for sample_id, _created_at in samples:
            hidden = bind.execute(
                sa.text(
                    """
                    SELECT COUNT(*)
                    FROM sample_tags
                    JOIN tags ON tags.id = sample_tags.tag_id
                    JOIN tag_categories ON tag_categories.id = tags.category_id
                    WHERE sample_tags.sample_id = :sample_id
                      AND tag_categories.name = 'Sample Status'
                      AND tags.name IN ('Hidden', 'Redundant')
                    """
                ),
                {"sample_id": sample_id},
            ).scalar()
            if hidden:
                bind.execute(
                    sa.text(
                        "UPDATE samples SET song_order = NULL WHERE id = :sample_id"
                    ),
                    {"sample_id": sample_id},
                )
            else:
                bind.execute(
                    sa.text(
                        "UPDATE samples SET song_order = :position WHERE id = :sample_id"
                    ),
                    {"position": position, "sample_id": sample_id},
                )
                position += 1


def downgrade() -> None:
    op.drop_column("samples", "song_order")
