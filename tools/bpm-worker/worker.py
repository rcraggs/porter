"""Analyse BPM and integrated loudness for batches of local audio files."""

from contextlib import redirect_stdout
from functools import lru_cache
import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Callable

import numpy as np
import pyloudnorm as pyln
import soundfile as sf


END_TOLERANCE_SECONDS = 0.05


@lru_cache(maxsize=1)
def _get_beat_tracker():
    from beat_this.inference import Audio2Beats

    return Audio2Beats(checkpoint_path="final0", device="cpu", dbn=False)


def _ffmpeg_audio_metadata(path: Path) -> tuple[int, int]:
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=sample_rate,channels",
                "-of",
                "json",
                str(path),
            ],
            check=True,
            capture_output=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "FFmpeg and ffprobe are required to decode this audio file"
        ) from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode(errors="replace").strip()
        raise ValueError(f"FFmpeg could not inspect audio: {detail}") from exc

    payload = json.loads(result.stdout)
    streams = payload.get("streams")
    if not isinstance(streams, list) or len(streams) != 1:
        raise ValueError("Audio file has no decodable audio stream")
    stream = streams[0]
    sample_rate = int(stream["sample_rate"])
    channels = int(stream["channels"])
    if sample_rate <= 0 or channels <= 0:
        raise ValueError("Audio stream has invalid sample rate or channel count")
    return sample_rate, channels


def _read_audio(path: Path) -> tuple[np.ndarray, int]:
    """Decode once and retain mono or interleaved-channel shape."""
    try:
        audio, sample_rate = sf.read(
            str(path), dtype="float32", always_2d=True
        )
    except sf.LibsndfileError:
        sample_rate, channels = _ffmpeg_audio_metadata(path)
        try:
            decoded = subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-i",
                    str(path),
                    "-map",
                    "0:a:0",
                    "-f",
                    "f32le",
                    "pipe:1",
                ],
                check=True,
                capture_output=True,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("FFmpeg is required to decode this audio file") from exc
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.decode(errors="replace").strip()
            raise ValueError(f"FFmpeg could not decode audio: {detail}") from exc
        values = np.frombuffer(decoded.stdout, dtype="<f4")
        if values.size % channels:
            raise ValueError("FFmpeg returned incomplete audio frames")
        audio = values.astype(np.float32, copy=True).reshape(-1, channels)

    if audio.shape[1] == 1:
        return audio[:, 0], sample_rate
    return audio, sample_rate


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
    confidence = float(
        np.mean(np.abs(intervals - median_interval) <= 0.10 * median_interval)
    )
    if not math.isfinite(bpm) or bpm <= 0 or not math.isfinite(confidence):
        raise ValueError("BPM analysis returned a non-finite result")
    return bpm, confidence


def _run_bpm_analysis(
    audio: np.ndarray, sample_rate: int, tracker: Callable | None = None
) -> tuple[float, float]:
    import torch

    beat_audio = audio.mean(axis=1) if audio.ndim == 2 else audio
    model = tracker if tracker is not None else _get_beat_tracker()
    beats, _downbeats = model(torch.from_numpy(beat_audio), sample_rate)
    return _bpm_and_confidence(beats)


def _run_loudness_analysis(
    audio: np.ndarray,
    sample_rate: int,
    meter_factory: Callable[[int], object] = pyln.Meter,
) -> float:
    loudness = float(meter_factory(sample_rate).integrated_loudness(audio))
    if not math.isfinite(loudness):
        raise ValueError(
            "Integrated loudness is unavailable for silence or invalid material"
        )
    return loudness


def _extract_range(
    audio: np.ndarray,
    sample_rate: int,
    start_seconds: object,
    end_seconds: object,
) -> np.ndarray:
    duration = len(audio) / sample_rate
    start = 0.0 if start_seconds is None else start_seconds
    end = duration if end_seconds is None else end_seconds
    if (
        isinstance(start, bool)
        or isinstance(end, bool)
        or not isinstance(start, (int, float))
        or not isinstance(end, (int, float))
        or not math.isfinite(start)
        or not math.isfinite(end)
    ):
        raise ValueError("Analysis range boundaries must be finite numbers")
    if start < 0:
        raise ValueError("Analysis range start must not be negative")
    if start >= end:
        raise ValueError("Analysis range start must be before its end")
    if end > duration + END_TOLERANCE_SECONDS:
        raise ValueError(
            "Analysis range end exceeds the audio duration: "
            f"requested={end:.6f}, "
            f"decoded={duration:.6f}, "
            f"excess={end - duration:.6f}"
        )
    end = min(float(end), duration)

    start_frame = round(float(start) * sample_rate)
    end_frame = round(end * sample_rate)
    if start_frame < 0 or end_frame > len(audio) or start_frame >= end_frame:
        raise ValueError("Analysis range does not contain any audio frames")
    return audio[start_frame:end_frame]


def _error_text(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


def analyse_audio(
    item: dict,
    tracker: Callable | None = None,
    meter_factory: Callable[[int], object] = pyln.Meter,
) -> dict:
    path = Path(item["path"]).expanduser().resolve()
    result = {
        "path": str(path),
        "duration_seconds": None,
        "bpm": None,
        "beat_confidence": None,
        "bpm_analysis_error": None,
        "loudness_lufs": None,
        "loudness_analysis_error": None,
        # Backward-compatible name for callers reading the old BPM-only field.
        "analysis_error": None,
    }

    try:
        if not path.exists():
            raise FileNotFoundError(f"Audio file does not exist: {path}")
        if not path.is_file():
            raise ValueError(f"Audio path is not a file: {path}")
        audio, sample_rate = _read_audio(path)
        if not len(audio) or sample_rate <= 0:
            raise ValueError("Audio file contains no samples")
        result["duration_seconds"] = len(audio) / sample_rate
        segment = _extract_range(
            audio,
            sample_rate,
            item.get("start_seconds"),
            item.get("end_seconds"),
        )
    except Exception as exc:
        error = _error_text(exc)
        result["bpm_analysis_error"] = error
        result["loudness_analysis_error"] = error
        result["analysis_error"] = error
        return result

    try:
        bpm, confidence = _run_bpm_analysis(segment, sample_rate, tracker)
        result["bpm"] = round(bpm, 2)
        result["beat_confidence"] = round(confidence, 2)
    except Exception as exc:
        result["bpm_analysis_error"] = _error_text(exc)
        result["analysis_error"] = result["bpm_analysis_error"]

    try:
        result["loudness_lufs"] = round(
            _run_loudness_analysis(segment, sample_rate, meter_factory), 2
        )
    except Exception as exc:
        result["loudness_analysis_error"] = _error_text(exc)

    return result


def analyse_bpm(filename: str | Path) -> dict:
    """Retain the old helper while analysing the full file."""
    result = analyse_audio({"path": str(filename)})
    if result["bpm_analysis_error"] is not None:
        raise ValueError(result["bpm_analysis_error"])
    return {
        "duration_seconds": round(result["duration_seconds"], 2),
        "bpm": result["bpm"],
        "beat_confidence": result["beat_confidence"],
    }


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[dict], dict] = analyse_audio,
) -> list[dict]:
    """Analyse a batch while isolating file and analysis failures."""
    return [analyser(dict(item)) for item in files]


def _read_requests() -> list[dict]:
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Analyse local audio batches.")
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args()
    payload = sys.stdin.read()
    if payload.strip() and args.paths:
        raise ValueError("Use either JSON stdin or positional paths, not both")
    if payload.strip():
        requests = json.loads(payload)
    else:
        requests = [
            {"path": str(path.expanduser().resolve())} for path in args.paths
        ]
    if not isinstance(requests, list) or not all(
        isinstance(item, dict) and isinstance(item.get("path"), str)
        for item in requests
    ):
        raise ValueError("Worker input must be a JSON array of path records")
    return requests


def main() -> None:
    requests = _read_requests()
    with redirect_stdout(sys.stderr):
        results = analyse_bpm_batch(requests)
    print(json.dumps(results, allow_nan=False))


if __name__ == "__main__":
    main()
