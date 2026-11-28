from pathlib import Path

import pytest

from app.config import load_config


def write_config(tmp_path: Path, content: str) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(content)
    return config_path

def test_loads_valid_config(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[database]
url = "sqlite:///test.db"

[ai]
url = "http://localhost:11434"
model = "qwen3.5:9b"
provider = "openai-compatible"

[reconciliation]
temperature = 0.1

[storage]
inbox = "/tmp/music-samples/inbox"
library = "/tmp/music-samples/library"
""",
    )

    config = load_config(config_path)

    assert config["database"]["url"] == "sqlite:///test.db"
    assert config["ai"]["url"] == "http://localhost:11434"
    assert config["ai"]["model"] == "qwen3.5:9b"
    assert config["ai"]["provider"] == "openai-compatible"
    assert config["reconciliation"]["temperature"] == 0.1


def test_missing_config_file():
    with pytest.raises(
        FileNotFoundError,
        match="Configuration file does not exist",
    ):
        load_config("/does/not/exist/config.toml")


def test_rejects_directory_as_config(tmp_path):
    with pytest.raises(
        ValueError,
        match="Configuration path is not a file",
    ):
        load_config(tmp_path)


def test_requires_ai_section(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[reconciliation]
temperature = 0.1
""",
    )

    with pytest.raises(
        ValueError,
        match=r"Missing \[ai\] configuration section",
    ):
        load_config(config_path)


def test_requires_ai_url(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[ai]
model = "qwen3:4b"
provider = "openai-compatible"

[reconciliation]
temperature = 0.1
""",
    )

    with pytest.raises(
        ValueError,
        match="Missing ai.url configuration value",
    ):
        load_config(config_path)


def test_requires_ai_model(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[ai]
url = "http://localhost:11434"
provider = "openai-compatible"

[reconciliation]
temperature = 0.1
""",
    )

    with pytest.raises(
        ValueError,
        match="Missing ai.model configuration value",
    ):
        load_config(config_path)


def test_requires_reconciliation_section(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[ai]
url = "http://localhost:11434"
model = "qwen3:4b"
provider = "openai-compatible"
""",
    )

    with pytest.raises(
        ValueError,
        match=r"Missing \[reconciliation\] configuration section",
    ):
        load_config(config_path)


def test_requires_temperature(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[ai]
url = "http://localhost:11434"
model = "qwen3:4b"
provider = "openai-compatible"

[reconciliation]
""",
    )

    with pytest.raises(
        ValueError,
        match="Missing reconciliation.temperature",
    ):
        load_config(config_path)


@pytest.mark.parametrize(
    "temperature",
    [-0.1, 2.1],
)
def test_rejects_temperature_outside_range(
    tmp_path,
    temperature,
):
    config_path = write_config(
        tmp_path,
        f"""
[ai]
url = "http://localhost:11434"
model = "qwen3:4b"
provider = "openai-compatible"

[reconciliation]
temperature = {temperature}
""",
    )

    with pytest.raises(
        ValueError,
        match="reconciliation.temperature must be between 0 and 2",
    ):
        load_config(config_path)


def test_rejects_non_numeric_temperature(tmp_path):
    config_path = write_config(
        tmp_path,
        """
[ai]
url = "http://localhost:11434"
model = "qwen3:4b"
provider = "openai-compatible"

[reconciliation]
temperature = "low"
""",
    )

    with pytest.raises(
        ValueError,
        match="reconciliation.temperature must be a number",
    ):
        load_config(config_path)