"""Check BPM source migration backfill and data preservation."""

from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def test_bpm_source_migration_backfills_and_preserves_relationships():
    revision_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "cc3f1a2b4d5e_add_sample_bpm_source.py"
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
                    bpm FLOAT,
                    beat_confidence FLOAT
                )"""
            )
            execute(
                "CREATE TABLE sample_tags "
                "(sample_id INTEGER REFERENCES samples(id) ON DELETE CASCADE)"
            )
            execute("INSERT INTO songs VALUES (2, 'Song')")
            execute("INSERT INTO samples VALUES (1, 2, 120, 0.8)")
            execute("INSERT INTO samples VALUES (2, 2, 100, NULL)")
            execute("INSERT INTO samples VALUES (3, 2, NULL, NULL)")
            execute("INSERT INTO sample_tags VALUES (1)")

            with Operations.context(MigrationContext.configure(conn)):
                migration["upgrade"]()
                assert {column["name"] for column in inspect(conn).get_columns("samples")} == {
                    "id",
                    "song_id",
                    "bpm",
                    "beat_confidence",
                    "bpm_source",
                }
                assert execute(
                    "SELECT id, bpm_source FROM samples ORDER BY id"
                ).all() == [
                    (1, "analysis"),
                    (2, "manual"),
                    (3, None),
                ]
                assert execute("SELECT * FROM songs").one() == (2, "Song")
                assert execute("SELECT sample_id FROM sample_tags").one() == (1,)
                assert execute("PRAGMA foreign_key_check").fetchall() == []

                migration["downgrade"]()
                assert "bpm_source" not in {
                    column["name"]
                    for column in inspect(conn).get_columns("samples")
                }
    finally:
        engine.dispose()
