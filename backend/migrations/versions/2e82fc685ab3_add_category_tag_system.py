"""add category tag system

Revision ID: 2e82fc685ab3
Revises: a7b1ed7b87dd
Create Date: 2026-11-28 15:20:32.045752
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "2e82fc685ab3"
down_revision: Union[str, Sequence[str], None] = "a7b1ed7b87dd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table(
        "tag_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("selection_mode", sa.String(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["tag_categories.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "category_id",
            "name",
            name="uq_tag_category_name",
        ),
    )

    op.create_index(
        op.f("ix_tags_category_id"),
        "tags",
        ["category_id"],
        unique=False,
    )

    op.create_table(
        "sample_tags",
        sa.Column("sample_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["sample_id"],
            ["samples.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["tags.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "sample_id",
            "tag_id",
        ),
    )

    op.create_index(
        op.f("ix_sample_tags_tag_id"),
        "sample_tags",
        ["tag_id"],
        unique=False,
    )

    tag_categories = sa.table(
        "tag_categories",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("selection_mode", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("active", sa.Boolean),
    )

    op.bulk_insert(
        tag_categories,
        [
            {
                "id": 1,
                "name": "Purpose",
                "selection_mode": "multiple",
                "sort_order": 10,
                "active": True,
            },
            {
                "id": 2,
                "name": "Quality",
                "selection_mode": "single",
                "sort_order": 20,
                "active": True,
            },
            {
                "id": 3,
                "name": "Instrument",
                "selection_mode": "multiple",
                "sort_order": 30,
                "active": True,
            },
            {
                "id": 4,
                "name": "Mood",
                "selection_mode": "multiple",
                "sort_order": 40,
                "active": True,
            },
            {
                "id": 5,
                "name": "Status",
                "selection_mode": "single",
                "sort_order": 50,
                "active": True,
            },
        ],
    )

    tags = sa.table(
        "tags",
        sa.column("category_id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("active", sa.Boolean),
    )

    op.bulk_insert(
        tags,
        [
            # Purpose
            {
                "category_id": 1,
                "name": "Verse",
                "sort_order": 10,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Chorus",
                "sort_order": 20,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Pre-Chorus",
                "sort_order": 30,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Bridge",
                "sort_order": 40,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Intro",
                "sort_order": 50,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Outro",
                "sort_order": 60,
                "active": True,
            },
            {
                "category_id": 1,
                "name": "Hook",
                "sort_order": 70,
                "active": True,
            },

            # Quality
            {
                "category_id": 2,
                "name": "Great",
                "sort_order": 10,
                "active": True,
            },
            {
                "category_id": 2,
                "name": "Good",
                "sort_order": 20,
                "active": True,
            },
            {
                "category_id": 2,
                "name": "OK",
                "sort_order": 30,
                "active": True,
            },

            # Instrument
            {
                "category_id": 3,
                "name": "Guitar",
                "sort_order": 10,
                "active": True,
            },
            {
                "category_id": 3,
                "name": "Vocals",
                "sort_order": 20,
                "active": True,
            },
            {
                "category_id": 3,
                "name": "Piano",
                "sort_order": 30,
                "active": True,
            },

            # Mood
            {
                "category_id": 4,
                "name": "Sad",
                "sort_order": 10,
                "active": True,
            },

            # Status
            {
                "category_id": 5,
                "name": "Redundant",
                "sort_order": 10,
                "active": True,
            },
            {
                "category_id": 5,
                "name": "Hidden",
                "sort_order": 20,
                "active": True,
            },
            {
                "category_id": 5,
                "name": "Highlight",
                "sort_order": 30,
                "active": True,
            },
        ],
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index(
        op.f("ix_sample_tags_tag_id"),
        table_name="sample_tags",
    )

    op.drop_table("sample_tags")

    op.drop_index(
        op.f("ix_tags_category_id"),
        table_name="tags",
    )

    op.drop_table("tags")
    op.drop_table("tag_categories")