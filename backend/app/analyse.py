"""Audio analysis functions."""

from pathlib import Path
from typing import Callable

import essentia.standard as es
import numpy as np


SAMPLE_RATE = 44100

# Parameters for detecting where sustained, louder audio begins.
FRAME_SIZE = 2048
HOP_SIZE = 1024
ACTIVE_THRESHOLD_DB = 12.0
MIN_ACTIVE_SECONDS = 2.0


def _find_music_start(audio: np.ndarray) -> int:
    """Estimate where the main musical section begins.

    This is intended to reduce the effect of quiet speech, count-ins,
    silence, and other low-level material before the music starts.

    Returns the sample index at which BPM analysis should begin.
    Falls back to the beginning if no convincing start can be found.
    """
    if len(audio) < FRAME_SIZE:
        return 0

    rms_values = []
    positions = []

    for start in range(0, len(audio) - FRAME_SIZE + 1, HOP_SIZE):
        frame = audio[start:start + FRAME_SIZE]

        rms = float(np.sqrt(np.mean(np.square(frame))))

        rms_values.append(rms)
        positions.append(start)

    if not rms_values:
        return 0

    rms_values = np.asarray(rms_values)

    # Convert to dB while avoiding log(0).
    rms_db = 20.0 * np.log10(np.maximum(rms_values, 1e-12))

    # Use the louder parts of the recording to estimate the normal
    # musical level. This avoids a quiet spoken introduction setting
    # the threshold.
    reference_db = float(np.percentile(rms_db, 90))
    threshold_db = reference_db - ACTIVE_THRESHOLD_DB

    required_frames = max(
        1,
        int(MIN_ACTIVE_SECONDS * SAMPLE_RATE / HOP_SIZE),
    )

    active = rms_db >= threshold_db

    consecutive = 0

    for i, is_active in enumerate(active):
        if is_active:
            consecutive += 1

            if consecutive >= required_frames:
                first_frame = i - consecutive + 1
                return positions[first_frame]
        else:
            consecutive = 0

    return 0


def analyse_bpm(filename: str | Path) -> dict:
    """Extract duration, BPM and beat confidence from one audio file."""

    path = Path(filename).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {path}")

    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")

    audio = es.MonoLoader(
        filename=str(path),
        sampleRate=SAMPLE_RATE,
    )()

    duration_seconds = len(audio) / SAMPLE_RATE

    if len(audio) == 0:
        raise ValueError("Audio file contains no samples")

    music_start_sample = _find_music_start(audio)

    music_audio = audio[music_start_sample:]

    # Avoid attempting rhythm extraction on an extremely short remainder.
    if len(music_audio) < SAMPLE_RATE * 2:
        music_audio = audio
        music_start_sample = 0

    rhythm = es.RhythmExtractor2013(
        method="multifeature",
    )

    bpm, _beats, confidence, _estimates, _intervals = rhythm(
        music_audio
    )

    music_start_seconds = music_start_sample / SAMPLE_RATE

    return {
        "duration_seconds": round(float(duration_seconds), 2),
        "music_start_seconds": round(float(music_start_seconds), 2),
        "bpm": round(float(bpm), 2),
        "beat_confidence": round(float(confidence), 2),
    }


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[str | Path], dict] = analyse_bpm,
) -> list[dict]:
    """Add audio-analysis results to a batch of sample records.

    The input dictionaries are not modified.

    Individual file failures do not stop processing of the batch.
    """

    results = []

    for item in files:
        enriched = dict(item)

        try:
            analysis = analyser(item["path"])

            enriched["duration_seconds"] = analysis.get(
                "duration_seconds"
            )

            enriched["music_start_seconds"] = analysis.get(
                "music_start_seconds"
            )

            enriched["bpm"] = analysis["bpm"]

            enriched["beat_confidence"] = analysis[
                "beat_confidence"
            ]

            enriched["analysis_error"] = None

        except Exception as exc:
            enriched["duration_seconds"] = None
            enriched["music_start_seconds"] = None
            enriched["bpm"] = None
            enriched["beat_confidence"] = None

            enriched["analysis_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

        results.append(enriched)

    return results