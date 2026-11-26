"""Prepare audio metadata and reconcile filenames using Ollama."""

from collections.abc import Callable
import json
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import DEFAULT_CONFIG_PATH, load_config


DEFAULT_PROMPT_PATH = (
    Path(__file__).resolve().parent.parent
    / "prompts"
    / "reconciliation.md"
)


def load_reconciliation_prompt(
    path: str | Path = DEFAULT_PROMPT_PATH,
) -> str:
    """Load the reconciliation system prompt."""

    prompt_path = Path(path).expanduser().resolve()

    if not prompt_path.exists():
        raise FileNotFoundError(
            f"Reconciliation prompt does not exist: {prompt_path}"
        )

    if not prompt_path.is_file():
        raise ValueError(
            f"Reconciliation prompt path is not a file: {prompt_path}"
        )

    prompt = prompt_path.read_text(
        encoding="utf-8"
    ).strip()

    if not prompt:
        raise ValueError(
            "Reconciliation prompt is empty"
        )

    return prompt


def format_batch_for_reconciliation(
    files: list[dict],
) -> str:
    """Create compact input for LLM title reconciliation.

    Each file is represented by:
        file ID | session ID | filename
    """

    lines = []

    for number, item in enumerate(files, start=1):
        lines.append(
            f"{number} | "
            f"{item.get('session_id', '')} | "
            f"{item.get('filename', '')}"
        )

    return "\n".join(lines)


def _post_json(
    url: str,
    payload: dict,
) -> dict:
    """POST JSON to an HTTP endpoint and return decoded JSON."""

    request = Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(
            request,
            timeout=600,
        ) as response:
            response_body = response.read().decode(
                "utf-8"
            )

    except HTTPError as exc:
        error_body = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"Ollama returned HTTP {exc.code}: {error_body}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            f"Could not connect to Ollama: {exc.reason}"
        ) from exc

    except TimeoutError as exc:
        raise RuntimeError(
            "Ollama request timed out"
        ) from exc

    try:
        return json.loads(
            response_body
        )

    except json.JSONDecodeError as exc:
        raise ValueError(
            "Ollama returned an invalid HTTP JSON response"
        ) from exc


def _build_chat_url(
    base_url: str,
) -> str:
    """Return the Ollama chat endpoint."""

    base_url = base_url.rstrip("/")

    if base_url.endswith("/api/chat"):
        return base_url

    return f"{base_url}/api/chat"


def _extract_message_content(
    response: dict,
) -> str:
    """Extract assistant message content from an Ollama response."""

    message = response.get(
        "message"
    )

    if not isinstance(message, dict):
        raise ValueError(
            "Ollama response is missing message"
        )

    content = message.get(
        "content"
    )

    if (
        not isinstance(content, str)
        or not content.strip()
    ):
        raise ValueError(
            "Ollama response is missing message content"
        )

    return content.strip()


def _parse_reconciliation_content(
    content: str,
) -> dict:
    """Parse and minimally validate reconciliation JSON."""

    try:
        result = json.loads(
            content
        )

    except json.JSONDecodeError as exc:
        raise ValueError(
            "Ollama message content is not valid JSON"
        ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "Reconciliation result must be a JSON object"
        )

    if not isinstance(
        result.get("songs"),
        list,
    ):
        raise ValueError(
            "Reconciliation result must contain a songs list"
        )

    if not isinstance(
        result.get("unassigned"),
        list,
    ):
        raise ValueError(
            "Reconciliation result must contain an unassigned list"
        )

    return result


def _validate_reconciliation_result(
    result: dict,
    file_count: int,
) -> None:
    """Validate reconciliation structure and file coverage."""

    seen_file_ids = []

    for song in result["songs"]:
        if not isinstance(song, dict):
            raise ValueError(
                "Each song must be an object"
            )

        title = song.get(
            "song_title"
        )

        status = song.get(
            "status"
        )

        samples = song.get(
            "samples"
        )

        if (
            not isinstance(title, str)
            or not title.strip()
        ):
            raise ValueError(
                "Each song requires a song_title"
            )

        if status not in {
            "confirmed",
            "provisional",
        }:
            raise ValueError(
                "Song status must be confirmed or provisional"
            )

        if not isinstance(
            samples,
            list,
        ):
            raise ValueError(
                "Each song requires a samples list"
            )

        for sample in samples:
            if not isinstance(
                sample,
                dict,
            ):
                raise ValueError(
                    "Each sample must be an object"
                )

            file_id = sample.get(
                "file_id"
            )

            if (
                not isinstance(file_id, int)
                or isinstance(file_id, bool)
            ):
                raise ValueError(
                    "Each sample requires an integer file_id"
                )

            filename = sample.get(
                "filename"
            )

            if (
                not isinstance(filename, str)
                or not filename.strip()
            ):
                raise ValueError(
                    "Each sample requires a filename"
                )

            confidence = sample.get(
                "confidence"
            )

            if confidence not in {
                "high",
                "medium",
                "low",
            }:
                raise ValueError(
                    "Sample confidence must be high, medium or low"
                )

            for field in (
                "purpose",
                "content",
                "variant",
            ):
                value = sample.get(
                    field
                )

                if not isinstance(
                    value,
                    list,
                ):
                    raise ValueError(
                        f"Sample {field} must be a list"
                    )

                if not all(
                    isinstance(item, str)
                    for item in value
                ):
                    raise ValueError(
                        f"Sample {field} must contain strings"
                    )

            version = sample.get(
                "version"
            )

            if (
                version is not None
                and not isinstance(version, str)
            ):
                raise ValueError(
                    "Sample version must be a string or null"
                )

            seen_file_ids.append(
                file_id
            )

    for item in result["unassigned"]:
        if not isinstance(
            item,
            dict,
        ):
            raise ValueError(
                "Each unassigned item must be an object"
            )

        file_id = item.get(
            "file_id"
        )

        if (
            not isinstance(file_id, int)
            or isinstance(file_id, bool)
        ):
            raise ValueError(
                "Each unassigned item requires an integer file_id"
            )

        filename = item.get(
            "filename"
        )

        if (
            not isinstance(filename, str)
            or not filename.strip()
        ):
            raise ValueError(
                "Each unassigned item requires a filename"
            )

        reason = item.get(
            "reason"
        )

        if (
            not isinstance(reason, str)
            or not reason.strip()
        ):
            raise ValueError(
                "Each unassigned item requires a reason"
            )

        seen_file_ids.append(
            file_id
        )

    expected_file_ids = list(
        range(1, file_count + 1)
    )

    if sorted(seen_file_ids) != expected_file_ids:
        raise ValueError(
            "Each input file ID must appear exactly once"
        )


def reconcile_batch(
    files: list[dict],
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    prompt_path: str | Path = DEFAULT_PROMPT_PATH,
    post_json: Callable[[str, dict], dict] = _post_json,
) -> dict[str, Any]:
    """Reconcile a processed batch using a local Ollama model.

    Returns proposed classifications only.

    This function does not modify audio files or write anything
    to persistent storage.
    """

    if not files:
        return {
            "songs": [],
            "unassigned": [],
        }

    config = load_config(
        config_path
    )

    prompt = load_reconciliation_prompt(
        prompt_path
    )

    batch_text = format_batch_for_reconciliation(
        files
    )

    ollama_config = config[
        "ollama"
    ]

    reconciliation_config = config[
        "reconciliation"
    ]

    chat_url = _build_chat_url(
        ollama_config["url"]
    )

    user_message = (
        "Reconcile the following recordings.\n\n"
        f"{batch_text}"
    )

    payload = {
        "model": ollama_config["model"],
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": user_message,
            },
        ],
        "options": {
            "temperature": reconciliation_config[
                "temperature"
            ],
        },
    }

    response = post_json(
        chat_url,
        payload,
    )

    content = _extract_message_content(
        response
    )

    result = _parse_reconciliation_content(
        content
    )

    _validate_reconciliation_result(
        result,
        file_count=len(files),
    )

    return result