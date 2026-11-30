"""Workflow orchestration for ingesting new audio samples."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import shutil
from typing import Any

from app.analyse import analyse_bpm_batch
from app.config import load_config
from app.database import (
    get_existing_content_hashes,
    persist_ingest_batch,
)
from app.ingest import assign_sessions, scan_directory


class WorkflowError(RuntimeError):
    """Base exception for ingest workflow failures."""


class WorkflowRollbackError(WorkflowError):
    """Raised when workflow rollback is incomplete."""


@dataclass
class WorkflowDependencies:
    """Replaceable workflow operations for testing."""

    scan: Callable[[str | Path], list[dict]] = scan_directory
    assign_sessions: Callable[[list[dict]], list[dict]] = assign_sessions
    analyse: Callable[[list[dict]], list[dict]] = analyse_bpm_batch
    persist: Callable[[list[dict]], dict] = persist_ingest_batch
    existing_hashes: Callable[[set[str]], set[str]] = (
        lambda content_hashes: set()
    )
    move: Callable[[str | Path, str | Path], Any] = shutil.move
    copy: Callable[[str | Path, str | Path], Any] = shutil.copy2


@dataclass
class MoveRecord:
    """One planned or completed file move."""

    file_id: int
    source: Path
    destination: Path
    completed: bool = False


@dataclass
class WorkflowResult:
    """Result returned by an ingest workflow run."""

    status: str
    files: list[dict] = field(default_factory=list)
    persistence: dict | None = None
    moved_files: list[MoveRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _normalise_datetime(value: datetime) -> datetime:
    """Return a timezone-aware UTC datetime."""

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def _make_session_key(session_files: list[dict]) -> str:
    """Create a stable persistent session identifier."""

    started_at = min(
        _normalise_datetime(item["created_at"])
        for item in session_files
    )

    session_members = "\n".join(
        sorted(
            (
                f"{item['filename']}|"
                f"{_normalise_datetime(item['created_at']).isoformat()}"
            )
            for item in session_files
        )
    )

    session_hash = sha256(
        session_members.encode("utf-8")
    ).hexdigest()[:8]

    timestamp = started_at.strftime("%Y%m%dT%H%M%SZ")

    return f"{timestamp}-{session_hash}"


def add_persistent_session_keys(files: list[dict]) -> list[dict]:
    """Replace batch-local session IDs with persistent keys.

    The original session identifier remains available as
    ``batch_session_id``.
    """

    grouped: dict[str, list[dict]] = {}

    for item in files:
        batch_session_id = item["session_id"]
        grouped.setdefault(batch_session_id, []).append(item)

    session_keys = {
        batch_session_id: _make_session_key(session_files)
        for batch_session_id, session_files in grouped.items()
    }

    result = []

    for item in files:
        enriched = dict(item)
        batch_session_id = item["session_id"]
        enriched["batch_session_id"] = batch_session_id
        enriched["session_id"] = session_keys[batch_session_id]
        result.append(enriched)

    return result


def _destination_directory(library: Path, item: dict) -> Path:
    """Return the permanent directory for a sample."""

    created_at = _normalise_datetime(item["created_at"])

    return (
        library
        / created_at.strftime("%Y")
        / created_at.strftime("%m")
        / item["session_id"]
    )


def _available_destination(
    destination: Path,
    reserved: set[Path],
) -> Path:
    """Return a destination that will not overwrite a file."""

    if destination not in reserved and not destination.exists():
        return destination

    stem = destination.stem
    suffix = destination.suffix
    number = 2

    while True:
        candidate = destination.with_name(
            f"{stem}-{number}{suffix}"
        )

        if candidate not in reserved and not candidate.exists():
            return candidate

        number += 1


def plan_storage_moves(
    files: list[dict],
    library: str | Path,
) -> list[MoveRecord]:
    """Plan permanent storage paths without moving files."""

    library_path = Path(library).expanduser().resolve()
    reserved: set[Path] = set()
    move_plan = []

    for file_id, item in enumerate(files, start=1):
        source = Path(item["path"]).expanduser().resolve()

        if not source.exists():
            raise FileNotFoundError(
                f"Source audio file does not exist: {source}"
            )

        if not source.is_file():
            raise ValueError(
                f"Source audio path is not a file: {source}"
            )

        directory = _destination_directory(
            library_path,
            item,
        )

        destination = _available_destination(
            directory / source.name,
            reserved,
        )

        reserved.add(destination)

        move_plan.append(
            MoveRecord(
                file_id=file_id,
                source=source,
                destination=destination,
            )
        )

    return move_plan


def rollback_moves(
    move_plan: list[MoveRecord],
    move: Callable[[str | Path, str | Path], Any] = shutil.move,
) -> list[str]:
    """Restore completed moves in reverse order."""

    errors = []

    for record in reversed(move_plan):
        if not record.completed:
            continue

        try:
            record.source.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            move(record.destination, record.source)
            record.completed = False
        except Exception as exc:
            errors.append(
                f"{record.destination} -> {record.source}: {exc}"
            )

    return errors


def rollback_copies(
    move_plan: list[MoveRecord],
) -> list[str]:
    """Delete completed destination copies in reverse order."""

    errors = []

    for record in reversed(move_plan):
        if not record.completed:
            continue

        try:
            record.destination.unlink()
            record.completed = False
        except Exception as exc:
            errors.append(f"{record.destination}: {exc}")

    return errors


def execute_move_plan(
    files: list[dict],
    move_plan: list[MoveRecord],
    move: Callable[[str | Path, str | Path], Any] = shutil.move,
    *,
    keep_source: bool = False,
) -> list[dict]:
    """Transfer files and update their paths in memory."""

    result = [dict(item) for item in files]

    try:
        for record in move_plan:
            record.destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            move(record.source, record.destination)
            record.completed = True

            item = result[record.file_id - 1]
            item["source_path"] = str(record.source)
            item["path"] = str(record.destination)

    except Exception as exc:
        if keep_source:
            rollback_errors = rollback_copies(move_plan)
        else:
            rollback_errors = rollback_moves(
                move_plan,
                move=move,
            )

        if rollback_errors:
            details = "; ".join(rollback_errors)

            raise WorkflowRollbackError(
                "File transfer failed and rollback "
                f"was incomplete: {details}"
            ) from exc

        if keep_source:
            raise WorkflowError(
                "File copying failed; completed copies "
                "were removed and source files remain"
            ) from exc

        raise WorkflowError(
            f"File movement failed: {exc}"
        ) from exc

    return result


def filter_duplicate_files(
    files: list[dict],
    existing_hashes: set[str],
) -> tuple[list[dict], list[dict]]:
    """Split scanned files into new files and duplicate files."""

    new_files = []
    duplicates = []
    batch_hashes: set[str] = set()

    for item in files:
        content_hash = item["content_hash"]
        if content_hash in existing_hashes or content_hash in batch_hashes:
            duplicates.append(item)
            continue
        batch_hashes.add(content_hash)
        new_files.append(item)

    return new_files, duplicates


def run_ingest_workflow(
    inbox: str | Path | None = None,
    *,
    library: str | Path | None = None,
    persist: bool = True,
    keep_source: bool = False,
    dependencies: WorkflowDependencies | None = None,
) -> WorkflowResult:
    """Discover, analyse, store and persist new samples.

    Reconciliation is deliberately excluded. It will run later as a
    separate asynchronous process against samples already stored in
    the database.
    """

    config = load_config()
    storage_config = config["storage"]

    inbox_path = Path(
        inbox if inbox is not None else storage_config["inbox"]
    ).expanduser().resolve()

    library_path = Path(
        library if library is not None else storage_config["library"]
    ).expanduser().resolve()

    deps = (
        dependencies
        if dependencies is not None
        else WorkflowDependencies(
            existing_hashes=get_existing_content_hashes,
        )
    )

    files = deps.scan(inbox_path)

    if not files:
        return WorkflowResult(status="no_files")

    scanned_hashes = {item["content_hash"] for item in files}
    files, duplicates = filter_duplicate_files(
        files,
        deps.existing_hashes(scanned_hashes),
    )
    duplicate_warnings = [
        f"Skipped previously processed file: {item['filename']}"
        for item in duplicates
    ]

    if not files:
        return WorkflowResult(
            status="no_new_files",
            warnings=duplicate_warnings,
        )

    files = deps.assign_sessions(files)
    files = deps.analyse(files)
    persistent_files = add_persistent_session_keys(files)

    if not persist:
        return WorkflowResult(
            status="completed",
            files=persistent_files,
            warnings=[
                *duplicate_warnings,
                "Persistence disabled; files were not moved.",
            ],
        )

    move_plan = plan_storage_moves(
        persistent_files,
        library_path,
    )

    file_operation = deps.copy if keep_source else deps.move

    moved_files = execute_move_plan(
        persistent_files,
        move_plan,
        move=file_operation,
        keep_source=keep_source,
    )

    try:
        persistence_result = deps.persist(moved_files)
    except Exception as exc:
        if keep_source:
            rollback_errors = rollback_copies(move_plan)
        else:
            rollback_errors = rollback_moves(
                move_plan,
                move=deps.move,
            )

        if rollback_errors:
            details = "; ".join(rollback_errors)

            raise WorkflowRollbackError(
                "Persistence failed and file rollback "
                f"was incomplete: {details}"
            ) from exc

        if keep_source:
            raise WorkflowError(
                "Persistence failed; copied library files "
                "were removed and source files remain"
            ) from exc

        raise WorkflowError(
            "Persistence failed; moved files were restored"
        ) from exc

    warnings = list(duplicate_warnings)

    if keep_source:
        warnings.append(
            "Source files were copied, not moved; "
            "they remain in the inbox."
        )

    return WorkflowResult(
        status="completed",
        files=moved_files,
        persistence=persistence_result,
        moved_files=move_plan,
        warnings=warnings,
    )


# Temporary compatibility alias for callers using the old name.
run_workflow = run_ingest_workflow
