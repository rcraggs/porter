from pathlib import Path

import numpy as np
import pytest

import app.analyse as analyse
from app.analyse import (
    _find_music_start,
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

def test_find_music_start_returns_zero_for_short_audio():
    audio = np.ones(
        analyse.FRAME_SIZE - 1,
        dtype=np.float32,
    )

    assert _find_music_start(audio) == 0


def test_find_music_start_returns_zero_for_sustained_audio_from_start():
    audio = np.ones(
        analyse.SAMPLE_RATE * 3,
        dtype=np.float32,
    )

    assert _find_music_start(audio) == 0


def test_find_music_start_detects_sustained_audio_after_silence():
    silence = np.zeros(
        analyse.SAMPLE_RATE,
        dtype=np.float32,
    )
    music = np.ones(
        analyse.SAMPLE_RATE * 3,
        dtype=np.float32,
    )
    audio = np.concatenate([silence, music])

    start = _find_music_start(audio)

    assert start > 0
    assert start <= analyse.SAMPLE_RATE + analyse.HOP_SIZE


def test_find_music_start_falls_back_to_zero_without_sustained_activity():
    audio = np.zeros(
        analyse.SAMPLE_RATE * 3,
        dtype=np.float32,
    )

    # Short isolated activity is deliberately insufficient.
    audio[
        analyse.SAMPLE_RATE:
        analyse.SAMPLE_RATE + analyse.FRAME_SIZE
    ] = 1.0

    assert _find_music_start(audio) == 0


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
        "_find_music_start",
        lambda audio: 0,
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
        "music_start_seconds": 0.0,
        "bpm": 119.77,
        "beat_confidence": 3.25,
        "time_signature": "4/4",
        "time_signature_confidence": 0.314,
    }


def test_analyse_bpm_analyses_from_detected_music_start(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "sample.wav"
    path.touch()

    audio = np.ones(
        analyse.SAMPLE_RATE * 5,
        dtype=np.float32,
    )
    music_start = analyse.SAMPLE_RATE

    class FakeLoader:
        def __init__(self, **kwargs):
            pass

        def __call__(self):
            return audio

    analysed_lengths = []

    class FakeRhythmExtractor:
        def __init__(self, **kwargs):
            pass

        def __call__(self, music_audio):
            analysed_lengths.append(len(music_audio))
            return (
                100.0,
                np.arange(12, dtype=np.float32),
                2.0,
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
        "_find_music_start",
        lambda audio: music_start,
    )
    monkeypatch.setattr(
        analyse,
        "estimate_time_signature",
        lambda audio, beats: {
            "time_signature": "4/4",
            "time_signature_confidence": 0.5,
        },
    )

    result = analyse_bpm(path)

    assert analysed_lengths == [
        len(audio) - music_start,
    ]
    assert result["music_start_seconds"] == 1.0


def test_analyse_bpm_falls_back_when_music_section_is_too_short(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "sample.wav"
    path.touch()

    audio = np.ones(
        analyse.SAMPLE_RATE * 3,
        dtype=np.float32,
    )

    # Leaves only one second, triggering the complete-recording fallback.
    detected_start = analyse.SAMPLE_RATE * 2

    class FakeLoader:
        def __init__(self, **kwargs):
            pass

        def __call__(self):
            return audio

    analysed_lengths = []

    class FakeRhythmExtractor:
        def __init__(self, **kwargs):
            pass

        def __call__(self, music_audio):
            analysed_lengths.append(len(music_audio))
            return (
                90.0,
                np.arange(12, dtype=np.float32),
                1.5,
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
        "_find_music_start",
        lambda audio: detected_start,
    )
    monkeypatch.setattr(
        analyse,
        "estimate_time_signature",
        lambda audio, beats: {
            "time_signature": "unknown",
            "time_signature_confidence": 0.0,
        },
    )

    result = analyse_bpm(path)

    assert analysed_lengths == [len(audio)]
    assert result["music_start_seconds"] == 0.0