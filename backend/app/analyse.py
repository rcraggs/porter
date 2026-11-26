"""Audio analysis functions."""

from pathlib import Path

import essentia.standard as es

SAMPLE_RATE = 44100


def analyse_bpm(filename: str | Path) -> dict:
    """Extract BPM and Essentia beat confidence from one audio file."""
    path = Path(filename).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")

    audio = es.MonoLoader(
        filename=str(path),
        sampleRate=SAMPLE_RATE,
    )()

    rhythm = es.RhythmExtractor2013(method="multifeature")
    bpm, _beats, confidence, _estimates, _intervals = rhythm(audio)

    return {
        "bpm": round(float(bpm), 2),
        "beat_confidence": round(float(confidence), 2),
    }
