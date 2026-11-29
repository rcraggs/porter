"""add tag category applicability and split status

Revision ID: 01dc668f8d35
Revises: a1ab0cdf019f
Create Date: 2026-11-28 21:56:02.385555
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "01dc668f8d35"
down_revision: Union[str, Sequence[str], None] = "a1ab0cdf019f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add category applicability and split sample/song status."""

    # Add applicability flags.
    #
    # The server defaults are important because tag_categories
    # already contains rows. Existing categories initially apply
    # to both entity types, and are specialised below.
    op.add_column(
        "tag_categories",
        sa.Column(
            "applies_to_samples",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    op.add_column(
        "tag_categories",
        sa.Column(
            "applies_to_songs",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    connection = op.get_bind()

    # Purpose and Instrument apply only to samples.
    connection.execute(
        sa.text(
            """
            UPDATE tag_categories
            SET applies_to_samples = 1,
                applies_to_songs = 0
            WHERE name IN ('Purpose', 'Instrument')
            """
        )
    )

    # Quality and Mood explicitly apply to both.
    connection.execute(
        sa.text(
            """
            UPDATE tag_categories
            SET applies_to_samples = 1,
                applies_to_songs = 1
            WHERE name IN ('Quality', 'Mood')
            """
        )
    )

    # The existing Status category already contains the song
    # status values Current, Recorded, Abandoned and Finished.
    # Rename it and make it song-only.
    connection.execute(
        sa.text(
            """
            UPDATE tag_categories
            SET name = 'Song Status',
                applies_to_samples = 0,
                applies_to_songs = 1
            WHERE name = 'Status'
            """
        )
    )

    # Create a separate sample-only Status category.
    connection.execute(
        sa.text(
            """
            INSERT INTO tag_categories (
                name,
                selection_mode,
                sort_order,
                active,
                applies_to_samples,
                applies_to_songs
            )
            VALUES (
                'Sample Status',
                'single',
                60,
                1,
                1,
                0
            )
            """
        )
    )

    sample_status_id = connection.execute(
        sa.text(
            """
            SELECT id
            FROM tag_categories
            WHERE name = 'Sample Status'
            """
        )
    ).scalar_one()

    # Seed the allowed Sample Status values.
    connection.execute(
        sa.text(
            """
            INSERT INTO tags (
                category_id,
                name,
                sort_order,
                active
            )
            VALUES
                (:category_id, 'Hidden', 10, 1),
                (:category_id, 'Redundant', 20, 1),
                (:category_id, 'Pinned', 30, 1)
            """
        ),
        {
            "category_id": sample_status_id,
        },
    )


def downgrade() -> None:
    """Restore the previous shared Status structure."""

    connection = op.get_bind()

    sample_status_id = connection.execute(
        sa.text(
            """
            SELECT id
            FROM tag_categories
            WHERE name = 'Sample Status'
            """
        )
    ).scalar_one_or_none()

    if sample_status_id is not None:
        # Remove assignments first so the downgrade also works
        # when Sample Status has already been used.
        connection.execute(
            sa.text(
                """
                DELETE FROM sample_tags
                WHERE tag_id IN (
                    SELECT id
                    FROM tags
                    WHERE category_id = :category_id
                )
                """
            ),
            {
                "category_id": sample_status_id,
            },
        )

        connection.execute(
            sa.text(
                """
                DELETE FROM song_tags
                WHERE tag_id IN (
                    SELECT id
                    FROM tags
                    WHERE category_id = :category_id
                )
                """
            ),
            {
                "category_id": sample_status_id,
            },
        )

        connection.execute(
            sa.text(
                """
                DELETE FROM tags
                WHERE category_id = :category_id
                """
            ),
            {
                "category_id": sample_status_id,
            },
        )

        connection.execute(
            sa.text(
                """
                DELETE FROM tag_categories
                WHERE id = :category_id
                """
            ),
            {
                "category_id": sample_status_id,
            },
        )

    # Restore the previous Status category name.
    connection.execute(
        sa.text(
            """
            UPDATE tag_categories
            SET name = 'Status'
            WHERE name = 'Song Status'
            """
        )
    )

    op.drop_column(
        "tag_categories",
        "applies_to_songs",
    )

    op.drop_column(
        "tag_categories",
        "applies_to_samples",
    )