"""Tests for the AI reconciliation runner."""

import json

import pytest

import app.reconciliation_runner as runner


@pytest.fixture
def prompt_file(tmp_path):
    """Create a temporary reconciliation prompt."""

    path = tmp_path / "reconciliation.md"

    path.write_text(
        "# Reconciliation test prompt",
        encoding="utf-8",
    )

    return path


@pytest.fixture
def job():
    """Create a representative pending job."""

    return {
        "job_key": "job-001",
        "status": "pending",
        "payload": {
            "protocol_version": "1",
            "files": [
                {
                    "file_id": 17,
                    "session_id": "session-a",
                    "filename": "Poster Child Piano.mp3",
                },
                {
                    "file_id": 18,
                    "session_id": "session-a",
                    "filename": "Poster Child Melody.mp3",
                },
            ],
            "existing_songs": [
                {
                    "song_id": 4,
                    "title": "Known Song",
                }
            ],
        },
    }


@pytest.fixture
def reconciliation_result():
    """Create a representative valid AI result."""

    return {
        "songs": [
            {
                "song_title": "Poster Child",
                "status": "provisional",
                "existing_song_id": None,
                "samples": [
                    {
                        "file_id": 17,
                        "filename": "Poster Child Piano.mp3",
                        "confidence": "high",
                        "purpose": [],
                        "content": ["piano"],
                        "variant": [],
                        "version": None,
                    },
                    {
                        "file_id": 18,
                        "filename": "Poster Child Melody.mp3",
                        "confidence": "high",
                        "purpose": [],
                        "content": ["melody"],
                        "variant": [],
                        "version": None,
                    },
                ],
            }
        ],
        "unassigned": [],
    }


def configure_runner(monkeypatch):
    """Provide deterministic AI configuration."""

    monkeypatch.setattr(
        runner,
        "load_config",
        lambda: {
            "ai": {
                "url": "http://m5.example:1234",
                "model": "qwen3.5:9b",
                "provider": "openai-compatible",
            },
            "reconciliation": {
                "temperature": 0.1,
            },
        },
    )


def native_chat_response(content: str) -> dict:
    """Create an LM Studio native chat response."""

    return {
        "output": [
            {
                "type": "message",
                "content": content,
            }
        ]
    }


def prepare_processing_job(
    monkeypatch,
    job,
):
    """Mock queue operations up to the processing state."""

    monkeypatch.setattr(
        runner,
        "get_next_pending_job",
        lambda: job,
    )

    monkeypatch.setattr(
        runner,
        "start_reconciliation_job",
        lambda job_key: {
            **job,
            "status": "processing",
        },
    )


def test_load_reconciliation_prompt(
    prompt_file,
):
    result = runner.load_reconciliation_prompt(
        prompt_file
    )

    assert result == "# Reconciliation test prompt"


def test_missing_prompt_is_rejected(
    tmp_path,
):
    path = tmp_path / "missing.md"

    with pytest.raises(
        FileNotFoundError,
        match="prompt does not exist",
    ):
        runner.load_reconciliation_prompt(
            path
        )


def test_empty_prompt_is_rejected(
    tmp_path,
):
    path = tmp_path / "empty.md"

    path.write_text(
        "",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="prompt is empty",
    ):
        runner.load_reconciliation_prompt(
            path
        )


def test_no_pending_job_returns_none(
    monkeypatch,
    prompt_file,
):
    monkeypatch.setattr(
        runner,
        "get_next_pending_job",
        lambda: None,
    )

    result = runner.run_next_reconciliation_job(
        prompt_path=prompt_file
    )

    assert result is None


def test_runner_sends_expected_ai_request(
    monkeypatch,
    prompt_file,
    job,
    reconciliation_result,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    completed = {}

    def fake_complete(
        job_key,
        result,
    ):
        completed["job_key"] = job_key
        completed["result"] = result

        return {
            "job_key": job_key,
            "status": "completed",
            "proposal_count": 2,
        }

    monkeypatch.setattr(
        runner,
        "complete_reconciliation_job",
        fake_complete,
    )

    def fake_post_json(
        url,
        payload,
    ):
        assert url == (
            "http://m5.example:1234"
            "/api/v1/chat"
        )

        assert payload["model"] == "qwen3.5:9b"

        assert payload["system_prompt"] == (
            "# Reconciliation test prompt"
        )

        assert payload["temperature"] == 0.1
        assert payload["reasoning"] == "on"
        assert payload["max_output_tokens"] == 5000
        assert payload["stream"] is False

        user_message = payload["input"]

        assert (
            "17 | session-a | "
            "Poster Child Piano.mp3"
            in user_message
        )

        assert (
            "18 | session-a | "
            "Poster Child Melody.mp3"
            in user_message
        )

        assert "4 | Known Song" in user_message

        return native_chat_response(
            json.dumps(
                reconciliation_result
            )
        )

    result = runner.run_next_reconciliation_job(
        prompt_path=prompt_file,
        post_json=fake_post_json,
    )

    assert result == {
        "job_key": "job-001",
        "status": "completed",
        "proposal_count": 2,
    }

    assert completed["job_key"] == "job-001"

    assert completed["result"] == (
        reconciliation_result
    )


def test_invalid_ai_json_marks_job_failed(
    monkeypatch,
    prompt_file,
    job,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    failure = {}

    def fake_fail(
        job_key,
        error,
    ):
        failure["job_key"] = job_key
        failure["error"] = error

    monkeypatch.setattr(
        runner,
        "fail_reconciliation_job",
        fake_fail,
    )

    def fake_post_json(
        url,
        payload,
    ):
        return native_chat_response(
            "not JSON"
        )

    with pytest.raises(
        ValueError,
        match="not valid JSON",
    ):
        runner.run_next_reconciliation_job(
            prompt_path=prompt_file,
            post_json=fake_post_json,
        )

    assert failure["job_key"] == "job-001"

    assert "not valid JSON" in failure["error"]


def test_ai_failure_marks_job_failed(
    monkeypatch,
    prompt_file,
    job,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    failure = {}

    monkeypatch.setattr(
        runner,
        "fail_reconciliation_job",
        lambda job_key, error: failure.update(
            {
                "job_key": job_key,
                "error": error,
            }
        ),
    )

    def failing_post_json(
        url,
        payload,
    ):
        raise RuntimeError(
            "AI unavailable"
        )

    with pytest.raises(
        RuntimeError,
        match="AI unavailable",
    ):
        runner.run_next_reconciliation_job(
            prompt_path=prompt_file,
            post_json=failing_post_json,
        )

    assert failure == {
        "job_key": "job-001",
        "error": "AI unavailable",
    }


def test_missing_output_marks_job_failed(
    monkeypatch,
    prompt_file,
    job,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    failure = {}

    monkeypatch.setattr(
        runner,
        "fail_reconciliation_job",
        lambda job_key, error: failure.update(
            {
                "job_key": job_key,
                "error": error,
            }
        ),
    )

    with pytest.raises(
        ValueError,
        match="missing output",
    ):
        runner.run_next_reconciliation_job(
            prompt_path=prompt_file,
            post_json=lambda url, payload: {},
        )

    assert failure["job_key"] == "job-001"


def test_missing_assistant_content_marks_job_failed(
    monkeypatch,
    prompt_file,
    job,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    failure = {}

    monkeypatch.setattr(
        runner,
        "fail_reconciliation_job",
        lambda job_key, error: failure.update(
            {
                "job_key": job_key,
                "error": error,
            }
        ),
    )

    with pytest.raises(
        ValueError,
        match="missing assistant content",
    ):
        runner.run_next_reconciliation_job(
            prompt_path=prompt_file,
            post_json=lambda url, payload: {
                "output": []
            },
        )

    assert failure["job_key"] == "job-001"


def test_non_message_output_is_ignored(
    monkeypatch,
    prompt_file,
    job,
):
    configure_runner(monkeypatch)

    prepare_processing_job(
        monkeypatch,
        job,
    )

    failure = {}

    monkeypatch.setattr(
        runner,
        "fail_reconciliation_job",
        lambda job_key, error: failure.update(
            {
                "job_key": job_key,
                "error": error,
            }
        ),
    )

    response = {
        "output": [
            {
                "type": "reasoning",
                "content": "Internal reasoning",
            }
        ]
    }

    with pytest.raises(
        ValueError,
        match="missing assistant content",
    ):
        runner.run_next_reconciliation_job(
            prompt_path=prompt_file,
            post_json=lambda url, payload: response,
        )

    assert failure["job_key"] == "job-001"