"""Remove reconciliation and use songs.status for lifecycle status.

Revision ID: e91c44a7b2d1
Revises: d6b2a1c9e4f7
"""
from alembic import op
import sqlalchemy as sa

revision = "e91c44a7b2d1"
down_revision = "d6b2a1c9e4f7"
branch_labels = None
depends_on = None

ALLOWED_STATUSES = {"Current", "Finished", "Recorded", "Abandoned"}

def upgrade() -> None:
    bind = op.get_bind()
    category = bind.execute(sa.text(
        "SELECT id FROM tag_categories WHERE name = 'Song Status'"
    )).fetchone()
    assignments = []
    if category is not None:
        assignments = bind.execute(sa.text(
            "SELECT st.song_id, t.name "
            "FROM song_tags st JOIN tags t ON t.id = st.tag_id "
            "WHERE t.category_id = :category_id ORDER BY st.song_id"
        ), {"category_id": category.id}).fetchall()
        grouped = {}
        for song_id, name in assignments:
            grouped.setdefault(song_id, []).append(name)
        invalid = {
            song_id: names for song_id, names in grouped.items()
            if len(names) != 1 or names[0] not in ALLOWED_STATUSES
        }
        if invalid:
            raise RuntimeError(f"Invalid Song Status assignments: {invalid}")

    with op.batch_alter_table("songs") as batch_op:
        batch_op.alter_column(
            "status", existing_type=sa.String(), nullable=True, server_default=None
        )
    bind.execute(sa.text("UPDATE songs SET status = NULL"))
    for song_id, status in assignments:
        bind.execute(
            sa.text("UPDATE songs SET status = :status WHERE id = :song_id"),
            {"status": status, "song_id": song_id},
        )

    if category is not None:
        params = {"category_id": category.id}
        bind.execute(sa.text(
            "DELETE FROM song_tags WHERE tag_id IN "
            "(SELECT id FROM tags WHERE category_id = :category_id)"
        ), params)
        bind.execute(sa.text(
            "DELETE FROM sample_tags WHERE tag_id IN "
            "(SELECT id FROM tags WHERE category_id = :category_id)"
        ), params)
        bind.execute(sa.text(
            "DELETE FROM tags WHERE category_id = :category_id"
        ), params)
        bind.execute(sa.text(
            "DELETE FROM tag_categories WHERE id = :category_id"
        ), params)

    op.drop_table("reconciliation_proposals")
    op.drop_table("reconciliation_jobs")
    with op.batch_alter_table("samples") as batch_op:
        batch_op.drop_column("reconciliation_confidence")

def downgrade() -> None:
    raise RuntimeError(
        "This migration cannot be downgraded because reconciliation data was discarded."
    )
