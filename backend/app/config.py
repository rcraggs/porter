"""Application configuration loading."""

import os
from pathlib import Path
import tomllib


CONFIG_DIR = Path(__file__).resolve().parent.parent


def get_default_config_path() -> Path:
    """Return the configuration file for the selected environment."""

    environment = os.getenv("MUSIC_SAMPLES_ENV", "dev").strip().lower()

    if not environment:
        environment = "dev"

    return CONFIG_DIR / f"config.{environment}.toml"


def load_config(
    path: str | Path | None = None,
) -> dict:
    """Load and validate application configuration."""

    if path is None:
        config_path = get_default_config_path()
    else:
        config_path = Path(path).expanduser().resolve()

    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file does not exist: {config_path}"
        )

    if not config_path.is_file():
        raise ValueError(
            f"Configuration path is not a file: {config_path}"
        )

    with config_path.open("rb") as file:
        config = tomllib.load(file)

    _validate_config(config)

    return config


def _validate_config(config: dict) -> None:
    """Validate required configuration values."""

    ai = config.get("ai")

    if not isinstance(ai, dict):
        raise ValueError(
            "Missing [ai] configuration section"
        )

    if not ai.get("url"):
        raise ValueError(
            "Missing ai.url configuration value"
        )

    if not ai.get("model"):
        raise ValueError(
            "Missing ai.model configuration value"
        )

    if ai.get("provider") != "openai-compatible":
        raise ValueError(
            "ai.provider must be openai-compatible"
        )

    reconciliation = config.get("reconciliation")

    if not isinstance(reconciliation, dict):
        raise ValueError(
            "Missing [reconciliation] configuration section"
        )

    temperature = reconciliation.get("temperature")

    if temperature is None:
        raise ValueError(
            "Missing reconciliation.temperature configuration value"
        )

    if not isinstance(temperature, (int, float)):
        raise ValueError(
            "reconciliation.temperature must be a number"
        )

    if not 0 <= temperature <= 2:
        raise ValueError(
            "reconciliation.temperature must be between 0 and 2"
        )

    database = config.get("database")

    if not isinstance(database, dict):
        raise ValueError(
            "Missing [database] configuration section"
        )

    if not database.get("url"):
        raise ValueError(
            "Missing database.url configuration value"
        )

    storage = config.get("storage")

    if not isinstance(storage, dict):
        raise ValueError(
            "Missing [storage] configuration section"
        )

    if not storage.get("inbox"):
        raise ValueError(
            "Missing storage.inbox configuration value"
        )

    if not storage.get("library"):
        raise ValueError(
            "Missing storage.library configuration value"
        )
    scoring = config.get("candidate_scoring")
    if not isinstance(scoring, dict):
        raise ValueError(
            "Missing [candidate_scoring] configuration section"
        )

    required_scoring_values = (
        "bpm_exact",
        "bpm_close",
        "bpm_near",
        "bpm_loose",
        "requested_purpose",
        "missing_purpose",
        "untagged_purpose",
        "existing_purpose",
        "quality_great",
        "quality_good",
        "quality_ok",
        "quality_untagged",
        "mood_first_match",
        "mood_additional_match",
        "mood_max",
        "shared_tag",
        "shared_tag_max",
        "pinned",
        "unassigned",
        "same_recording_session",
        "same_recording_day",
        "name_similarity_high",
        "name_similarity_medium",
        "name_similarity_low",
        "name_similarity_high_threshold",
        "name_similarity_medium_threshold",
        "name_similarity_low_threshold",
    )

    for name in required_scoring_values:
        value = scoring.get(name)
        if not isinstance(value, (int, float)):
            raise ValueError(
                f"candidate_scoring.{name} must be a number"
            )
        if value < 0:
            raise ValueError(
                f"candidate_scoring.{name} must not be negative"
            )


    name_matching = config.get("candidate_name_matching")
    if not isinstance(name_matching, dict):
        raise ValueError(
            "Missing [candidate_name_matching] configuration section"
        )

    strip_terms = name_matching.get("strip_terms")
    if (
        not isinstance(strip_terms, list)
        or not all(isinstance(value, str) for value in strip_terms)
    ):
        raise ValueError(
            "candidate_name_matching.strip_terms must be a list of strings"
        )

    strip_patterns = name_matching.get("strip_patterns")
    if (
        not isinstance(strip_patterns, list)
        or not all(isinstance(value, str) for value in strip_patterns)
    ):
        raise ValueError(
            "candidate_name_matching.strip_patterns must be a list of strings"
        )

    import re
    for pattern in strip_patterns:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(
                f"Invalid candidate_name_matching strip pattern: {pattern}"
            ) from exc
