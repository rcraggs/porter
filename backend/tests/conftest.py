import pytest


TEST_CANDIDATE_SCORING = {
    "bpm_exact": 30,
    "bpm_close": 24,
    "bpm_near": 15,
    "bpm_loose": 7,

    "requested_purpose": 50,
    "missing_purpose": 15,
    "untagged_purpose": 10,
    "existing_purpose": 3,

    "quality_great": 20,
    "quality_good": 14,
    "quality_ok": 7,
    "quality_untagged": 5,

    "mood_first_match": 8,
    "mood_additional_match": 4,
    "mood_max": 15,

    "shared_tag": 5,
    "shared_tag_max": 10,

    "pinned": 8,
    "unassigned": 5,
}


@pytest.fixture
def candidate_scoring(monkeypatch):
    import app.web as web

    monkeypatch.setattr(
        web,
        "_candidate_scoring_config",
        lambda: TEST_CANDIDATE_SCORING.copy(),
    )

    return TEST_CANDIDATE_SCORING.copy()