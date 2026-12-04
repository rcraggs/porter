from pathlib import Path

import pytest
import re

import app.diagnostics as diagnostics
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

[membership_matching]
minimum_word_length = 3
word_match_per_word = 15
word_match_max = 60
same_recording_session = 30
same_recording_day = 10
bpm_compatible = 10
time_signature_compatible = 5
minimum_score = 20
""",
    )

    config = load_config(config_path)

    assert config["database"]["url"] == "sqlite:///test.db"
    assert config["candidate_scoring"]["requested_purpose"] == 50
    assert config["normalisation"] == {
        "target_lufs": -20.0,
        "max_gain_db": 20.0,
        "max_true_peak_dbtp": -1.0,
    }


def test_normalisation_uses_environment_overrides(tmp_path, monkeypatch):
    config_path = write_config(
        tmp_path,
        VALID_CONFIG_WITH_SCORING.replace(
            "[candidate_scoring]",
            """[normalisation]
target_lufs = -18
max_gain_db = 12
max_true_peak_dbtp = -2

[candidate_scoring]""",
        ),
    )
    monkeypatch.setenv("NORMALISATION_TARGET_LUFS", "-21")
    monkeypatch.setenv("NORMALISATION_MAX_GAIN_DB", "18")

    config = load_config(config_path)

    assert config["normalisation"] == {
        "target_lufs": -21,
        "max_gain_db": 18,
        "max_true_peak_dbtp": -2,
    }


def test_diagnostics_expose_normalisation_config(tmp_path, monkeypatch):
    config_path = tmp_path / "config.toml"
    config_path.write_text("")
    config = {
        "database": {"url": "sqlite://"},
        "storage": {"inbox": "/tmp/inbox", "library": "/tmp/library"},
        "normalisation": {
            "target_lufs": -22,
            "max_gain_db": 14,
            "max_true_peak_dbtp": -1.5,
        },
    }
    monkeypatch.setattr(diagnostics, "get_config_path", lambda: config_path)
    monkeypatch.setattr(
        diagnostics,
        "load_config",
        lambda _path=None: config,
    )
    monkeypatch.setattr(
        diagnostics,
        "_migration_state",
        lambda _connection, _backend_dir: {
            "current": [],
            "head": [],
            "is_current": True,
        },
    )

    result = diagnostics.collect_diagnostics()

    assert result["normalisation"] == config["normalisation"]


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


VALID_CONFIG_WITH_SCORING = r"""
[database]
url = "sqlite:///test.db"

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

[membership_matching]
minimum_word_length = 3
word_match_per_word = 15
word_match_max = 60
same_recording_session = 30
same_recording_day = 10
bpm_compatible = 10
time_signature_compatible = 5
minimum_score = 20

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


def test_rejects_zero_membership_minimum_word_length(tmp_path):
    content = VALID_CONFIG_WITH_SCORING.replace(
        "minimum_word_length = 3",
        "minimum_word_length = 0",
    )

    config_path = write_config(tmp_path, content)

    with pytest.raises(
        ValueError,
        match=(
            "membership_matching.minimum_word_length "
            "must be a positive integer"
        ),
    ):
        load_config(config_path)


def test_rejects_non_integer_membership_minimum_word_length(
    tmp_path,
):
    content = VALID_CONFIG_WITH_SCORING.replace(
        "minimum_word_length = 3",
        "minimum_word_length = 2.5",
    )

    config_path = write_config(tmp_path, content)

    with pytest.raises(
        ValueError,
        match=(
            "membership_matching.minimum_word_length "
            "must be a positive integer"
        ),
    ):
        load_config(config_path)