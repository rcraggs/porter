"""Exercise the local worker integration without PyTorch or a checkpoint."""

import subprocess
import sys

import pytest

from app import analyse


@pytest.fixture
def fake_worker(tmp_path, monkeypatch):
    directory = tmp_path / "tools" / "bpm-worker"
    interpreter = directory / ".venv" / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.symlink_to(sys.executable)
    script = directory / "worker.py"
    script.write_text(SCRIPT, encoding="utf-8")
    monkeypatch.setattr(analyse, "_WORKER_DIR", directory)
    return script


SCRIPT = r"""
import json
from pathlib import Path
import sys
requests = json.load(sys.stdin)
with Path("calls").open("a") as log:
    log.write("call\n")
rows = []
for request in requests:
    path = request["path"]
    if path.endswith("bad.aac"):
        rows.append(dict(path=path, duration_seconds=None, bpm=None,
                         beat_confidence=None,
                         bpm_analysis_error="ValueError: no beats",
                         loudness_lufs=None,
                         loudness_analysis_error="ValueError: decode failed",
                         analysis_error="ValueError: no beats"))
    else:
        rows.append(dict(path=path, duration_seconds=2.0, bpm=120,
                         beat_confidence=0.8, bpm_analysis_error=None,
                         loudness_lufs=-23.4, loudness_analysis_error=None,
                         analysis_error=None))
print(json.dumps(rows))
"""


def test_runs_one_process_and_preserves_input_metadata(fake_worker, tmp_path):
    inputs = [{"path": tmp_path / "sample with spaces.mp3", "time_signature": "6/8", "session_id": "s1"},
              {"path": tmp_path / "bad.aac", "session_id": "s2"}]
    first, second = analyse.analyse_bpm_batch(inputs)
    assert first == {**inputs[0], "duration_seconds": 2.0, "bpm": 120,
                     "beat_confidence": 0.8, "bpm_analysis_error": None,
                     "loudness_lufs": -23.4, "loudness_analysis_error": None,
                     "analysis_error": None}
    assert second == {**inputs[1], "duration_seconds": None, "bpm": None,
                      "beat_confidence": None,
                      "bpm_analysis_error": "ValueError: no beats",
                      "loudness_lufs": None,
                      "loudness_analysis_error": "ValueError: decode failed",
                      "analysis_error": "ValueError: no beats"}
    assert (fake_worker.parent / "calls").read_text().splitlines() == ["call"]
    assert "bpm" not in inputs[0]


def test_single_file_api(fake_worker, tmp_path):
    path = tmp_path / "sample.mp3"
    path.touch()
    assert analyse.analyse_bpm(path) == dict(duration_seconds=2.0, bpm=120, beat_confidence=0.8)
    with pytest.raises(FileNotFoundError):
        analyse.analyse_bpm(tmp_path / "missing.mp3")


def test_empty_batch_needs_no_worker(tmp_path, monkeypatch):
    monkeypatch.setattr(analyse, "_WORKER_DIR", tmp_path)
    assert analyse.analyse_bpm_batch([]) == []
    with pytest.raises(analyse.BPMWorkerError, match="not installed"):
        analyse.analyse_bpm_batch([{"path": "test.mp3"}])


@pytest.mark.parametrize(("source", "message"), [
    ('print("not JSON")', "valid JSON"),
    ('print("[]")', "wrong number"),
    ('import json; print(json.dumps([{}]))', "wrong path"),
    ('import sys; sys.exit(9)', "exited with code 9"),
])
def test_worker_protocol_and_process_failures(fake_worker, source, message):
    fake_worker.write_text(source, encoding="utf-8")
    with pytest.raises(analyse.BPMWorkerError, match=message):
        analyse.analyse_bpm_batch([{"path": "test.mp3"}])


def test_worker_timeout_is_not_reported_as_no_beats(fake_worker, monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])
    monkeypatch.setattr(analyse.subprocess, "run", timeout)
    with pytest.raises(analyse.BPMWorkerError, match="timed out"):
        analyse.analyse_bpm_batch([{"path": "test.mp3"}])


def test_injected_analyser_still_isolates_errors():
    def fake(path):
        if path == "bad":
            raise ValueError("bad audio")
        return {"bpm": 90, "beat_confidence": 0.7, "time_signature": "4/4"}
    bad, good = analyse.analyse_bpm_batch([{"path": "bad"}, {"path": "good", "time_signature": "3/4"}], fake)
    assert bad["analysis_error"] == "ValueError: bad audio"
    assert good["bpm"] == 90
    assert good["time_signature"] == "3/4"


def test_sends_structured_ranges_to_worker(fake_worker, tmp_path):
    marker = fake_worker.parent / "request.json"
    fake_worker.write_text(
        """
import json, sys
from pathlib import Path
requests = json.load(sys.stdin)
Path("request.json").write_text(json.dumps(requests))
rows = [{
 "path": item["path"], "duration_seconds": 2.0, "bpm": 120.0,
 "beat_confidence": 0.8, "bpm_analysis_error": None,
 "loudness_lufs": -20.0, "loudness_analysis_error": None
} for item in requests]
print(json.dumps(rows))
""",
        encoding="utf-8",
    )
    analyse.analyse_bpm_batch(
        [{"path": tmp_path / "a.wav", "start_seconds": 0.25, "end_seconds": 1.5}]
    )
    request = __import__("json").loads(marker.read_text())
    assert request == [{
        "path": str((tmp_path / "a.wav").resolve()),
        "start_seconds": 0.25,
        "end_seconds": 1.5,
    }]


def test_rejects_non_finite_partial_results(fake_worker, tmp_path):
    fake_worker.write_text(
        """
import json, sys
item = json.load(sys.stdin)[0]
print(json.dumps([{
 "path": item["path"], "duration_seconds": 2.0, "bpm": 120.0,
 "beat_confidence": 0.8, "bpm_analysis_error": None,
 "loudness_lufs": float("nan"), "loudness_analysis_error": None
}], allow_nan=True))
""",
        encoding="utf-8",
    )
    with pytest.raises(analyse.BPMWorkerError, match="non-finite"):
        analyse.analyse_bpm_batch([{"path": tmp_path / "a.wav"}])
