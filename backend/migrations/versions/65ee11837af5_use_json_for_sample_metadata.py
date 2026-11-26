"""use json for sample metadata

Revision ID: 65ee11837af5
Revises: 1e7b8370cfc5
Create Date: 2026-11-26 22:56:42.611389

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '65ee11837af5'
down_revision: Union[str, Sequence[str], None] = '1e7b8370cfc5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    with op.batch_alter_table("samples") as batch_op:
        batch_op.alter_column(
            "purpose",
            existing_type=sa.TEXT(),
            type_=sa.JSON(),
            existing_nullable=True,
        )
        batch_op.alter_column(
            "content",
            existing_type=sa.TEXT(),
            type_=sa.JSON(),
            existing_nullable=True,
        )
        batch_op.alter_column(
            "variant",
            existing_type=sa.TEXT(),
            type_=sa.JSON(),
            existing_nullable=True,
        )


def downgrade() -> None:
    """Downgrade schema."""

    with op.batch_alter_table("samples") as batch_op:
        batch_op.alter_column(
            "variant",
            existing_type=sa.JSON(),
            type_=sa.TEXT(),
            existing_nullable=True,
        )
        batch_op.alter_column(
            "content",
            existing_type=sa.JSON(),
            type_=sa.TEXT(),
            existing_nullable=True,
        )
        batch_op.alter_column(
            "purpose",
            existing_type=sa.JSON(),
            type_=sa.TEXT(),
            existing_nullable=True,
        )