"""Estimate tempo from Beat This! beat timestamps, without estimating meter."""

from functools import lru_cache
from pathlib import Path
import subprocess
from typing import Callable

import numpy as np
import soundfile as sf


@lru_cache(maxsize=1)
def _get_beat_tracker():
    from beat_this.inference import Audio2Beats

    return Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)


def _read_audio(path: Path) -> tuple[np.ndarray, int]:
    """Decode once; use FFmpeg for files libsndfile cannot read, such as AAC."""
    try:
        audio, sample_rate = sf.read(str(path), dtype="float32", always_2d=True)
    except sf.LibsndfileError:
        sample_rate = 22050
        try:
            decoded = subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
                 "-map", "0:a:0", "-ac", "1", "-ar", str(sample_rate),
                 "-f", "f32le", "pipe:1"],
                check=True, capture_output=True,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("FFmpeg is required to decode this audio file") from exc
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.decode(errors="replace").strip()
            raise ValueError(f"FFmpeg could not decode audio: {detail}") from exc
        return np.frombuffer(decoded.stdout, dtype="<f4").astype(np.float32, copy=True), sample_rate
    return audio.mean(axis=1, dtype=np.float32), sample_rate


def _bpm_and_confidence(beats: np.ndarray) -> tuple[float, float]:
    beats = np.asarray(beats, dtype=float).ravel()
    beats = np.sort(beats[np.isfinite(beats)])
    if len(beats) < 2:
        raise ValueError("Insufficient beats detected to estimate BPM")
    intervals = np.diff(beats)
    intervals = intervals[np.isfinite(intervals) & (intervals > 0)]
    if not len(intervals):
        raise ValueError("Invalid inter-beat intervals")
    median_interval = float(np.median(intervals))
    bpm = 60.0 / median_interval
    confidence = float(np.mean(np.abs(intervals - median_interval) <= 0.10 * median_interval))
    return bpm, confidence


def analyse_bpm(filename: str | Path) -> dict:
    path = Path(filename).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")
    audio, sample_rate = _read_audio(path)
    if not len(audio) or sample_rate <= 0:
        raise ValueError("Audio file contains no samples")
    import torch

    beats, _downbeats = _get_beat_tracker()(torch.from_numpy(audio), sample_rate)
    bpm, confidence = _bpm_and_confidence(beats)
    return {
        "duration_seconds": round(len(audio) / sample_rate, 2),
        "bpm": round(bpm, 2),
        "beat_confidence": round(confidence, 2),
    }


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[str | Path], dict] = analyse_bpm,
) -> list[dict]:
    """Enrich copies of the input records, isolating per-file failures."""
    results = []
    for item in files:
        enriched = dict(item)
        try:
            analysis = analyser(item["path"])
            enriched.update(
                duration_seconds=analysis.get("duration_seconds"),
                bpm=analysis["bpm"],
                beat_confidence=analysis["beat_confidence"],
                analysis_error=None,
            )
        except Exception as exc:
            enriched.update(
                duration_seconds=None,
                bpm=None,
                beat_confidence=None,
                analysis_error=f"{type(exc).__name__}: {exc}",
            )
        results.append(enriched)
    return results


def main() -> None:
    import argparse
    from contextlib import redirect_stdout
    import json
    import sys

    parser = argparse.ArgumentParser(description="Estimate BPM for local audio files.")
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()

    files = [{"path": str(path.expanduser().resolve())} for path in args.paths]
    with redirect_stdout(sys.stderr):
        _get_beat_tracker()
        results = analyse_bpm_batch(files)

    print(json.dumps(results, allow_nan=False))


if __name__ == "__main__":
    main()