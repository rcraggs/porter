"""Run pending reconciliation jobs using AI."""

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import load_config
from app.reconcile import (
    format_batch_for_reconciliation,
    format_existing_songs,
)
from app.reconciliation_jobs import (
    complete_reconciliation_job,
    fail_reconciliation_job,
    get_next_pending_job,
    start_reconciliation_job,
)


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

    if not prompt_path.is_file():
        raise FileNotFoundError(
            f"Reconciliation prompt does not exist: {prompt_path}"
        )

    prompt = prompt_path.read_text(
        encoding="utf-8"
    ).strip()

    if not prompt:
        raise ValueError(
            "Reconciliation prompt is empty"
        )

    return prompt


def _post_json(
    url: str,
    payload: dict,
) -> dict:
    """POST JSON and return the decoded response."""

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
            body = response.read().decode("utf-8")

    except HTTPError as exc:
        error_body = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"AI returned HTTP {exc.code}: "
            f"{error_body}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            f"Could not connect to AI: {exc.reason}"
        ) from exc

    except TimeoutError as exc:
        raise RuntimeError(
            "AI request timed out"
        ) from exc

    try:
        return json.loads(body)

    except json.JSONDecodeError as exc:
        raise ValueError(
            "AI returned invalid HTTP JSON"
        ) from exc

def _extract_content(
    response: dict,
) -> str:
    """Extract assistant text from LM Studio native chat response."""

    output = response.get("output")

    if not isinstance(output, list):
        raise ValueError(
            "AI response is missing output"
        )

    for item in output:
        if not isinstance(item, dict):
            continue

        if item.get("type") != "message":
            continue

        content = item.get("content")

        if not isinstance(content, str):
            continue

        content = content.strip()

        if content:
            return content

    raise ValueError(
        "AI response is missing assistant content"
    )


def _build_user_message(
    job_payload: dict,
) -> str:
    """Create the variable part of the reconciliation prompt."""

    files = format_batch_for_reconciliation(
        job_payload["files"]
    )

    songs = format_existing_songs(
        job_payload["existing_songs"]
    )

    return (
        "EXISTING CONFIRMED SONGS:\n"
        f"{songs}\n\n"
        "RECORDINGS TO RECONCILE:\n"
        f"{files}"
    )


def run_next_reconciliation_job(
    *,
    prompt_path: str | Path = DEFAULT_PROMPT_PATH,
    post_json=_post_json,
) -> dict | None:
    """Process the next pending reconciliation job.

    Returns None when there is no pending work.
    """

    job = get_next_pending_job()

    if job is None:
        return None

    job_key = job["job_key"]

    try:
        job = start_reconciliation_job(
            job_key
        )

        config = load_config()

        ai_config = config["ai"]
        reconciliation = config[
            "reconciliation"
        ]

        prompt = load_reconciliation_prompt(
            prompt_path
        )

        request_payload = {
            "model": ai_config["model"],
            "system_prompt": prompt,
            "input": _build_user_message(
                job["payload"]
            ),
            "reasoning": "on",
            "temperature": reconciliation[
                "temperature"
            ],
            "max_output_tokens": 5000,
            "stream": False,
        }

        response = post_json(
            (
                ai_config["url"].rstrip("/")
                    + "/api/v1/chat"
            ),
            request_payload,
        )

        content = _extract_content(
            response
        )

        print("\n--- AI CONTENT ---")
        print(content)
        print("--- END AI CONTENT ---\n")

        try:
            result = json.loads(content)

        except json.JSONDecodeError as exc:
            raise ValueError(
                "AI assistant content is not valid JSON"
            ) from exc

        return complete_reconciliation_job(
            job_key,
            result,
        )

    except Exception as exc:
        try:
            fail_reconciliation_job(
                job_key,
                str(exc),
            )
        except Exception:
            pass

        raise