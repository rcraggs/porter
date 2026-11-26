from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

import app.database as database
from app.database import Base, persist_processed_batch
from app.models import RecordingSession, Sample


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated SQLite database for each test."""

    database_path = tmp_path / "test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(engine)

    TestSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    monkeypatch.setattr(
        database,
        "SessionLocal",
        TestSessionLocal,
    )

    yield TestSessionLocal

    Base.metadata.drop_all(engine)
    engine.dispose()


def make_sample(
    filename="sample.wav",
    path="/music/sample.wav",
    session_id="S001",
    created_at=None,
):
    """Create representative processed sample metadata."""

    if created_at is None:
        created_at = datetime(
            2026,
            11,
            26,
            10,
            0,
            tzinfo=timezone.utc,
        )

    return {
        "filename": filename,
        "path": path,
        "created_at": created_at,
        "session_id": session_id,
        "duration_seconds": 120.5,
        "music_start_seconds": 3.25,
        "bpm": 118.2,
        "beat_confidence": 3.7,
        "time_signature": "4/4",
        "time_signature_confidence": 0.72,
        "analysis_error": None,
    }


def test_persist_processed_batch_creates_session_and_sample(
    test_database,
):
    files = [
        make_sample(),
    ]

    result = persist_processed_batch(files)

    assert result == {
        "created_sessions": 1,
        "created_samples": 1,
        "skipped_samples": 0,
    }

    with test_database() as db:
        recording_session = db.scalar(
            select(RecordingSession)
        )

        sample = db.scalar(
            select(Sample)
        )

        assert recording_session is not None
        assert recording_session.session_id == "S001"

        assert sample is not None
        assert sample.filename == "sample.wav"
        assert sample.path == "/music/sample.wav"

        assert sample.duration_seconds == 120.5
        assert sample.music_start_seconds == 3.25
        assert sample.bpm == 118.2
        assert sample.beat_confidence == 3.7

        assert sample.time_signature == "4/4"
        assert sample.time_signature_confidence == 0.72

        assert sample.analysis_error is None

        assert (
            sample.session_id
            == recording_session.id
        )


def test_files_in_same_session_share_database_session(
    test_database,
):
    files = [
        make_sample(
            filename="one.wav",
            path="/music/one.wav",
        ),
        make_sample(
            filename="two.wav",
            path="/music/two.wav",
        ),
    ]

    result = persist_processed_batch(files)

    assert result == {
        "created_sessions": 1,
        "created_samples": 2,
        "skipped_samples": 0,
    }

    with test_database() as db:
        session_count = db.scalar(
            select(
                func.count(
                    RecordingSession.id
                )
            )
        )

        samples = db.scalars(
            select(Sample).order_by(
                Sample.id
            )
        ).all()

        assert session_count == 1
        assert len(samples) == 2

        assert (
            samples[0].session_id
            == samples[1].session_id
        )


def test_different_session_ids_create_different_sessions(
    test_database,
):
    files = [
        make_sample(
            filename="one.wav",
            path="/music/one.wav",
            session_id="S001",
        ),
        make_sample(
            filename="two.wav",
            path="/music/two.wav",
            session_id="S002",
        ),
    ]

    result = persist_processed_batch(files)

    assert result["created_sessions"] == 2
    assert result["created_samples"] == 2

    with test_database() as db:
        session_count = db.scalar(
            select(
                func.count(
                    RecordingSession.id
                )
            )
        )

        assert session_count == 2


def test_duplicate_sample_path_is_skipped(
    test_database,
):
    files = [
        make_sample(),
    ]

    first_result = persist_processed_batch(
        files
    )

    second_result = persist_processed_batch(
        files
    )

    assert first_result == {
        "created_sessions": 1,
        "created_samples": 1,
        "skipped_samples": 0,
    }

    assert second_result == {
        "created_sessions": 0,
        "created_samples": 0,
        "skipped_samples": 1,
    }

    with test_database() as db:
        sample_count = db.scalar(
            select(
                func.count(
                    Sample.id
                )
            )
        )

        assert sample_count == 1


def test_analysis_error_is_persisted(
    test_database,
):
    sample = make_sample()

    sample["bpm"] = None
    sample["beat_confidence"] = None
    sample["time_signature"] = None
    sample["time_signature_confidence"] = None
    sample["analysis_error"] = (
        "RuntimeError: cannot decode"
    )

    persist_processed_batch(
        [sample]
    )

    with test_database() as db:
        stored_sample = db.scalar(
            select(Sample)
        )

        assert stored_sample.bpm is None
        assert stored_sample.beat_confidence is None
        assert stored_sample.time_signature is None
        assert (
            stored_sample.time_signature_confidence
            is None
        )

        assert stored_sample.analysis_error == (
            "RuntimeError: cannot decode"
        )


def test_empty_batch_changes_nothing(
    test_database,
):
    result = persist_processed_batch([])

    assert result == {
        "created_sessions": 0,
        "created_samples": 0,
        "skipped_samples": 0,
    }

    with test_database() as db:
        sample_count = db.scalar(
            select(
                func.count(
                    Sample.id
                )
            )
        )

        session_count = db.scalar(
            select(
                func.count(
                    RecordingSession.id
                )
            )
        )

        assert sample_count == 0
        assert session_count == 0