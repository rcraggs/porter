"""Store audio paths relative to the configured library root.

Revision ID: d6b2a1c9e4f7
Revises: 85b7853fe219
Create Date: 2026-12-03
"""
from pathlib import Path

from alembic import op
from sqlalchemy import MetaData, Table, select, update

from app.config import load_config

revision = "d6b2a1c9e4f7"
down_revision = "85b7853fe219"
branch_labels = None
depends_on = None


def _library_root() -> Path:
    return Path(load_config()["storage"]["library"]).expanduser().resolve()


def _absolute_to_relative(value: str, root: Path) -> str:
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise RuntimeError(f"Expected an absolute stored audio path: {value}")
    absolute = path.resolve()
    try:
        relative = absolute.relative_to(root)
    except ValueError as exc:
        raise RuntimeError(
            f"Stored audio path is outside the configured library: {value}"
        ) from exc
    if not relative.parts:
        raise RuntimeError(f"Stored audio path identifies the library root: {value}")
    return relative.as_posix()


def _relative_to_absolute(value: str, root: Path) -> str:
    path = Path(value)
    if path.is_absolute():
        raise RuntimeError(f"Expected a relative stored audio path: {value}")
    absolute = (root / path).resolve()
    try:
        absolute.relative_to(root)
    except ValueError as exc:
        raise RuntimeError(f"Stored audio path escapes the library: {value}") from exc
    return str(absolute)


def _tables(connection):
    metadata = MetaData()
    samples = Table("samples", metadata, autoload_with=connection)
    hashes = Table("processed_audio_hashes", metadata, autoload_with=connection)
    return samples, hashes


def upgrade() -> None:
    connection = op.get_bind()
    root = _library_root()
    samples, hashes = _tables(connection)

    sample_rows = list(connection.execute(select(samples.c.id, samples.c.path)))
    hash_rows = list(connection.execute(
        select(hashes.c.id, hashes.c.first_path).where(hashes.c.first_path.is_not(None))
    ))

    # Validate every value before changing any row.
    converted_samples = [
        (row.id, _absolute_to_relative(row.path, root)) for row in sample_rows
    ]
    converted_hashes = [
        (row.id, _absolute_to_relative(row.first_path, root)) for row in hash_rows
    ]

    for row_id, value in converted_samples:
        connection.execute(update(samples).where(samples.c.id == row_id).values(path=value))
    for row_id, value in converted_hashes:
        connection.execute(
            update(hashes).where(hashes.c.id == row_id).values(first_path=value)
        )


def downgrade() -> None:
    connection = op.get_bind()
    root = _library_root()
    samples, hashes = _tables(connection)

    sample_rows = list(connection.execute(select(samples.c.id, samples.c.path)))
    hash_rows = list(connection.execute(
        select(hashes.c.id, hashes.c.first_path).where(hashes.c.first_path.is_not(None))
    ))

    converted_samples = [
        (row.id, _relative_to_absolute(row.path, root)) for row in sample_rows
    ]
    converted_hashes = [
        (row.id, _relative_to_absolute(row.first_path, root)) for row in hash_rows
    ]

    for row_id, value in converted_samples:
        connection.execute(update(samples).where(samples.c.id == row_id).values(path=value))
    for row_id, value in converted_hashes:
        connection.execute(
            update(hashes).where(hashes.c.id == row_id).values(first_path=value)
        )
