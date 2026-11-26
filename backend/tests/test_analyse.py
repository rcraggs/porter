from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.analyse import SAMPLE_RATE, analyse_bpm, analyse_bpm_batch


def test_analyse_bpm_returns_bpm_and_confidence(tmp_path: Path):
    audio_file = tmp_path / "sample.mp3"
    audio_file.touch()

    fake_audio = np.zeros(SAMPLE_RATE, dtype=np.float32)

    with (
        patch("app.analyse.es.MonoLoader") as mono_loader,
        patch("app.analyse.es.RhythmExtractor2013") as rhythm_extractor,
    ):
        mono_loader.return_value.return_value = fake_audio

        rhythm = MagicMock()
        rhythm.return_value = (
            111.414,
            np.array([0.5, 1.0]),
            1.427,
            np.array([]),
            np.array([]),
        )
        rhythm_extractor.return_value = rhythm

        result = analyse_bpm(audio_file)

    assert result == {
        "bpm": 111.41,
        "beat_confidence": 1.43,
    }

    mono_loader.assert_called_once_with(
        filename=str(audio_file.resolve()),
        sampleRate=44100,
    )
    rhythm_extractor.assert_called_once_with(method="multifeature")
    rhythm.assert_called_once_with(fake_audio)


def test_analyse_bpm_rejects_missing_file(tmp_path: Path):
    missing = tmp_path / "missing.mp3"

    with pytest.raises(FileNotFoundError):
        analyse_bpm(missing)


def test_analyse_bpm_rejects_directory(tmp_path: Path):
    with pytest.raises(ValueError):
        analyse_bpm(tmp_path)


def test_analyse_bpm_batch_adds_results_to_each_sample():
    files = [
        {"filename": "one.mp3", "path": "/fake/one.mp3", "session_id": "S001"},
        {"filename": "two.mp3", "path": "/fake/two.mp3", "session_id": "S001"},
    ]

    def fake_analyser(path):
        if str(path).endswith("one.mp3"):
            return {"bpm": 111.41, "beat_confidence": 1.43}
        return {"bpm": 92.5, "beat_confidence": 2.1}

    result = analyse_bpm_batch(files, analyser=fake_analyser)

    assert result[0]["bpm"] == 111.41
    assert result[0]["beat_confidence"] == 1.43
    assert result[0]["analysis_error"] is None
    assert result[1]["bpm"] == 92.5
    assert result[1]["beat_confidence"] == 2.1
    assert result[1]["analysis_error"] is None


def test_analyse_bpm_batch_continues_after_failure():
    files = [
        {"filename": "bad.mp3", "path": "/fake/bad.mp3"},
        {"filename": "good.mp3", "path": "/fake/good.mp3"},
    ]

    def fake_analyser(path):
        if str(path).endswith("bad.mp3"):
            raise RuntimeError("could not decode audio")
        return {"bpm": 120.0, "beat_confidence": 3.0}

    result = analyse_bpm_batch(files, analyser=fake_analyser)

    assert result[0]["bpm"] is None
    assert result[0]["beat_confidence"] is None
    assert result[0]["analysis_error"] == "RuntimeError: could not decode audio"

    assert result[1]["bpm"] == 120.0
    assert result[1]["beat_confidence"] == 3.0
    assert result[1]["analysis_error"] is None


def test_analyse_bpm_batch_does_not_modify_input():
    files = [{"filename": "one.mp3", "path": "/fake/one.mp3"}]

    analyse_bpm_batch(
        files,
        analyser=lambda _path: {"bpm": 100.0, "beat_confidence": 1.0},
    )

    assert "bpm" not in files[0]
    assert "beat_confidence" not in files[0]
    assert "analysis_error" not in files[0]


def test_analyse_bpm_batch_handles_empty_batch():
    assert analyse_bpm_batch([]) == []
