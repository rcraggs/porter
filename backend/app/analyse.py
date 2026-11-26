"""Audio analysis functions."""

from pathlib import Path
from typing import Callable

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


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[str | Path], dict] = analyse_bpm,
) -> list[dict]:
    """Add BPM results to each sample, continuing if an individual file fails.

    The input dictionaries are not modified. Successful samples receive
    ``bpm``, ``beat_confidence`` and ``analysis_error=None``. Failed samples
    receive ``bpm=None``, ``beat_confidence=None`` and a short error string.
    """
    results = []

    for item in files:
        enriched = dict(item)

        try:
            analysis = analyser(item["path"])
            enriched["bpm"] = analysis["bpm"]
            enriched["beat_confidence"] = analysis["beat_confidence"]
            enriched["analysis_error"] = None
        except Exception as exc:
            enriched["bpm"] = None
            enriched["beat_confidence"] = None
            enriched["analysis_error"] = f"{type(exc).__name__}: {exc}"

        results.append(enriched)

    return results
