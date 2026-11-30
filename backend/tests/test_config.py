from pathlib import Path

import pytest
import re

from app.config import load_config


def write_config(tmp_path: Path, content: str) -> Path:
    config_path = tmp_path / "config.toml"
    config_path.write_text(content)
    return config_path

def test_loads_valid_config(tmp_path):
    config_path = write_config(
        tmp_path,
        r"""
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

[candidate_scoring]
bpm_exact = 30
bpm_close = 24
bpm_near = 15
bpm_loose = 7
requested_purpose = 50
missing_purpose = 15
untagged_purpose = 10
existing_purpose = 3
quality_great = 20
quality_good = 14
quality_ok = 7
quality_untagged = 5
mood_first_match = 8
mood_additional_match = 4
mood_max = 15
shared_tag = 5
shared_tag_max = 10
pinned = 8
unassigned = 5
same_recording_session = 20
same_recording_day = 8
name_similarity_high = 25
name_similarity_medium = 15
name_similarity_low = 7
name_similarity_high_threshold = 90
name_similarity_medium_threshold = 75
name_similarity_low_threshold = 60
[candidate_name_matching]
strip_terms = ["chorus", "verse", "take"]
strip_patterns = ['\bv\s*\d+\b', '\b\d+\b']
""",
    )

    config = load_config(config_path)

    assert config["database"]["url"] == "sqlite:///test.db"
    assert config["ai"]["url"] == "http://localhost:11434"
    assert config["ai"]["model"] == "qwen3.5:9b"
    assert config["ai"]["provider"] == "openai-compatible"
    assert config["reconciliation"]["temperature"] == 0.1
    assert config["candidate_scoring"]["requested_purpose"] == 50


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

VALID_CONFIG_WITH_SCORING = r"""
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

[candidate_scoring]
bpm_exact = 30
bpm_close = 24
bpm_near = 15
bpm_loose = 7
requested_purpose = 50
missing_purpose = 15
untagged_purpose = 10
existing_purpose = 3
quality_great = 20
quality_good = 14
quality_ok = 7
quality_untagged = 5
mood_first_match = 8
mood_additional_match = 4
mood_max = 15
shared_tag = 5
shared_tag_max = 10
pinned = 8
unassigned = 5
same_recording_session = 20
same_recording_day = 8
name_similarity_high = 25
name_similarity_medium = 15
name_similarity_low = 7
name_similarity_high_threshold = 90
name_similarity_medium_threshold = 75
name_similarity_low_threshold = 60
[candidate_name_matching]
strip_terms = ["chorus", "verse", "take"]
strip_patterns = ['\bv\s*\d+\b', '\b\d+\b']
"""


def test_requires_candidate_scoring_section(tmp_path):
    config_path = write_config(
        tmp_path,
        VALID_CONFIG_WITH_SCORING.split("[candidate_scoring]")[0],
    )

    with pytest.raises(
        ValueError,
        match=r"Missing \[candidate_scoring\] configuration section",
    ):
        load_config(config_path)


def test_rejects_non_numeric_candidate_scoring_value(tmp_path):
    config_path = write_config(
        tmp_path,
        VALID_CONFIG_WITH_SCORING.replace(
            "requested_purpose = 50",
            'requested_purpose = "high"',
        ),
    )

    with pytest.raises(
        ValueError,
        match="candidate_scoring.requested_purpose must be a number",
    ):
        load_config(config_path)


def test_rejects_negative_candidate_scoring_value(tmp_path):
    config_path = write_config(
        tmp_path,
        VALID_CONFIG_WITH_SCORING.replace(
            "pinned = 8",
            "pinned = -1",
        ),
    )

    with pytest.raises(
        ValueError,
        match="candidate_scoring.pinned must not be negative",
    ):
        load_config(config_path)



def test_requires_candidate_name_matching_section(tmp_path):
    content = VALID_CONFIG_WITH_SCORING.split(
        "[candidate_name_matching]"
    )[0]
    config_path = write_config(tmp_path, content)

    with pytest.raises(
        ValueError,
        match=r"Missing \[candidate_name_matching\] configuration section",
    ):
        load_config(config_path)


def test_rejects_non_string_strip_terms(tmp_path):
    config_path = write_config(
        tmp_path,
        VALID_CONFIG_WITH_SCORING.replace(
            'strip_terms = ["chorus", "verse", "take"]',
            'strip_terms = ["chorus", 12]',
        ),
    )

    with pytest.raises(
        ValueError,
        match="candidate_name_matching.strip_terms must be a list of strings",
    ):
        load_config(config_path)


def test_rejects_invalid_strip_pattern(tmp_path):
    invalid_config = re.sub(
        r"^strip_patterns\s*=.*$",
        "strip_patterns = ['[']",
        VALID_CONFIG_WITH_SCORING,
        count=1,
        flags=re.MULTILINE,
    )
    assert invalid_config != VALID_CONFIG_WITH_SCORING

    config_path = write_config(tmp_path, invalid_config)

    with pytest.raises(
        ValueError,
        match="Invalid candidate_name_matching strip pattern",
    ):
        load_config(config_path)
