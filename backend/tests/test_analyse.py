from pathlib import Path

import numpy as np
import pytest

import app.analyse as analyse
from app.analyse import (
    analyse_bpm,
    analyse_bpm_batch,
    estimate_time_signature,
)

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
    assert result[0]["bpm"] is None
    assert result[0]["beat_confidence"] is None
    assert result[0]["time_signature"] is None
    assert result[0]["time_signature_confidence"] is None
    assert result[0]["analysis_error"] == (
        "RuntimeError: cannot decode"
    )

    assert result[1]["duration_seconds"] == 60.0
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
            "bpm": 120.0,
            "beat_confidence": 4.1,
            "time_signature": "4/4",
            "time_signature_confidence": 0.7,
        },
        "/music/two.wav": {
            "duration_seconds": 80.0,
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





def test_time_signature_unknown_with_too_few_beats():
    result = estimate_time_signature(
        np.ones(analyse.SAMPLE_RATE, dtype=np.float32),
        np.arange(10, dtype=np.float32),
    )

    assert result == {
        "time_signature": "unknown",
        "time_signature_confidence": 0.0,
    }


def test_analyse_bpm_rejects_missing_file(tmp_path):
    missing = tmp_path / "missing.wav"

    with pytest.raises(
        FileNotFoundError,
        match="Audio file does not exist",
    ):
        analyse_bpm(missing)


def test_analyse_bpm_rejects_directory(tmp_path):
    directory = tmp_path / "audio"
    directory.mkdir()

    with pytest.raises(
        ValueError,
        match="Audio path is not a file",
    ):
        analyse_bpm(directory)


def test_analyse_bpm_rejects_empty_decoded_audio(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "empty.wav"
    path.touch()

    class FakeLoader:
        def __init__(self, **kwargs):
            pass

        def __call__(self):
            return np.array([], dtype=np.float32)

    monkeypatch.setattr(
        analyse.es,
        "MonoLoader",
        FakeLoader,
    )

    with pytest.raises(
        ValueError,
        match="Audio file contains no samples",
    ):
        analyse_bpm(path)


def test_analyse_bpm_returns_rounded_analysis(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "sample.wav"
    path.touch()

    # Exactly four seconds at the application's analysis rate.
    audio = np.ones(
        analyse.SAMPLE_RATE * 4,
        dtype=np.float32,
    )

    class FakeLoader:
        def __init__(self, **kwargs):
            assert kwargs["filename"] == str(path.resolve())
            assert kwargs["sampleRate"] == analyse.SAMPLE_RATE

        def __call__(self):
            return audio

    class FakeRhythmExtractor:
        def __init__(self, **kwargs):
            assert kwargs["method"] == "multifeature"

        def __call__(self, music_audio):
            return (
                119.765,
                np.arange(12, dtype=np.float32),
                3.246,
                [],
                [],
            )

    monkeypatch.setattr(
        analyse.es,
        "MonoLoader",
        FakeLoader,
    )
    monkeypatch.setattr(
        analyse.es,
        "RhythmExtractor2013",
        FakeRhythmExtractor,
    )
    monkeypatch.setattr(
        analyse,
        "estimate_time_signature",
        lambda audio, beats: {
            "time_signature": "4/4",
            "time_signature_confidence": 0.314,
        },
    )

    result = analyse_bpm(path)

    assert result == {
        "duration_seconds": 4.0,
        "bpm": 119.77,
        "beat_confidence": 3.25,
        "time_signature": "4/4",
        "time_signature_confidence": 0.314,
    }





def test_analyse_bpm_analyses_complete_recording(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "sample.wav"
    path.touch()
    audio = np.ones(analyse.SAMPLE_RATE * 5, dtype=np.float32)

    class FakeLoader:
        def __init__(self, **kwargs):
            pass

        def __call__(self):
            return audio

    analysed = []

    class FakeRhythmExtractor:
        def __init__(self, **kwargs):
            pass

        def __call__(self, analysed_audio):
            analysed.append(analysed_audio)
            return (100.0, np.arange(12, dtype=np.float32), 2.0, [], [])

    monkeypatch.setattr(analyse.es, "MonoLoader", FakeLoader)
    monkeypatch.setattr(analyse.es, "RhythmExtractor2013", FakeRhythmExtractor)
    monkeypatch.setattr(
        analyse,
        "estimate_time_signature",
        lambda analysed_audio, beats: {
            "time_signature": "4/4",
            "time_signature_confidence": 0.5,
        },
    )

    result = analyse_bpm(path)

    assert len(analysed) == 1
    assert analysed[0] is audio
    assert result["duration_seconds"] == 5.0
