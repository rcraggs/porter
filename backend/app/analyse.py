"""Audio analysis functions."""

from pathlib import Path
from typing import Callable

import essentia.standard as es
import numpy as np


SAMPLE_RATE = 44100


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

    rhythm = es.RhythmExtractor2013(
        method="multifeature",
    )

    (
        bpm,
        beats,
        confidence,
        _estimates,
        _intervals,
    ) = rhythm(audio)

    meter = estimate_time_signature(
        audio,
        beats,
    )

    return {
        "duration_seconds": round(
            float(duration_seconds),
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
            enriched["bpm"] = None
            enriched["beat_confidence"] = None
            enriched["time_signature"] = None
            enriched["time_signature_confidence"] = None

            enriched["analysis_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

        results.append(enriched)

    return results