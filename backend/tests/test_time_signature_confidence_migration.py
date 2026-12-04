"""Check this revision with foreign-key enforcement enabled."""

from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def test_confidence_drop_preserves_musical_metadata_and_references():
    revision_path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "a8c6e4b19d72_drop_time_signature_confidence.py"
    migration = runpy.run_path(str(revision_path))
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            execute = conn.exec_driver_sql
            execute("PRAGMA foreign_keys=ON")
            execute("CREATE TABLE songs (id INTEGER PRIMARY KEY, time_signature TEXT, bpm FLOAT)")
            execute("""CREATE TABLE samples (
                id INTEGER PRIMARY KEY, song_id INTEGER REFERENCES songs(id),
                time_signature TEXT, bpm FLOAT, beat_confidence FLOAT,
                time_signature_confidence FLOAT
            )""")
            execute("CREATE INDEX ix_samples_song ON samples(song_id)")
            for table in ("sample_tags", "sample_song_match_rejections"):
                execute(f"CREATE TABLE {table} (sample_id INTEGER REFERENCES samples(id) ON DELETE CASCADE)")
            execute("INSERT INTO songs VALUES (2, '6/8', 130)")
            execute("INSERT INTO samples VALUES (1, 2, '3/4', 100, 0.85, 0.6)")
            execute("INSERT INTO sample_tags VALUES (1)")
            execute("INSERT INTO sample_song_match_rejections VALUES (1)")

            with Operations.context(MigrationContext.configure(conn)):
                migration["upgrade"]()
                assert {c["name"] for c in inspect(conn).get_columns("samples")} == {
                    "id", "song_id", "time_signature", "bpm", "beat_confidence",
                }
                assert execute("SELECT * FROM samples").one() == (1, 2, "3/4", 100, 0.85)
                assert execute("SELECT * FROM songs").one() == (2, "6/8", 130)
                assert execute("SELECT * FROM sample_tags").scalar_one() == 1
                assert execute("SELECT * FROM sample_song_match_rejections").scalar_one() == 1
                assert inspect(conn).get_indexes("samples")[0]["name"] == "ix_samples_song"
                assert execute("PRAGMA foreign_key_check").fetchall() == []
                migration["downgrade"]()
                assert execute("SELECT time_signature_confidence FROM samples").one() == (None,)
    finally:
        engine.dispose()
