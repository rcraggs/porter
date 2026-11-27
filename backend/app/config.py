"""Application configuration loading."""

from pathlib import Path
import tomllib


DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parent.parent / "config.toml"
)


def load_config(
    path: str | Path = DEFAULT_CONFIG_PATH,
) -> dict:
    """Load and validate application configuration."""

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