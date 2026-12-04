"""Run audio analysis in the checkout's isolated Beat This! environment."""

from collections.abc import Callable
import json
from math import isfinite
from pathlib import Path
import subprocess

_WORKER_DIR = Path(__file__).resolve().parents[2] / "tools" / "bpm-worker"
_RESPONSE_FIELDS = (
    "duration_seconds",
    "bpm",
    "beat_confidence",
    "bpm_analysis_error",
    "loudness_lufs",
    "loudness_analysis_error",
)


class BPMWorkerError(RuntimeError):
    """The worker is unavailable or its batch response cannot be trusted."""


def _valid_error(value: object, field: str) -> None:
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise BPMWorkerError(f"BPM worker returned an invalid {field}")


def _valid_number(
    value: object,
    field: str,
    *,
    minimum_exclusive: bool = False,
) -> None:
    if type(value) not in (int, float):
        raise BPMWorkerError(f"BPM worker returned an invalid {field}")
    try:
        finite = isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise BPMWorkerError(f"BPM worker returned a non-finite {field}")
    if minimum_exclusive and value <= 0:
        raise BPMWorkerError(f"BPM worker returned an invalid {field}")


def _metadata(row: object, path: str) -> dict:
    if not isinstance(row, dict) or row.get("path") != path:
        raise BPMWorkerError("BPM worker returned a result for the wrong path")
    if any(field not in row for field in _RESPONSE_FIELDS):
        raise BPMWorkerError("BPM worker response is missing analysis fields")

    duration = row["duration_seconds"]
    bpm_error = row["bpm_analysis_error"]
    loudness_error = row["loudness_analysis_error"]
    _valid_error(bpm_error, "bpm_analysis_error")
    _valid_error(loudness_error, "loudness_analysis_error")

    if duration is not None:
        _valid_number(duration, "duration_seconds", minimum_exclusive=True)
    elif bpm_error is None or loudness_error is None:
        raise BPMWorkerError(
            "BPM worker omitted duration without reporting both failures"
        )

    if row["bpm"] is None:
        if bpm_error is None:
            raise BPMWorkerError("BPM worker omitted BPM without an error")
    else:
        if bpm_error is not None:
            raise BPMWorkerError("BPM worker returned BPM and an error together")
        _valid_number(row["bpm"], "bpm", minimum_exclusive=True)
        if row["beat_confidence"] is None:
            raise BPMWorkerError("BPM worker omitted beat confidence")
        _valid_number(row["beat_confidence"], "beat_confidence")
        if not 0 <= row["beat_confidence"] <= 1:
            raise BPMWorkerError("BPM worker returned an invalid beat_confidence")

    if row["beat_confidence"] is not None and row["bpm"] is None:
        raise BPMWorkerError("BPM worker returned beat confidence without BPM")

    if row["loudness_lufs"] is None:
        if loudness_error is None:
            raise BPMWorkerError("BPM worker omitted loudness without an error")
    else:
        if loudness_error is not None:
            raise BPMWorkerError("BPM worker returned loudness and an error together")
        _valid_number(row["loudness_lufs"], "loudness_lufs")

    return {
        **{field: row[field] for field in _RESPONSE_FIELDS},
        "analysis_error": row.get("analysis_error", bpm_error),
    }


def _request(item: dict) -> dict:
    request = {"path": str(Path(item["path"]).expanduser().resolve())}
    for field in ("start_seconds", "end_seconds"):
        if field in item:
            request[field] = item[field]
    return request


def _run_worker(files: list[dict]) -> list[dict]:
    interpreter = _WORKER_DIR / ".venv" / "bin" / "python"
    entrypoint = _WORKER_DIR / "worker.py"
    if not interpreter.is_file() or not entrypoint.is_file():
        raise BPMWorkerError(
            f"BPM worker not installed at {_WORKER_DIR}; "
            "run uv sync --locked there"
        )
    requests = [_request(item) for item in files]
    timeout = max(120, 60 * len(requests))
    try:
        payload = json.dumps(requests, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise BPMWorkerError(
            "BPM worker request contains invalid JSON values"
        ) from exc
    try:
        result = subprocess.run(
            [str(interpreter), "-E", "-s", str(entrypoint)],
            cwd=_WORKER_DIR,
            input=payload,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BPMWorkerError(
            f"BPM worker timed out after {timeout} seconds"
        ) from exc
    except OSError as exc:
        raise BPMWorkerError(f"Could not start BPM worker: {exc}") from exc
    if result.returncode:
        detail = result.stderr.strip()[-2000:] or "no error output"
        raise BPMWorkerError(
            f"BPM worker exited with code {result.returncode}: {detail}"
        )
    try:
        rows = json.loads(result.stdout)
    except (ValueError, RecursionError) as exc:
        raise BPMWorkerError("BPM worker did not return valid JSON") from exc
    if not isinstance(rows, list) or len(rows) != len(requests):
        raise BPMWorkerError("BPM worker returned the wrong number of results")
    return [
        _metadata(row, request["path"])
        for row, request in zip(rows, requests, strict=True)
    ]


def analyse_bpm(filename: str | Path) -> dict:
    """Retain the public single-file BPM API."""
    path = Path(filename).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")
    result = _run_worker([{"path": str(path)}])[0]
    if result["bpm_analysis_error"] is not None:
        raise ValueError(result["bpm_analysis_error"])
    return {
        "duration_seconds": round(result["duration_seconds"], 2),
        "bpm": result["bpm"],
        "beat_confidence": result["beat_confidence"],
    }


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[str | Path], dict] | None = None,
) -> list[dict]:
    """Copy and enrich records; launch one worker process per batch."""
    if not files:
        return []
    if analyser is None or analyser is analyse_bpm:
        results = _run_worker(files)
    else:
        results = []
        for item in files:
            try:
                analysis = analyser(item["path"])
                result = {
                    "duration_seconds": analysis.get("duration_seconds"),
                    "bpm": analysis["bpm"],
                    "beat_confidence": analysis["beat_confidence"],
                    "bpm_analysis_error": None,
                    "loudness_lufs": analysis.get("loudness_lufs"),
                    "loudness_analysis_error": (
                        None
                        if analysis.get("loudness_lufs") is not None
                        else "Loudness analysis not provided by injected analyser"
                    ),
                    "analysis_error": None,
                }
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                result = {
                    "duration_seconds": None,
                    "bpm": None,
                    "beat_confidence": None,
                    "bpm_analysis_error": error,
                    "loudness_lufs": None,
                    "loudness_analysis_error": error,
                    "analysis_error": error,
                }
            results.append(result)
    return [
        {**item, **result}
        for item, result in zip(files, results, strict=True)
    ]
