"""update status tags for songs

Revision ID: a1ab0cdf019f
Revises: 9f8dbbcc7cbb
Create Date: 2026-11-28 20:50:44.988493

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1ab0cdf019f'
down_revision: Union[str, Sequence[str], None] = '9f8dbbcc7cbb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()

    status_id = connection.execute(
        sa.text(
            """
            SELECT id
            FROM tag_categories
            WHERE name = 'Status'
            """
        )
    ).scalar_one()

    connection.execute(
        sa.text(
            """
            DELETE FROM tags
            WHERE category_id = :category_id
            """
        ),
        {"category_id": status_id},
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO tags
                (category_id, name, sort_order, active)
            VALUES
                (:category_id, 'Current', 10, 1),
                (:category_id, 'Recorded', 20, 1),
                (:category_id, 'Abandoned', 30, 1),
                (:category_id, 'Finished', 40, 1)
            """
        ),
        {"category_id": status_id},
    )

def downgrade() -> None:
    connection = op.get_bind()

    status_id = connection.execute(
        sa.text(
            """
            SELECT id
            FROM tag_categories
            WHERE name = 'Status'
            """
        )
    ).scalar_one()

    connection.execute(
        sa.text(
            """
            DELETE FROM tags
            WHERE category_id = :category_id
            """
        ),
        {"category_id": status_id},
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO tags
                (category_id, name, sort_order, active)
            VALUES
                (:category_id, 'Redundant', 10, 1),
                (:category_id, 'Hidden', 20, 1),
                (:category_id, 'Highlight', 30, 1)
            """
        ),
        {"category_id": status_id},
    )
