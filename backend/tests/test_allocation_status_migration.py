"""Check persistent sample allocation state migration."""

from pathlib import Path
import runpy

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def test_allocation_status_migration_preserves_existing_rows():
    revision_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "5f0e1b2c3d4a_add_sample_allocation_status.py"
    )
    migration = runpy.run_path(str(revision_path))
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "CREATE TABLE samples (id INTEGER PRIMARY KEY, title TEXT)"
            )
            conn.exec_driver_sql("INSERT INTO samples VALUES (1, 'Existing')")

            with Operations.context(MigrationContext.configure(conn)):
                migration["upgrade"]()
                column = next(
                    item
                    for item in inspect(conn).get_columns("samples")
                    if item["name"] == "allocation_status"
                )
                assert column["nullable"] is True
                assert conn.exec_driver_sql(
                    "SELECT id, title, allocation_status FROM samples"
                ).one() == (1, "Existing", None)
                migration["downgrade"]()
    finally:
        engine.dispose()
