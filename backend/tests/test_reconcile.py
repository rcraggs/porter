import json
from pathlib import Path

import pytest

from app.reconcile import (
    format_batch_for_reconciliation,
    load_reconciliation_prompt,
    reconcile_batch,
)


def write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "config.toml"

    config_path.write_text(
        """
[ollama]
url = "http://localhost:11434"
model = "qwen3.5:9b"

[reconciliation]
temperature = 0.1
""",
        encoding="utf-8",
    )

    return config_path


def write_prompt(tmp_path: Path) -> Path:
    prompt_path = tmp_path / "reconciliation.md"

    prompt_path.write_text(
        "# Test reconciliation prompt",
        encoding="utf-8",
    )

    return prompt_path


def valid_files():
    return [
        {
            "filename": "4 Times Words.m4a",
            "session_id": "S001",
        },
        {
            "filename": "4 Tube 5.m4a",
            "session_id": "S001",
        },
        {
            "filename": "Unknown Idea.m4a",
            "session_id": "S002",
        },
    ]


def valid_result():
    return {
        "songs": [
            {
                "song_title": "Four Times Five",
                "status": "provisional",
                "samples": [
                    {
                        "file_id": 1,
                        "filename": "4 Times Words.m4a",
                        "confidence": "high",
                        "purpose": [],
                        "content": [],
                        "variant": [],
                        "version": None,
                    },
                    {
                        "file_id": 2,
                        "filename": "4 Tube 5.m4a",
                        "confidence": "medium",
                        "purpose": [],
                        "content": [],
                        "variant": [],
                        "version": None,
                    },
                ],
            }
        ],
        "unassigned": [
            {
                "file_id": 3,
                "filename": "Unknown Idea.m4a",
                "reason": "Insufficient filename evidence",
            }
        ],
    }


def make_response(result):
    return {
        "message": {
            "content": json.dumps(result),
        }
    }


def test_formats_batch():
    result = format_batch_for_reconciliation(
        valid_files()
    )

    assert result == (
        "1 | S001 | 4 Times Words.m4a\n"
        "2 | S001 | 4 Tube 5.m4a\n"
        "3 | S002 | Unknown Idea.m4a"
    )


def test_empty_batch_format_returns_empty_string():
    assert format_batch_for_reconciliation([]) == ""


def test_loads_prompt(tmp_path):
    prompt_path = write_prompt(tmp_path)

    result = load_reconciliation_prompt(
        prompt_path
    )

    assert result == "# Test reconciliation prompt"


def test_rejects_missing_prompt(tmp_path):
    prompt_path = tmp_path / "missing.md"

    with pytest.raises(
        FileNotFoundError,
        match="Reconciliation prompt does not exist",
    ):
        load_reconciliation_prompt(
            prompt_path
        )


def test_rejects_empty_prompt(tmp_path):
    prompt_path = tmp_path / "empty.md"

    prompt_path.write_text(
        "",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Reconciliation prompt is empty",
    ):
        load_reconciliation_prompt(
            prompt_path
        )


def test_reconcile_batch_returns_new_schema(tmp_path):
    config_path = write_config(tmp_path)
    prompt_path = write_prompt(tmp_path)

    files = valid_files()

    def fake_post_json(url, payload):
        assert url == "http://localhost:11434/api/chat"

        assert payload["model"] == "qwen3.5:9b"
        assert payload["stream"] is False
        assert payload["format"] == "json"
        assert payload["options"]["temperature"] == 0.1

        assert (
            payload["messages"][0]["content"]
            == "# Test reconciliation prompt"
        )

        user_message = payload["messages"][1][
            "content"
        ]

        assert "1 | S001 | 4 Times Words.m4a" in user_message
        assert "2 | S001 | 4 Tube 5.m4a" in user_message
        assert "3 | S002 | Unknown Idea.m4a" in user_message

        return make_response(
            valid_result()
        )

    result = reconcile_batch(
        files,
        config_path=config_path,
        prompt_path=prompt_path,
        post_json=fake_post_json,
    )

    assert result == valid_result()