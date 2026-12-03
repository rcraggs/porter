"""Tests for the ingest workflow manager."""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import shutil

import pytest

import app.workflow as workflow
from app.workflow import (
    WorkflowDependencies,
    WorkflowError,
    add_persistent_session_keys,
    plan_storage_moves,
    run_ingest_workflow,
)


@pytest.fixture
def workflow_config(
    tmp_path,
    monkeypatch,
):
    """Provide isolated inbox and library directories."""

    inbox = tmp_path / "inbox"
    library = tmp_path / "library"

    inbox.mkdir()
    library.mkdir()

    monkeypatch.setattr(
        workflow,
        "load_config",
        lambda: {
            "storage": {
                "inbox": str(inbox),
                "library": str(library),
            }
        },
    )

    return inbox, library


def make_file_record(
    path: Path,
    *,
    filename: str | None = None,
    session_id: str = "S001",
    created_at: datetime | None = None,
) -> dict:
    """Create one representative workflow file record."""

    if filename is None:
        filename = path.name

    if created_at is None:
        created_at = datetime(
            2026,
            11,
            27,
            10,
            30,
            tzinfo=timezone.utc,
        )

    content = path.read_bytes() if path.is_file() else str(path).encode()
    return {
        "filename": filename,
        "content_hash": sha256(content).hexdigest(),
        "path": str(path),
        "created_at": created_at,
        "session_id": session_id,
    }


def identity(files: list[dict]) -> list[dict]:
    """Return workflow records unchanged."""

    return files


def test_no_files_is_successful_no_op(
    workflow_config,
):
    dependencies = WorkflowDependencies(
        scan=lambda path: [],
        assign_sessions=identity,
        analyse=identity,
        persist=lambda files: {},
    )

    result = run_ingest_workflow(
        dependencies=dependencies,
    )

    assert result.status == "no_files"
    assert result.files == []
    assert result.persistence is None
    assert result.moved_files == []
    assert result.warnings == []


def test_ingest_moves_and_persists_file(
    workflow_config,
):
    inbox, library = workflow_config

    source = inbox / "sample.mp3"
    source.write_bytes(b"audio")

    records = [
        make_file_record(source)
    ]

    persisted = {}

    def fake_persist(files: list[dict]) -> dict:
        persisted["files"] = files

        return {
            "created_sessions": 1,
            "created_samples": 1,
            "existing_samples": 0,
        }

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=identity,
        persist=fake_persist,
        move=shutil.move,
    )

    result = run_ingest_workflow(
        dependencies=dependencies,
    )

    assert result.status == "completed"

    assert result.persistence == {
        "created_sessions": 1,
        "created_samples": 1,
        "existing_samples": 0,
    }

    assert not source.exists()

    permanent_path = Path(
        result.files[0]["path"]
    )

    assert permanent_path.exists()
    assert permanent_path.is_relative_to(
        library
    )

    assert result.files[0]["source_path"] == str(
        source.resolve()
    )

    assert persisted["files"][0]["path"] == str(
        permanent_path
    )

    assert len(result.moved_files) == 1
    assert result.moved_files[0].completed is True


def test_session_assignment_and_analysis_are_called(
    workflow_config,
):
    inbox, _ = workflow_config

    source = inbox / "sample.mp3"
    source.write_bytes(b"audio")

    records = [
        make_file_record(source)
    ]

    calls = []

    def fake_assign(files: list[dict]) -> list[dict]:
        calls.append("assign")

        result = [
            dict(item)
            for item in files
        ]

        result[0]["session_id"] = "S999"

        return result


    def fake_analyse(files: list[dict]) -> list[dict]:
        calls.append("analyse")

        result = [
            dict(item)
            for item in files
        ]

        result[0]["bpm"] = 120.0

        return result

    def fake_persist(files: list[dict]) -> dict:
        calls.append("persist")

        assert files[0]["bpm"] == 120.0
        assert files[0]["batch_session_id"] == "S999"

        return {
            "created_sessions": 1,
            "created_samples": 1,
            "existing_samples": 0,
        }

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=fake_assign,
        analyse=fake_analyse,
        persist=fake_persist,
        move=shutil.move,
    )

    run_ingest_workflow(
        dependencies=dependencies,
    )

    assert calls == [
        "assign",
        "analyse",
        "persist",
    ]


def test_persistence_disabled_does_not_move_file(
    workflow_config,
):
    inbox, library = workflow_config

    source = inbox / "sample.mp3"
    source.write_bytes(b"audio")

    records = [
        make_file_record(source)
    ]

    persist_called = False

    def fake_persist(files: list[dict]) -> dict:
        nonlocal persist_called

        persist_called = True

        return {}

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=identity,
        persist=fake_persist,
        move=shutil.move,
    )

    result = run_ingest_workflow(
        persist=False,
        dependencies=dependencies,
    )

    assert result.status == "completed"
    assert source.exists()
    assert persist_called is False
    assert result.persistence is None
    assert result.moved_files == []

    assert list(
        library.rglob("sample.mp3")
    ) == []

    assert result.warnings == [
        "Persistence disabled; files were not moved.",
    ]


def test_persistence_failure_restores_source_file(
    workflow_config,
):
    inbox, library = workflow_config

    source = inbox / "sample.mp3"
    source.write_bytes(b"audio")

    records = [
        make_file_record(source)
    ]

    def failing_persist(
        files: list[dict],
    ) -> dict:
        raise RuntimeError(
            "database unavailable"
        )

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=identity,
        persist=failing_persist,
        move=shutil.move,
    )

    with pytest.raises(
        WorkflowError,
        match="Persistence failed",
    ):
        run_ingest_workflow(
            dependencies=dependencies,
        )

    assert source.exists()

    assert list(
        library.rglob("sample.mp3")
    ) == []


def test_move_failure_restores_completed_moves(
    workflow_config,
):
    inbox, library = workflow_config

    first = inbox / "first.mp3"
    second = inbox / "second.mp3"

    first.write_bytes(b"first")
    second.write_bytes(b"second")

    records = [
        make_file_record(first),
        make_file_record(second),
    ]

    forward_move_count = 0

    def failing_second_forward_move(
        source,
        destination,
    ):
        nonlocal forward_move_count

        source_path = Path(source)

        if source_path.parent == inbox:
            forward_move_count += 1

            if forward_move_count == 2:
                raise RuntimeError(
                    "simulated move failure"
                )

        return shutil.move(
            source,
            destination,
        )

    persist_called = False

    def fake_persist(files: list[dict]) -> dict:
        nonlocal persist_called

        persist_called = True

        return {}

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=identity,
        persist=fake_persist,
        move=failing_second_forward_move,
    )

    with pytest.raises(
        WorkflowError,
        match="File movement failed",
    ):
        run_ingest_workflow(
            dependencies=dependencies,
        )

    assert first.exists()
    assert second.exists()
    assert persist_called is False

    assert list(
        library.rglob("*.mp3")
    ) == []


def test_adds_stable_persistent_session_key(
    tmp_path,
):
    first = tmp_path / "one.mp3"
    second = tmp_path / "two.mp3"

    records = [
        make_file_record(
            first,
            session_id="S001",
        ),
        make_file_record(
            second,
            session_id="S001",
        ),
    ]

    first_result = add_persistent_session_keys(
        records
    )

    second_result = add_persistent_session_keys(
        records
    )

    assert (
        first_result[0]["session_id"]
        == second_result[0]["session_id"]
    )

    assert (
        first_result[0]["session_id"]
        == first_result[1]["session_id"]
    )

    assert (
        first_result[0]["batch_session_id"]
        == "S001"
    )

    assert records[0]["session_id"] == "S001"


def test_different_sessions_receive_different_keys(
    tmp_path,
):
    first = tmp_path / "one.mp3"
    second = tmp_path / "two.mp3"

    records = [
        make_file_record(
            first,
            session_id="S001",
        ),
        make_file_record(
            second,
            session_id="S002",
        ),
    ]

    result = add_persistent_session_keys(
        records
    )

    assert (
        result[0]["session_id"]
        != result[1]["session_id"]
    )


def test_destination_collision_is_renamed(
    workflow_config,
):
    inbox, library = workflow_config

    source = inbox / "sample.mp3"
    source.write_bytes(b"new")

    records = add_persistent_session_keys(
        [
            make_file_record(source)
        ]
    )

    first_plan = plan_storage_moves(
        records,
        library,
    )

    existing_destination = (
        first_plan[0].destination
    )

    existing_destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    existing_destination.write_bytes(
        b"existing"
    )

    second_plan = plan_storage_moves(
        records,
        library,
    )

    assert (
        second_plan[0].destination.name
        == "sample-2.mp3"
    )

    assert existing_destination.read_bytes() == (
        b"existing"
    )


def test_plan_rejects_missing_source_file(
    workflow_config,
):
    inbox, library = workflow_config

    missing = inbox / "missing.mp3"

    records = add_persistent_session_keys(
        [
            make_file_record(missing)
        ]
    )

    with pytest.raises(
        FileNotFoundError,
        match="Source audio file does not exist",
    ):
        plan_storage_moves(
            records,
            library,
        )


def test_explicit_inbox_and_library_override_config(
    workflow_config,
    tmp_path,
):
    configured_inbox, configured_library = (
        workflow_config
    )

    alternative_inbox = (
        tmp_path / "alternative-inbox"
    )

    alternative_library = (
        tmp_path / "alternative-library"
    )

    alternative_inbox.mkdir()
    alternative_library.mkdir()

    source = alternative_inbox / "sample.mp3"
    source.write_bytes(b"audio")

    records = [
        make_file_record(source)
    ]

    scanned_paths = []

    def fake_scan(path):
        scanned_paths.append(Path(path))

        return records

    dependencies = WorkflowDependencies(
        scan=fake_scan,
        assign_sessions=identity,
        analyse=identity,
        persist=lambda files: {
            "created_sessions": 1,
            "created_samples": 1,
            "existing_samples": 0,
        },
        move=shutil.move,
    )

    result = run_ingest_workflow(
        inbox=alternative_inbox,
        library=alternative_library,
        dependencies=dependencies,
    )

    assert scanned_paths == [
        alternative_inbox.resolve()
    ]

    assert Path(
        result.files[0]["path"]
    ).is_relative_to(
        alternative_library
    )

    assert list(
        configured_inbox.iterdir()
    ) == []

    assert list(
        configured_library.rglob("*.mp3")
    ) == []


def test_keep_source_copy_failure_removes_completed_copies(
    workflow_config,
):
    inbox, library = workflow_config

    first = inbox / "first.mp3"
    second = inbox / "second.mp3"

    first.write_bytes(b"first")
    second.write_bytes(b"second")

    records = [
        make_file_record(first),
        make_file_record(second),
    ]

    copy_count = 0

    def failing_second_copy(
        source,
        destination,
    ):
        nonlocal copy_count

        copy_count += 1

        if copy_count == 2:
            raise RuntimeError(
                "simulated copy failure"
            )

        return shutil.copy2(
            source,
            destination,
        )

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=identity,
        persist=lambda files: {},
        copy=failing_second_copy,
    )

    with pytest.raises(
        WorkflowError,
        match="File copying failed",
    ):
        run_ingest_workflow(
            keep_source=True,
            dependencies=dependencies,
        )

    assert first.exists()
    assert second.exists()
    assert list(library.rglob("*.mp3")) == []


def test_existing_hash_is_skipped_before_analysis_and_move(workflow_config):
    inbox, library = workflow_config
    source = inbox / "renamed.mp3"
    source.write_bytes(b"already imported audio")
    record = make_file_record(source)
    analysed = False

    def fake_analyse(files):
        nonlocal analysed
        analysed = True
        return files

    dependencies = WorkflowDependencies(
        scan=lambda path: [record],
        assign_sessions=identity,
        analyse=fake_analyse,
        persist=lambda files: {},
        existing_hashes=lambda hashes: {record["content_hash"]},
        move=shutil.move,
    )

    result = run_ingest_workflow(dependencies=dependencies)

    assert result.status == "no_new_files"
    assert source.exists()
    assert analysed is False
    assert list(library.rglob("*.mp3")) == []
    assert result.warnings == [
        "Skipped previously processed file: renamed.mp3"
    ]


def test_duplicate_hash_within_batch_is_analysed_and_moved_once(
    workflow_config,
):
    inbox, library = workflow_config
    first = inbox / "first.mp3"
    second = inbox / "second.mp3"
    first.write_bytes(b"same audio")
    second.write_bytes(b"same audio")
    records = [make_file_record(first), make_file_record(second)]
    analysed_files = []

    def fake_analyse(files):
        analysed_files.extend(files)
        return files

    dependencies = WorkflowDependencies(
        scan=lambda path: records,
        assign_sessions=identity,
        analyse=fake_analyse,
        persist=lambda files: {
            "created_sessions": 1,
            "created_samples": 1,
            "existing_samples": 0,
        },
        move=shutil.move,
    )

    result = run_ingest_workflow(dependencies=dependencies)

    assert result.status == "completed"
    assert len(analysed_files) == 1
    assert len(result.moved_files) == 1
    assert first.exists() is False
    assert second.exists() is True
    assert len(list(library.rglob("*.mp3"))) == 1
    assert result.warnings == [
        "Skipped previously processed file: second.mp3"
    ]


def test_persistence_failure_does_not_mark_hash_as_processed(
    workflow_config,
):
    inbox, _ = workflow_config
    source = inbox / "sample.mp3"
    source.write_bytes(b"new audio")
    record = make_file_record(source)
    looked_up_hashes = []

    def lookup(hashes):
        looked_up_hashes.append(hashes)
        return set()

    dependencies = WorkflowDependencies(
        scan=lambda path: [record],
        assign_sessions=identity,
        analyse=identity,
        persist=lambda files: (_ for _ in ()).throw(
            RuntimeError("database unavailable")
        ),
        existing_hashes=lookup,
        move=shutil.move,
    )

    with pytest.raises(WorkflowError, match="Persistence failed"):
        run_ingest_workflow(dependencies=dependencies)

    assert source.exists()
    assert looked_up_hashes == [{record["content_hash"]}]


def test_same_content_different_filename_is_skipped_on_later_ingest(
    workflow_config,
):
    """A later file with identical bytes is rejected by content hash."""
    inbox, library = workflow_config
    processed_hashes = set()
    persisted = []

    def persist(files):
        persisted.extend(dict(item) for item in files)
        processed_hashes.update(item["content_hash"] for item in files)
        return {
            "created_sessions": 1,
            "created_samples": len(files),
            "existing_samples": 0,
        }

    dependencies = WorkflowDependencies(
        scan=lambda path: [
            make_file_record(file)
            for file in sorted(Path(path).glob("*.mp3"))
        ],
        assign_sessions=identity,
        analyse=identity,
        persist=persist,
        existing_hashes=lambda hashes: hashes & processed_hashes,
        move=shutil.move,
    )

    first = inbox / "first.mp3"
    first.write_bytes(b"identical audio content")
    first_result = run_ingest_workflow(dependencies=dependencies)

    assert first_result.status == "completed"
    assert len(persisted) == 1
    assert len(list(library.rglob("*.mp3"))) == 1

    renamed = inbox / "renamed.mp3"
    renamed.write_bytes(b"identical audio content")
    second_result = run_ingest_workflow(dependencies=dependencies)

    assert second_result.status == "no_new_files"
    assert renamed.exists()
    assert len(persisted) == 1
    assert len(list(library.rglob("*.mp3"))) == 1
    assert second_result.warnings == [
        "Skipped previously processed file: renamed.mp3"
    ]


def test_same_filename_different_content_is_not_treated_as_duplicate(
    workflow_config,
):
    """Filename reuse does not suppress genuinely different audio."""
    inbox, library = workflow_config
    processed_hashes = set()
    persisted_hashes = []

    def persist(files):
        hashes = [item["content_hash"] for item in files]
        persisted_hashes.extend(hashes)
        processed_hashes.update(hashes)
        return {
            "created_sessions": 1,
            "created_samples": len(files),
            "existing_samples": 0,
        }

    dependencies = WorkflowDependencies(
        scan=lambda path: [
            make_file_record(file)
            for file in sorted(Path(path).glob("*.mp3"))
        ],
        assign_sessions=identity,
        analyse=identity,
        persist=persist,
        existing_hashes=lambda hashes: hashes & processed_hashes,
        move=shutil.move,
    )

    first = inbox / "sample.mp3"
    first.write_bytes(b"first audio content")
    first_result = run_ingest_workflow(dependencies=dependencies)
    assert first_result.status == "completed"

    second = inbox / "sample.mp3"
    second.write_bytes(b"different audio content")
    second_result = run_ingest_workflow(dependencies=dependencies)

    assert second_result.status == "completed"
    assert len(persisted_hashes) == 2
    assert persisted_hashes[0] != persisted_hashes[1]
    assert len(list(library.rglob("*.mp3"))) == 2
