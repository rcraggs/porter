"""Beat This! analysis tests. No model download is needed."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest

import app.analyse as analyse


def test_analyses_full_recording_and_returns_only_tempo_metadata(tmp_path, monkeypatch):
    path = tmp_path / "sample.wav"
    path.touch()
    audio = np.zeros(4000, dtype=np.float32)
    monkeypatch.setattr(analyse, "_read_audio", lambda path: (audio, 1000))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(from_numpy=lambda data: data))

    def track(data, rate):
        assert data is audio
        assert rate == 1000
        return np.array([0, 0.501, 1.002, 2.002]), np.array([0, 2.002])

    monkeypatch.setattr(analyse, "_get_beat_tracker", lambda: track)
    assert analyse.analyse_bpm(path) == {
        "duration_seconds": 4.0, "bpm": 119.76, "beat_confidence": 0.67,
    }


def test_stereo_wav_is_decoded_to_mono(tmp_path):
    path = tmp_path / "sample.wav"
    analyse.sf.write(path, np.zeros((8000, 2), dtype=np.float32), 8000)
    audio, rate = analyse._read_audio(path)
    assert audio.shape == (8000,)
    assert rate == 8000


def test_rejects_missing_file_and_directory(tmp_path):
    with pytest.raises(FileNotFoundError, match="Audio file does not exist"):
        analyse.analyse_bpm(tmp_path / "missing.wav")
    with pytest.raises(ValueError, match="Audio path is not a file"):
        analyse.analyse_bpm(tmp_path)


def test_rejects_empty_decoded_audio(tmp_path, monkeypatch):
    path = tmp_path / "empty.wav"
    path.touch()
    monkeypatch.setattr(analyse, "_read_audio", lambda path: (np.array([]), 1000))
    with pytest.raises(ValueError, match="Audio file contains no samples"):
        analyse.analyse_bpm(path)


@pytest.mark.parametrize("beats, message", [([0], "Insufficient beats"), ([1, 1], "Invalid inter-beat")])
def test_rejects_unusable_beat_intervals(beats, message):
    with pytest.raises(ValueError, match=message):
        analyse._bpm_and_confidence(np.array(beats))


def test_batch_isolates_errors_and_does_not_infer_or_erase_meter():
    files = [{"path": "bad.wav"}, {"path": "new.wav"},
             {"path": "labelled.wav", "time_signature": "6/8"}]

    def track(path):
        if path == "bad.wav":
            raise RuntimeError("cannot decode")
        return {"bpm": 120.0, "beat_confidence": 0.8, "duration_seconds": 4.0,
                "time_signature": "4/4"}

    bad, new, labelled = analyse.analyse_bpm_batch(files, analyser=track)
    assert bad == {"path": "bad.wav", "duration_seconds": None, "bpm": None,
                   "beat_confidence": None, "analysis_error": "RuntimeError: cannot decode"}
    assert new == {"path": "new.wav", "duration_seconds": 4.0, "bpm": 120.0,
                   "beat_confidence": 0.8, "analysis_error": None}
    assert labelled == {**new, "path": "labelled.wav", "time_signature": "6/8"}
    assert all("bpm" not in item for item in files)
