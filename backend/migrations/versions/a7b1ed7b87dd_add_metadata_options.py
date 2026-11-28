from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = 'a7b1ed7b87dd'
down_revision: Union[str, Sequence[str], None] = 'b2fe61ee2598'
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    metadata_options = op.create_table(
        "metadata_options",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "category",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "value",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.UniqueConstraint(
            "category",
            "value",
            name="uq_metadata_option_category_value",
        ),
    )

    op.create_index(
        "ix_metadata_options_category",
        "metadata_options",
        ["category"],
        unique=False,
    )

    op.bulk_insert(
        metadata_options,
        [
            {
                "category": "purpose",
                "value": "Verse",
                "sort_order": 10,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Chorus",
                "sort_order": 20,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Pre-Chorus",
                "sort_order": 30,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Bridge",
                "sort_order": 40,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Intro",
                "sort_order": 50,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Outro",
                "sort_order": 60,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Instrumental",
                "sort_order": 80,
                "active": True,
            },
            {
                "category": "purpose",
                "value": "Other",
                "sort_order": 90,
                "active": True,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_metadata_options_category",
        table_name="metadata_options",
    )

    op.drop_table("metadata_options")