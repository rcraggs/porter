import pytest
from pathlib import Path
import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


BACKEND_DIR = Path(__file__).resolve().parent.parent

# Must be selected before test modules import app.database.
os.environ["MUSIC_SAMPLES_CONFIG"] = str(
    BACKEND_DIR / "config.test.toml"
)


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
    "same_recording_session": 20,
    "same_recording_day": 8,
    "name_similarity_high": 25,
    "name_similarity_medium": 15,
    "name_similarity_low": 7,
    "name_similarity_high_threshold": 90,
    "name_similarity_medium_threshold": 75,
    "name_similarity_low_threshold": 60,
}

TEST_CANDIDATE_NAME_MATCHING = {
    "strip_terms": [
        "chorus", "verse", "bridge", "intro", "outro",
        "prechorus", "pre chorus", "middle eight", "middle 8",
        "take", "demo", "idea", "version", "instrumental", "vocal",
    ],
    "strip_patterns": [
        r"\b(?:19|20)\d{2}[-_.]?\d{2}[-_.]?\d{2}\b",
        r"\b\d{8}(?:_\d{6})?\b",
        r"\bv\s*\d+\b",
        r"\bversion\s*\d+\b",
        r"\btake\s*\d+\b",
        r"\b\d+\b",
    ],
}

@pytest.fixture()
def test_database():
    """Provide an isolated in-memory SQLite engine and session factory."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    try:
        yield engine, TestingSession
    finally:
        engine.dispose()
        
@pytest.fixture
def candidate_scoring(monkeypatch):
    import app.web as web

    monkeypatch.setattr(
        web,
        "_candidate_scoring_config",
        lambda: TEST_CANDIDATE_SCORING.copy(),
    )

    return TEST_CANDIDATE_SCORING.copy()