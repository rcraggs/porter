"""Application configuration loading."""

import os
import re
from pathlib import Path
import tomllib

CONFIG_PATH_ENV = "MUSIC_SAMPLES_CONFIG"
NORMALISATION_ENV = {
    "target_lufs": "NORMALISATION_TARGET_LUFS",
    "max_gain_db": "NORMALISATION_MAX_GAIN_DB",
    "max_true_peak_dbtp": "NORMALISATION_MAX_TRUE_PEAK_DBTP",
}
NORMALISATION_DEFAULTS = {
    "target_lufs": -20.0,
    "max_gain_db": 20.0,
    "max_true_peak_dbtp": -1.0,
}


def set_config_path(path: str | Path) -> Path:
    """Select an explicit configuration file for this process and its children."""
    config_path = Path(path).expanduser().resolve()
    os.environ[CONFIG_PATH_ENV] = str(config_path)
    return config_path


def get_config_path(path: str | Path | None = None) -> Path:
    """Return the explicitly supplied or previously selected config path."""
    if path is not None:
        return Path(path).expanduser().resolve()
    selected_path = os.getenv(CONFIG_PATH_ENV, "").strip()
    if not selected_path:
        raise RuntimeError(
            "No application configuration has been selected. "
            "Start the backend with: python -m app.server --config <path>"
        )
    return Path(selected_path).expanduser().resolve()


def load_config(path: str | Path | None = None) -> dict:
    """Load and validate the explicitly selected application configuration."""
    config_path = get_config_path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file does not exist: {config_path}")
    if not config_path.is_file():
        raise ValueError(f"Configuration path is not a file: {config_path}")
    with config_path.open("rb") as file:
        config = tomllib.load(file)
    normalisation = config.get("normalisation")
    if normalisation is not None and not isinstance(normalisation, dict):
        raise ValueError("[normalisation] configuration section must be a table")
    resolved_normalisation = {}
    for name, default in NORMALISATION_DEFAULTS.items():
        configured = (normalisation or {}).get(name, default)
        environment_value = os.getenv(NORMALISATION_ENV[name])
        resolved_normalisation[name] = (
            float(environment_value)
            if environment_value not in (None, "")
            else configured
        )
    config["normalisation"] = resolved_normalisation
    _validate_config(config)
    return config


def _validate_config(config: dict) -> None:
    """Validate required configuration values."""
    database = config.get("database")
    if not isinstance(database, dict):
        raise ValueError("Missing [database] configuration section")
    if not database.get("url"):
        raise ValueError("Missing database.url configuration value")

    storage = config.get("storage")
    if not isinstance(storage, dict):
        raise ValueError("Missing [storage] configuration section")
    if not storage.get("inbox"):
        raise ValueError("Missing storage.inbox configuration value")
    if not storage.get("library"):
        raise ValueError("Missing storage.library configuration value")

    normalisation = config["normalisation"]
    for name in NORMALISATION_DEFAULTS:
        value = normalisation.get(name)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"normalisation.{name} must be a number")
    if normalisation["max_gain_db"] < 0:
        raise ValueError("normalisation.max_gain_db must not be negative")

    scoring = config.get("candidate_scoring")
    if not isinstance(scoring, dict):
        raise ValueError("Missing [candidate_scoring] configuration section")
    required_scoring_values = (
        "bpm_exact", "bpm_close", "bpm_near", "bpm_loose",
        "requested_purpose", "missing_purpose", "untagged_purpose",
        "existing_purpose", "quality_great", "quality_good", "quality_ok",
        "quality_untagged", "mood_first_match", "mood_additional_match",
        "mood_max", "shared_tag", "shared_tag_max", "pinned", "unassigned",
        "same_recording_session", "same_recording_day",
        "name_similarity_high", "name_similarity_medium", "name_similarity_low",
        "name_similarity_high_threshold", "name_similarity_medium_threshold",
        "name_similarity_low_threshold",
    )
    for name in required_scoring_values:
        value = scoring.get(name)
        if not isinstance(value, (int, float)):
            raise ValueError(f"candidate_scoring.{name} must be a number")
        if value < 0:
            raise ValueError(f"candidate_scoring.{name} must not be negative")

    membership = config.get("membership_matching")
    if not isinstance(membership, dict):
        raise ValueError("Missing [membership_matching] configuration section")

    minimum_word_length = membership.get("minimum_word_length")
    if (
        not isinstance(minimum_word_length, int)
        or isinstance(minimum_word_length, bool)
        or minimum_word_length < 1
    ):
        raise ValueError(
            "membership_matching.minimum_word_length must be a positive integer"
        )

    for name in (
        "word_match_per_word", "word_match_max", "same_recording_session",
        "same_recording_day", "bpm_compatible", "time_signature_compatible",
        "minimum_score",
    ):
        value = membership.get(name)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
            raise ValueError(
                f"membership_matching.{name} must be a non-negative number"
            )

    name_matching = config.get("candidate_name_matching")
    if not isinstance(name_matching, dict):
        raise ValueError("Missing [candidate_name_matching] configuration section")
    strip_terms = name_matching.get("strip_terms")
    if not isinstance(strip_terms, list) or not all(
        isinstance(value, str) for value in strip_terms
    ):
        raise ValueError(
            "candidate_name_matching.strip_terms must be a list of strings"
        )
    strip_patterns = name_matching.get("strip_patterns")
    if not isinstance(strip_patterns, list) or not all(
        isinstance(value, str) for value in strip_patterns
    ):
        raise ValueError(
            "candidate_name_matching.strip_patterns must be a list of strings"
        )
    for pattern in strip_patterns:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(
                f"Invalid candidate_name_matching strip pattern: {pattern}"
            ) from exc
