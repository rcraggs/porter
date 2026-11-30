"""remove sample path unique constraint

Revision ID: f3a9c72e4b11
Revises: ce607539d29a
Create Date: 2026-11-30 14:41:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3a9c72e4b11"
down_revision: Union[str, Sequence[str], None] = "ce607539d29a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _path_is_unique(connection) -> bool:
    inspector = sa.inspect(connection)

    for constraint in inspector.get_unique_constraints("samples"):
        if constraint.get("column_names") == ["path"]:
            return True

    for index in inspector.get_indexes("samples"):
        if index.get("column_names") == ["path"] and index.get("unique"):
            return True

    return False


def _index_exists(connection, name: str) -> bool:
    inspector = sa.inspect(connection)
    return any(
        index.get("name") == name
        for index in inspector.get_indexes("samples")
    )


def upgrade() -> None:
    """Allow multiple Sample rows to reference one physical audio file.

    This upgrade is deliberately restart-safe because SQLite DDL is not
    transactional. A previous failed attempt may already have recreated the
    samples table and created ix_samples_path before Alembic recorded the
    revision.
    """

    connection = op.get_bind()

    if _path_is_unique(connection):
        with op.batch_alter_table(
            "samples",
            recreate="always",
            naming_convention=NAMING_CONVENTION,
        ) as batch_op:
            batch_op.drop_constraint(
                "uq_samples_path",
                type_="unique",
            )

    if not _index_exists(connection, "ix_samples_path"):
        op.create_index(
            "ix_samples_path",
            "samples",
            ["path"],
            unique=False,
        )


def downgrade() -> None:
    """Restore uniqueness of Sample.path if no shared references exist."""

    connection = op.get_bind()
    duplicate_path = connection.exec_driver_sql(
        """
        SELECT path
        FROM samples
        GROUP BY path
        HAVING COUNT(*) > 1
        LIMIT 1
        """
    ).scalar_one_or_none()

    if duplicate_path is not None:
        raise RuntimeError(
            "Cannot downgrade: multiple samples reference the same path"
        )

    if _index_exists(connection, "ix_samples_path"):
        op.drop_index("ix_samples_path", table_name="samples")

    if not _path_is_unique(connection):
        with op.batch_alter_table(
            "samples",
            recreate="always",
            naming_convention=NAMING_CONVENTION,
        ) as batch_op:
            batch_op.create_unique_constraint(
                "uq_samples_path",
                ["path"],
            )
