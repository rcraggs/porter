from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from app.ingest import calculate_content_hash, process_directory


def test_process_directory_runs_complete_pipeline(tmp_path: Path):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"

    first.touch()
    second.touch()

    def fake_analyser(files: list[dict]) -> list[dict]:
        results = []

        for item in files:
            enriched = dict(item)
            enriched["duration_seconds"] = 120.0
            enriched["music_start_seconds"] = 2.5
            enriched["bpm"] = 120.0
            enriched["beat_confidence"] = 3.5
            enriched["time_signature"] = "4/4"
            enriched["time_signature_confidence"] = 0.7
            enriched["analysis_error"] = None
            results.append(enriched)

        return results

    result = process_directory(
        tmp_path,
        analyser=fake_analyser,
    )

    assert len(result) == 2

    for item in result:
        assert "filename" in item
        assert "path" in item
        assert "created_at" in item
        assert "content_hash" in item
        assert item["content_hash"] == sha256(b"").hexdigest()
        assert "session_id" in item

        assert item["duration_seconds"] == 120.0
        assert item["music_start_seconds"] == 2.5
        assert item["bpm"] == 120.0
        assert item["beat_confidence"] == 3.5
        assert item["time_signature"] == "4/4"
        assert item["time_signature_confidence"] == 0.7
        assert item["analysis_error"] is None


def test_process_directory_passes_session_data_to_analyser(
    tmp_path: Path,
):
    audio_file = tmp_path / "sample.wav"
    audio_file.touch()

    received_files = []

    def fake_analyser(files: list[dict]) -> list[dict]:
        received_files.extend(files)
        return files

    process_directory(
        tmp_path,
        analyser=fake_analyser,
    )

    assert len(received_files) == 1
    assert received_files[0]["filename"] == "sample.wav"
    assert received_files[0]["session_id"] == "S001"


def test_process_directory_returns_empty_list_for_empty_directory(
    tmp_path: Path,
):
    analyser_called = False

    def fake_analyser(files: list[dict]) -> list[dict]:
        nonlocal analyser_called
        analyser_called = True

        assert files == []

        return []

    result = process_directory(
        tmp_path,
        analyser=fake_analyser,
    )

    assert result == []
    assert analyser_called is True


def test_process_directory_respects_session_gap(
    tmp_path: Path,
    monkeypatch,
):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"

    first.touch()
    second.touch()

    start = datetime(
        2026,
        11,
        26,
        10,
        0,
    ).astimezone()

    creation_times = {
        first.resolve(): start,
        second.resolve(): start + timedelta(minutes=60),
    }

    monkeypatch.setattr(
        "app.ingest._created_at",
        lambda path: creation_times[path.resolve()],
    )

    def fake_analyser(files: list[dict]) -> list[dict]:
        return files

    result = process_directory(
        tmp_path,
        gap_minutes=30,
        analyser=fake_analyser,
    )

    assert result[0]["session_id"] == "S001"
    assert result[1]["session_id"] == "S002"


def test_calculate_content_hash_uses_file_bytes(tmp_path: Path):
    audio_file = tmp_path / "sample.mp3"
    audio_file.write_bytes(b"same audio")

    assert calculate_content_hash(audio_file) == sha256(
        b"same audio"
    ).hexdigest()


def test_renamed_files_have_same_content_hash(tmp_path: Path):
    first = tmp_path / "first.mp3"
    renamed = tmp_path / "renamed.mp3"
    first.write_bytes(b"identical audio")
    renamed.write_bytes(b"identical audio")

    assert calculate_content_hash(first) == calculate_content_hash(renamed)
