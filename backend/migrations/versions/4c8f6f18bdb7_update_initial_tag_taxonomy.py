"""update initial tag taxonomy

Revision ID: 4c8f6f18bdb7
Revises: 8197a5801b1b
Create Date: 2026-12-01

"""

from alembic import op
import sqlalchemy as sa


revision = "4c8f6f18bdb7"
down_revision = "8197a5801b1b"
branch_labels = None
depends_on = None


DESIRED_TAGS = {
    "Purpose": [
        "Bridge",
        "Chorus",
        "Hook",
        "Intro",
        "Middle 8",
        "Outro",
        "Pre-Chorus",
        "Verse",
    ],
    "Quality": ["Bad", "Good", "Great", "OK"],
    "Instrument": ["Guitar", "Piano", "Vocals"],
    "Mood": ["Aggressive", "Anthemic", "Low", "Thoughtful", "Upbeat"],
    "Song Status": ["Abandoned", "Current", "Finished", "Recorded"],
    "Sample Status": ["Hidden", "Pinned", "Redundant"],
}


def _category_id(connection, name):
    return connection.execute(
        sa.text("SELECT id FROM tag_categories WHERE name = :name"),
        {"name": name},
    ).scalar_one_or_none()


def _tag_id(connection, category_id, name):
    return connection.execute(
        sa.text(
            "SELECT id FROM tags "
            "WHERE category_id = :category_id AND name = :name"
        ),
        {"category_id": category_id, "name": name},
    ).scalar_one_or_none()


def _ensure_tag(connection, category_id, name, sort_order):
    tag_id = _tag_id(connection, category_id, name)
    if tag_id is None:
        connection.execute(
            sa.text(
                "INSERT INTO tags (category_id, name, sort_order, active) "
                "VALUES (:category_id, :name, :sort_order, 1)"
            ),
            {
                "category_id": category_id,
                "name": name,
                "sort_order": sort_order,
            },
        )
    else:
        connection.execute(
            sa.text(
                "UPDATE tags SET sort_order = :sort_order "
                "WHERE id = :tag_id"
            ),
            {"sort_order": sort_order, "tag_id": tag_id},
        )


def upgrade():
    connection = op.get_bind()

    mood_id = _category_id(connection, "Mood")
    if mood_id is None:
        raise RuntimeError("Required tag category 'Mood' does not exist")

    sad_id = _tag_id(connection, mood_id, "Sad")
    low_id = _tag_id(connection, mood_id, "Low")
    if sad_id is not None and low_id is None:
        connection.execute(
            sa.text("UPDATE tags SET name = 'Low' WHERE id = :tag_id"),
            {"tag_id": sad_id},
        )
    elif sad_id is not None and low_id is not None:
        # A pre-existing Low means a rename would violate the category/name
        # uniqueness constraint. Stop rather than silently losing assignments.
        raise RuntimeError("Mood contains both 'Sad' and 'Low'; cannot safely rename")

    for category_name, tag_names in DESIRED_TAGS.items():
        category_id = _category_id(connection, category_name)
        if category_id is None:
            raise RuntimeError(
                f"Required tag category {category_name!r} does not exist"
            )
        for sort_order, tag_name in enumerate(tag_names):
            _ensure_tag(connection, category_id, tag_name, sort_order)

    purpose_id = _category_id(connection, "Purpose")
    hook_id = _tag_id(connection, purpose_id, "Hook")
    if hook_id is not None:
        connection.execute(
            sa.text("UPDATE tags SET active = 0 WHERE id = :tag_id"),
            {"tag_id": hook_id},
        )


def downgrade():
    connection = op.get_bind()

    purpose_id = _category_id(connection, "Purpose")
    if purpose_id is not None:
        hook_id = _tag_id(connection, purpose_id, "Hook")
        if hook_id is not None:
            connection.execute(
                sa.text("UPDATE tags SET active = 1 WHERE id = :tag_id"),
                {"tag_id": hook_id},
            )

    mood_id = _category_id(connection, "Mood")
    if mood_id is not None:
        low_id = _tag_id(connection, mood_id, "Low")
        sad_id = _tag_id(connection, mood_id, "Sad")
        if low_id is not None and sad_id is None:
            connection.execute(
                sa.text("UPDATE tags SET name = 'Sad' WHERE id = :tag_id"),
                {"tag_id": low_id},
            )

    added_tags = {
        "Purpose": ["Middle 8"],
        "Quality": ["Bad"],
        "Mood": ["Aggressive", "Anthemic", "Thoughtful", "Upbeat"],
    }
    for category_name, tag_names in added_tags.items():
        category_id = _category_id(connection, category_name)
        if category_id is None:
            continue
        for tag_name in tag_names:
            tag_id = _tag_id(connection, category_id, tag_name)
            if tag_id is None:
                continue
            # Only remove tags introduced by this migration if they have no
            # assignments. This makes downgrade safe for databases that have
            # subsequently used them.
            sample_count = connection.execute(
                sa.text("SELECT COUNT(*) FROM sample_tags WHERE tag_id = :tag_id"),
                {"tag_id": tag_id},
            ).scalar_one()
            song_count = connection.execute(
                sa.text("SELECT COUNT(*) FROM song_tags WHERE tag_id = :tag_id"),
                {"tag_id": tag_id},
            ).scalar_one()
            if sample_count == 0 and song_count == 0:
                connection.execute(
                    sa.text("DELETE FROM tags WHERE id = :tag_id"),
                    {"tag_id": tag_id},
                )
