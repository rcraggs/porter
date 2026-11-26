from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.analyse import SAMPLE_RATE, analyse_bpm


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
