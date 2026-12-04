"""Run BPM analysis in the checkout's separate Beat This! environment."""

from collections.abc import Callable
import json
from math import isfinite
from pathlib import Path
import subprocess

_WORKER_DIR = Path(__file__).resolve().parents[2] / "tools" / "bpm-worker"
_FIELDS = ("duration_seconds", "bpm", "beat_confidence")


class BPMWorkerError(RuntimeError):
    """The worker is unavailable or its batch response cannot be trusted."""


def _metadata(row, path: str) -> dict:
    if not isinstance(row, dict) or row.get("path") != path:
        raise BPMWorkerError("BPM worker returned a result for the wrong path")
    keys = (*_FIELDS, "analysis_error")
    if any(key not in row for key in keys):
        raise BPMWorkerError("BPM worker response is missing analysis fields")
    error = row["analysis_error"]
    if error is not None and (not isinstance(error, str) or not error.strip()):
        raise BPMWorkerError("BPM worker returned an invalid analysis_error")
    for key in _FIELDS:
        value = row[key]
        if value is None and error is not None:
            continue
        if type(value) not in (int, float):
            raise BPMWorkerError(f"BPM worker returned an invalid {key}")
        try:
            finite = isfinite(value)
        except OverflowError:
            finite = False
        if not finite or (not 0 <= value <= 1 if key == "beat_confidence" else value <= 0):
            raise BPMWorkerError(f"BPM worker returned an invalid {key}")
    return {key: row[key] for key in keys}


def _run_worker(paths: list[str]) -> list[dict]:
    interpreter = _WORKER_DIR / ".venv" / "bin" / "python"
    entrypoint = _WORKER_DIR / "worker.py"
    if not interpreter.is_file() or not entrypoint.is_file():
        raise BPMWorkerError(f"BPM worker not installed at {_WORKER_DIR}; run uv sync --locked there")
    timeout = max(120, 60 * len(paths))
    try:
        result = subprocess.run(
            [str(interpreter), "-E", "-s", str(entrypoint), *paths],
            cwd=_WORKER_DIR, capture_output=True, encoding="utf-8",
            errors="replace", timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BPMWorkerError(f"BPM worker timed out after {timeout} seconds") from exc
    except OSError as exc:
        raise BPMWorkerError(f"Could not start BPM worker: {exc}") from exc
    if result.returncode:
        detail = result.stderr.strip()[-2000:] or "no error output"
        raise BPMWorkerError(f"BPM worker exited with code {result.returncode}: {detail}")
    try:
        rows = json.loads(result.stdout)
    except (ValueError, RecursionError) as exc:
        raise BPMWorkerError("BPM worker did not return valid JSON") from exc
    if not isinstance(rows, list) or len(rows) != len(paths):
        raise BPMWorkerError("BPM worker returned the wrong number of results")
    return [_metadata(row, path) for row, path in zip(rows, paths, strict=True)]


def analyse_bpm(filename: str | Path) -> dict:
    """Retain the public single-file analysis API."""
    path = Path(filename).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")
    result = _run_worker([str(path)])[0]
    error = result.pop("analysis_error")
    if error is not None:
        raise ValueError(error)
    return result


def analyse_bpm_batch(
    files: list[dict],
    analyser: Callable[[str | Path], dict] | None = None,
) -> list[dict]:
    """Copy and enrich records; launch one worker per nonempty batch."""
    if not files:
        return []
    if analyser is None or analyser is analyse_bpm:
        paths = [str(Path(item["path"]).expanduser().resolve()) for item in files]
        results = _run_worker(paths)
    else:
        results = []
        for item in files:
            try:
                analysis = analyser(item["path"])
                result = dict(duration_seconds=analysis.get("duration_seconds"),
                              bpm=analysis["bpm"], beat_confidence=analysis["beat_confidence"],
                              analysis_error=None)
            except Exception as exc:
                result = dict.fromkeys(_FIELDS)
                result["analysis_error"] = f"{type(exc).__name__}: {exc}"
            results.append(result)
    return [{**item, **result} for item, result in zip(files, results, strict=True)]
