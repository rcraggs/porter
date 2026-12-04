"""Check the loudness migration preserves existing sample data."""

from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def test_loudness_migration_preserves_rows_relationships_and_indexes():
    revision_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "7c2a4d91e6b3_add_sample_loudness_lufs.py"
    )
    migration = runpy.run_path(str(revision_path))
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            execute = conn.exec_driver_sql
            execute("PRAGMA foreign_keys=ON")
            execute("CREATE TABLE songs (id INTEGER PRIMARY KEY, title TEXT)")
            execute(
                """CREATE TABLE samples (
                    id INTEGER PRIMARY KEY,
                    song_id INTEGER REFERENCES songs(id),
                    path TEXT NOT NULL,
                    bpm FLOAT,
                    beat_confidence FLOAT,
                    bpm_source TEXT,
                    preview_start_seconds FLOAT,
                    preview_end_seconds FLOAT,
                    time_signature TEXT
                )"""
            )
            execute("CREATE INDEX ix_samples_path ON samples(path)")
            execute(
                """CREATE TABLE sample_tags (
                    sample_id INTEGER REFERENCES samples(id) ON DELETE CASCADE,
                    tag_id INTEGER
                )"""
            )
            execute("INSERT INTO songs VALUES (2, 'Song')")
            execute(
                """INSERT INTO samples VALUES
                    (1, 2, 'audio.wav', 120, 0.8, 'analysis', 4, 13, '3/4')"""
            )
            execute("INSERT INTO sample_tags VALUES (1, 9)")

            with Operations.context(MigrationContext.configure(conn)):
                migration["upgrade"]()

                columns = inspect(conn).get_columns("samples")
                loudness = next(
                    column for column in columns
                    if column["name"] == "loudness_lufs"
                )
                assert loudness["nullable"] is True
                assert execute(
                    """SELECT id, song_id, path, bpm, beat_confidence,
                              bpm_source, preview_start_seconds,
                              preview_end_seconds, time_signature, loudness_lufs
                       FROM samples"""
                ).one() == (
                    1, 2, "audio.wav", 120.0, 0.8, "analysis",
                    4.0, 13.0, "3/4", None,
                )
                assert execute("SELECT * FROM songs").one() == (2, "Song")
                assert execute("SELECT * FROM sample_tags").one() == (1, 9)
                assert execute("PRAGMA foreign_key_check").fetchall() == []
                assert "ix_samples_path" in {
                    index["name"] for index in inspect(conn).get_indexes("samples")
                }

                migration["downgrade"]()
                assert "loudness_lufs" not in {
                    column["name"]
                    for column in inspect(conn).get_columns("samples")
                }
    finally:
        engine.dispose()
