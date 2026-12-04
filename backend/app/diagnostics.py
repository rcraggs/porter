"""Startup validation and runtime diagnostics."""

from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.engine import make_url

from app.config import get_config_path, load_config


REQUIRED_TABLES = {
    "alembic_version",
    "samples",
    "songs",
    "tag_categories",
}


def _database_path(database_url: str) -> Path | None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return None
    return Path(url.database).expanduser().resolve()


def _migration_state(connection, backend_dir: Path) -> dict:
    alembic_config = AlembicConfig(str(backend_dir / "alembic.ini"))
    alembic_config.set_main_option(
        "script_location",
        str(backend_dir / "migrations"),
    )
    script = ScriptDirectory.from_config(alembic_config)
    heads = sorted(script.get_heads())
    current = sorted(
        revision
        for revision in MigrationContext.configure(connection).get_current_heads()
        if revision is not None
    )
    return {
        "current": current,
        "head": heads,
        "is_current": current == heads,
    }


def collect_diagnostics(*, validate: bool = False) -> dict:
    """Return safe runtime diagnostics and optionally enforce startup checks."""

    config_path = get_config_path()
    config = load_config(config_path)
    database_url = config["database"]["url"]
    database_path = _database_path(database_url)

    if validate and database_path is not None and not database_path.is_file():
        raise RuntimeError(f"Database file does not exist: {database_path}")

    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False}
        if database_url.startswith("sqlite")
        else {},
    )

    try:
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
            missing_tables = sorted(REQUIRED_TABLES - tables)
            if validate and missing_tables:
                raise RuntimeError(
                    "Database is missing required tables: "
                    + ", ".join(missing_tables)
                )

            migration = _migration_state(connection, config_path.parent)
            if validate and not migration["is_current"]:
                raise RuntimeError(
                    "Database migration is not current. "
                    f"Current: {migration['current'] or ['<none>']}; "
                    f"expected: {migration['head'] or ['<none>']}"
                )

            counts = {"songs": None, "samples": None, "tag_categories": None}
            if not missing_tables:
                from app.models import Sample, Song, TagCategory

                counts = {
                    "songs": connection.scalar(select(func.count(Song.id))),
                    "samples": connection.scalar(select(func.count(Sample.id))),
                    "tag_categories": connection.scalar(
                        select(func.count(TagCategory.id))
                    ),
                }
    finally:
        engine.dispose()

    return {
        "status": "ok",
        "config_file": str(config_path),
        "database": {
            "driver": make_url(database_url).get_backend_name(),
            "path": str(database_path) if database_path is not None else None,
            "exists": database_path.is_file() if database_path is not None else None,
            "size_bytes": (
                database_path.stat().st_size
                if database_path is not None and database_path.is_file()
                else None
            ),
            "missing_tables": missing_tables,
            **counts,
        },
        "migration": migration,
        "storage": {
            "inbox": config["storage"]["inbox"],
            "library": config["storage"]["library"],
        },
        "normalisation": {
            key: config["normalisation"][key]
            for key in (
                "target_lufs",
                "max_gain_db",
                "max_true_peak_dbtp",
            )
        },
    }


def print_diagnostics(diagnostics: dict, *, host: str, port: int) -> None:
    """Print concise startup information."""

    database = diagnostics["database"]
    migration = diagnostics["migration"]
    print("Music Samples backend")
    print(f"Config:       {diagnostics['config_file']}")
    print(f"Database:     {database['path'] or database['driver']}")
    print(f"Database size:{' '}{database['size_bytes'] if database['size_bytes'] is not None else 'n/a'} bytes")
    print(f"Songs:        {database['songs']}")
    print(f"Samples:      {database['samples']}")
    print(f"Tags:         {database['tag_categories']}")
    print(f"Migration:    {', '.join(migration['current'])} (current)")
    print(f"Listening:    http://{host}:{port}")
