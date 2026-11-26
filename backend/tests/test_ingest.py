from datetime import datetime
from pathlib import Path

import pytest

from app.ingest import assign_sessions, scan_directory


def test_scan_directory_returns_audio_files(tmp_path: Path):
    (tmp_path / "chorus.mp3").touch()
    (tmp_path / "verse.m4a").touch()
    (tmp_path / "notes.txt").touch()

    files = scan_directory(tmp_path)

    assert [item["filename"] for item in files] == ["chorus.mp3", "verse.m4a"]

    for item in files:
        assert Path(item["path"]).is_absolute()
        assert item["created_at"].tzinfo is not None


def test_scan_directory_is_not_recursive(tmp_path: Path):
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "hidden.mp3").touch()

    assert scan_directory(tmp_path) == []


def test_scan_directory_rejects_missing_directory(tmp_path: Path):
    missing = tmp_path / "missing"

    with pytest.raises(FileNotFoundError):
        scan_directory(missing)


def sample(filename: str, created_at: datetime) -> dict:
    return {
        "filename": filename,
        "path": f"/fake/{filename}",
        "created_at": created_at,
    }


def test_assign_sessions_groups_nearby_files_on_same_day():
    files = [
        sample("one.mp3", datetime(2026, 7, 14, 18, 22)),
        sample("two.mp3", datetime(2026, 7, 14, 18, 39)),
        sample("three.mp3", datetime(2026, 7, 14, 19, 5)),
    ]

    result = assign_sessions(files)

    assert [item["session_id"] for item in result] == ["S001", "S001", "S001"]


def test_assign_sessions_starts_new_session_after_gap():
    files = [
        sample("one.mp3", datetime(2026, 7, 14, 18, 22)),
        sample("two.mp3", datetime(2026, 7, 14, 22, 30)),
    ]

    result = assign_sessions(files)

    assert [item["session_id"] for item in result] == ["S001", "S002"]


def test_assign_sessions_starts_new_session_on_new_day():
    files = [
        sample("late.mp3", datetime(2026, 7, 14, 23, 50)),
        sample("early.mp3", datetime(2026, 7, 15, 0, 10)),
    ]

    result = assign_sessions(files)

    assert [item["session_id"] for item in result] == ["S001", "S002"]


def test_assign_sessions_sorts_by_creation_time():
    files = [
        sample("later.mp3", datetime(2026, 7, 14, 18, 39)),
        sample("earlier.mp3", datetime(2026, 7, 14, 18, 22)),
    ]

    result = assign_sessions(files)

    assert [item["filename"] for item in result] == ["earlier.mp3", "later.mp3"]
    assert [item["session_id"] for item in result] == ["S001", "S001"]


def test_assign_sessions_does_not_modify_input():
    files = [sample("one.mp3", datetime(2026, 7, 14, 18, 22))]

    assign_sessions(files)

    assert "session_id" not in files[0]
