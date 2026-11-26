from pathlib import Path

from app.analyse import analyse_bpm_batch


def test_batch_adds_all_analysis_results():
    files = [
        {
            "path": "/music/sample.wav",
            "filename": "sample.wav",
        }
    ]

    def fake_analyser(filename: str | Path) -> dict:
        assert str(filename) == "/music/sample.wav"

        return {
            "duration_seconds": 120.5,
            "music_start_seconds": 4.25,
            "bpm": 111.0,
            "beat_confidence": 3.5,
            "time_signature": "4/4",
            "time_signature_confidence": 0.72,
        }

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert result == [
        {
            "path": "/music/sample.wav",
            "filename": "sample.wav",
            "duration_seconds": 120.5,
            "music_start_seconds": 4.25,
            "bpm": 111.0,
            "beat_confidence": 3.5,
            "time_signature": "4/4",
            "time_signature_confidence": 0.72,
            "analysis_error": None,
        }
    ]


def test_batch_does_not_modify_original_input():
    files = [
        {
            "path": "/music/sample.wav",
            "filename": "sample.wav",
        }
    ]

    original = dict(files[0])

    def fake_analyser(filename: str | Path) -> dict:
        return {
            "duration_seconds": 60.0,
            "music_start_seconds": 2.0,
            "bpm": 120.0,
            "beat_confidence": 4.0,
            "time_signature": "4/4",
            "time_signature_confidence": 0.8,
        }

    analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert files[0] == original


def test_batch_handles_unknown_time_signature():
    files = [
        {"path": "/music/sample.wav"}
    ]

    def fake_analyser(filename: str | Path) -> dict:
        return {
            "duration_seconds": 90.0,
            "music_start_seconds": 0.0,
            "bpm": 87.5,
            "beat_confidence": 2.1,
            "time_signature": "unknown",
            "time_signature_confidence": 0.05,
        }

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert result[0]["time_signature"] == "unknown"
    assert result[0]["time_signature_confidence"] == 0.05
    assert result[0]["analysis_error"] is None


def test_batch_allows_missing_optional_time_signature_fields():
    files = [
        {"path": "/music/sample.wav"}
    ]

    def fake_analyser(filename: str | Path) -> dict:
        return {
            "duration_seconds": 60.0,
            "music_start_seconds": 0.0,
            "bpm": 100.0,
            "beat_confidence": 2.5,
        }

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert result[0]["time_signature"] is None
    assert result[0]["time_signature_confidence"] is None
    assert result[0]["analysis_error"] is None


def test_batch_continues_after_analysis_failure():
    files = [
        {"path": "/music/bad.wav"},
        {"path": "/music/good.wav"},
    ]

    def fake_analyser(filename: str | Path) -> dict:
        if str(filename) == "/music/bad.wav":
            raise RuntimeError("cannot decode")

        return {
            "duration_seconds": 60.0,
            "music_start_seconds": 3.0,
            "bpm": 111.0,
            "beat_confidence": 4.0,
            "time_signature": "3/4",
            "time_signature_confidence": 0.65,
        }

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert result[0]["duration_seconds"] is None
    assert result[0]["music_start_seconds"] is None
    assert result[0]["bpm"] is None
    assert result[0]["beat_confidence"] is None
    assert result[0]["time_signature"] is None
    assert result[0]["time_signature_confidence"] is None
    assert result[0]["analysis_error"] == (
        "RuntimeError: cannot decode"
    )

    assert result[1]["duration_seconds"] == 60.0
    assert result[1]["music_start_seconds"] == 3.0
    assert result[1]["bpm"] == 111.0
    assert result[1]["beat_confidence"] == 4.0
    assert result[1]["time_signature"] == "3/4"
    assert result[1]["time_signature_confidence"] == 0.65
    assert result[1]["analysis_error"] is None


def test_batch_processes_multiple_successful_files():
    files = [
        {"path": "/music/one.wav"},
        {"path": "/music/two.wav"},
    ]

    results_by_path = {
        "/music/one.wav": {
            "duration_seconds": 100.0,
            "music_start_seconds": 0.0,
            "bpm": 120.0,
            "beat_confidence": 4.1,
            "time_signature": "4/4",
            "time_signature_confidence": 0.7,
        },
        "/music/two.wav": {
            "duration_seconds": 80.0,
            "music_start_seconds": 6.5,
            "bpm": 90.0,
            "beat_confidence": 3.2,
            "time_signature": "3/4",
            "time_signature_confidence": 0.6,
        },
    }

    def fake_analyser(filename: str | Path) -> dict:
        return results_by_path[str(filename)]

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert len(result) == 2

    assert result[0]["bpm"] == 120.0
    assert result[0]["time_signature"] == "4/4"

    assert result[1]["bpm"] == 90.0
    assert result[1]["time_signature"] == "3/4"