from pathlib import Path

import numpy as np
import pytest

from app.analyse import (
    SAMPLE_RATE,
    _find_music_start,
    analyse_bpm_batch,
)


def test_find_music_start_detects_quiet_intro():
    """A quiet introduction followed by sustained louder audio is skipped."""

    quiet = np.full(
        SAMPLE_RATE * 3,
        0.001,
        dtype=np.float32,
    )

    music = np.full(
        SAMPLE_RATE * 5,
        0.1,
        dtype=np.float32,
    )

    audio = np.concatenate([quiet, music])

    start = _find_music_start(audio)

    start_seconds = start / SAMPLE_RATE

    assert 2.5 <= start_seconds <= 3.5


def test_find_music_start_returns_zero_for_music_from_start():
    """Audio that is consistently active should be analysed from the start."""

    audio = np.full(
        SAMPLE_RATE * 5,
        0.1,
        dtype=np.float32,
    )

    start = _find_music_start(audio)

    assert start == 0


def test_find_music_start_handles_short_audio():
    """Very short audio should safely fall back to the beginning."""

    audio = np.zeros(1000, dtype=np.float32)

    start = _find_music_start(audio)

    assert start == 0


def test_batch_adds_analysis_results():
    """Successful analysis results are added without modifying the input."""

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
            "analysis_error": None,
        }
    ]

    # Original input must remain unchanged.
    assert "bpm" not in files[0]
    assert "duration_seconds" not in files[0]


def test_batch_continues_after_failure():
    """One bad file should not prevent later files being analysed."""

    files = [
        {"path": "/music/bad.wav"},
        {"path": "/music/good.wav"},
    ]

    def fake_analyser(filename: str | Path) -> dict:
        if str(filename) == "/music/bad.wav":
            raise RuntimeError("cannot decode")

        return {
            "duration_seconds": 60.0,
            "music_start_seconds": 0.0,
            "bpm": 111.0,
            "beat_confidence": 4.0,
        }

    result = analyse_bpm_batch(
        files,
        analyser=fake_analyser,
    )

    assert result[0]["duration_seconds"] is None
    assert result[0]["music_start_seconds"] is None
    assert result[0]["bpm"] is None
    assert result[0]["beat_confidence"] is None
    assert result[0]["analysis_error"] == (
        "RuntimeError: cannot decode"
    )

    assert result[1]["duration_seconds"] == 60.0
    assert result[1]["music_start_seconds"] == 0.0
    assert result[1]["bpm"] == 111.0
    assert result[1]["beat_confidence"] == 4.0
    assert result[1]["analysis_error"] is None