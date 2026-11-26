"""Audio analysis functions."""

from pathlib import Path
from typing import Callable

import essentia.standard as es
import numpy as np


SAMPLE_RATE = 44100

# Parameters used to estimate where sustained music begins.
FRAME_SIZE = 2048
HOP_SIZE = 1024
ACTIVE_THRESHOLD_DB = 12.0
MIN_ACTIVE_SECONDS = 2.0


def _find_music_start(audio: np.ndarray) -> int:
    """Estimate where the main musical section begins.

    Attempts to exclude silence, quiet talking, count-ins,
    and similar low-level introductory material.

    Returns the sample index at which analysis should begin.
    Falls back to zero if no convincing start is found.
    """

    if len(audio) < FRAME_SIZE:
        return 0

    rms_values = []
    positions = []

    for start in range(
        0,
        len(audio) - FRAME_SIZE + 1,
        HOP_SIZE,
    ):
        frame = audio[start:start + FRAME_SIZE]

        rms = float(
            np.sqrt(
                np.mean(
                    np.square(frame)
                )
            )
        )

        rms_values.append(rms)
        positions.append(start)

    if not rms_values:
        return 0

    rms_values = np.asarray(rms_values)

    rms_db = 20.0 * np.log10(
        np.maximum(rms_values, 1e-12)
    )

    reference_db = float(
        np.percentile(rms_db, 90)
    )

    threshold_db = (
        reference_db - ACTIVE_THRESHOLD_DB
    )

    required_frames = max(
        1,
        int(
            MIN_ACTIVE_SECONDS
            * SAMPLE_RATE
            / HOP_SIZE
        ),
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


def estimate_time_signature(
    audio: np.ndarray,
    beats: np.ndarray,
) -> dict:
    """Experimentally distinguish 3/4 from 4/4.

    Weak evidence is deliberately reported as "unknown".
    """

    if len(beats) < 12:
        return {
            "time_signature": "unknown",
            "time_signature_confidence": 0.0,
        }

    onset = es.OnsetDetection(
        method="complex",
    )

    window = es.Windowing(
        type="hann",
    )

    onset_values = []
    onset_times = []

    for frame_number, frame in enumerate(
        es.FrameGenerator(
            audio,
            frameSize=FRAME_SIZE,
            hopSize=HOP_SIZE,
            startFromZero=True,
        )
    ):
        windowed = window(frame)

        fft = np.fft.rfft(windowed)

        magnitude = np.abs(fft).astype(
            np.float32
        )

        phase = np.angle(fft).astype(
            np.float32
        )

        value = onset(
            magnitude,
            phase,
        )

        onset_values.append(
            float(value)
        )

        onset_times.append(
            frame_number
            * HOP_SIZE
            / SAMPLE_RATE
        )

    if not onset_values:
        return {
            "time_signature": "unknown",
            "time_signature_confidence": 0.0,
        }

    onset_values = np.asarray(
        onset_values
    )

    onset_times = np.asarray(
        onset_times
    )

    beat_strengths = []

    for beat in beats:
        index = np.argmin(
            np.abs(
                onset_times - beat
            )
        )

        beat_strengths.append(
            onset_values[index]
        )

    beat_strengths = np.asarray(
        beat_strengths
    )

    def periodic_score(
        period: int,
    ) -> float:
        """Measure repeating accents every N beats."""

        scores = []

        for offset in range(period):
            group = beat_strengths[
                offset::period
            ]

            if len(group) >= 3:
                scores.append(
                    float(
                        np.mean(group)
                    )
                )

        if not scores:
            return 0.0

        strongest = max(scores)

        average = float(
            np.mean(scores)
        )

        if average <= 0:
            return 0.0

        return strongest / average

    score_3 = periodic_score(3)
    score_4 = periodic_score(4)

    if score_3 > score_4:
        signature = "3/4"
        winning_score = score_3
        losing_score = score_4
    else:
        signature = "4/4"
        winning_score = score_4
        losing_score = score_3

    difference = (
        winning_score - losing_score
    )

    confidence = max(
        0.0,
        min(1.0, difference),
    )

    if confidence < 0.15:
        signature = "unknown"

    return {
        "time_signature": signature,
        "time_signature_confidence": round(
            confidence,
            2,
        ),
    }



def analyse_bpm(
    filename: str | Path,
) -> dict:
    """Analyse duration, musical start, BPM, meter"""

    path = (
        Path(filename)
        .expanduser()
        .resolve()
    )

    if not path.exists():
        raise FileNotFoundError(
            f"Audio file does not exist: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Audio path is not a file: {path}"
        )

    audio = es.MonoLoader(
        filename=str(path),
        sampleRate=SAMPLE_RATE,
    )()

    if len(audio) == 0:
        raise ValueError(
            "Audio file contains no samples"
        )

    duration_seconds = (
        len(audio) / SAMPLE_RATE
    )

    music_start_sample = (
        _find_music_start(audio)
    )

    music_audio = audio[
        music_start_sample:
    ]

    # Fall back to the complete recording if detecting the music
    # start leaves too little material for useful analysis.
    if len(music_audio) < SAMPLE_RATE * 2:
        music_audio = audio
        music_start_sample = 0

    rhythm = es.RhythmExtractor2013(
        method="multifeature",
    )

    (
        bpm,
        beats,
        confidence,
        _estimates,
        _intervals,
    ) = rhythm(music_audio)

    meter = estimate_time_signature(
        music_audio,
        beats,
    )

    music_start_seconds = (
        music_start_sample
        / SAMPLE_RATE
    )

    return {
        "duration_seconds": round(
            float(duration_seconds),
            2,
        ),
        "music_start_seconds": round(
            float(music_start_seconds),
            2,
        ),
        "bpm": round(
            float(bpm),
            2,
        ),
        "beat_confidence": round(
            float(confidence),
            2,
        ),
        "time_signature": meter[
            "time_signature"
        ],
        "time_signature_confidence": meter[
            "time_signature_confidence"
        ],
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
            analysis = analyser(
                item["path"]
            )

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

            enriched["time_signature"] = analysis.get(
                "time_signature"
            )

            enriched["time_signature_confidence"] = analysis.get(
                "time_signature_confidence"
            )

            enriched["analysis_error"] = None

        except Exception as exc:
            enriched["duration_seconds"] = None
            enriched["music_start_seconds"] = None
            enriched["bpm"] = None
            enriched["beat_confidence"] = None
            enriched["time_signature"] = None
            enriched["time_signature_confidence"] = None

            enriched["analysis_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

        results.append(enriched)

    return results