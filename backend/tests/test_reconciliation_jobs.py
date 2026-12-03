"""Tests for the Spare-side reconciliation job service."""

from datetime import datetime, timezone
from hashlib import sha256

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.paths as paths
import app.reconciliation_jobs as jobs
from app.database import Base, persist_ingest_batch
from app.models import (
    ReconciliationProposal,
    Sample,
    Song,
)
from app.reconciliation_jobs import (
    complete_reconciliation_job,
    create_reconciliation_job,
    fail_reconciliation_job,
    get_next_pending_job,
    get_reconciliation_job,
    retry_reconciliation_job,
    start_reconciliation_job,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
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

    monkeypatch.setattr(
        jobs,
        "SessionLocal",
        TestSessionLocal,
    )

    library = tmp_path / "library"
    library.mkdir()
    monkeypatch.setattr(
        paths,
        "load_config",
        lambda: {"storage": {"library": str(library)}},
    )
    yield TestSessionLocal

    Base.metadata.drop_all(engine)
    engine.dispose()


def make_sample(
    filename="sample.mp3",
    path=None,
):
    if path is None:
        path = str(paths.library_root() / filename)
    return {
        "filename": filename,
        "content_hash": sha256(path.encode("utf-8")).hexdigest(),
        "path": path,
        "created_at": datetime(
            2026,
            11,
            27,
            10,
            0,
            tzinfo=timezone.utc,
        ),
        "session_id": "session-001",
        "duration_seconds": 60.0,
        "bpm": 120.0,
        "beat_confidence": 3.0,
        "time_signature": "4/4",
        "time_signature_confidence": 0.7,
        "analysis_error": None,
    }


def create_sample_in_database():
    persist_ingest_batch(
        [make_sample()]
    )


def get_sample_id(
    test_database,
) -> int:
    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        return sample.id


def valid_result(
    sample_id: int,
) -> dict:
    return {
        "songs": [
            {
                "song_title": "Test Song",
                "status": "provisional",
                "existing_song_id": None,
                "samples": [
                    {
                        "file_id": sample_id,
                        "filename": "sample.mp3",
                        "confidence": "high",
                        "purpose": ["chorus"],
                        "content": [],
                        "variant": [],
                        "version": None,
                    }
                ],
            }
        ],
        "unassigned": [],
    }


def test_create_job(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    result = create_reconciliation_job(
        [sample_id],
        job_key="job-create",
    )

    assert result["job_key"] == "job-create"
    assert result["status"] == "pending"
    assert result["attempt_count"] == 0
    assert result["started_at"] is None
    assert result["completed_at"] is None

    assert result["payload"]["files"] == [
        {
            "file_id": sample_id,
            "session_id": "session-001",
            "filename": "sample.mp3",
        }
    ]


def test_job_contains_confirmed_songs(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    with test_database() as db:
        confirmed = Song(
            title="Known Song",
            status="confirmed",
        )

        provisional = Song(
            title="Possible Song",
            status="provisional",
        )

        db.add_all([
            confirmed,
            provisional,
        ])

        db.commit()
        db.refresh(confirmed)

        confirmed_id = confirmed.id

    result = create_reconciliation_job(
        [sample_id],
        job_key="job-songs",
    )

    assert result["payload"][
        "existing_songs"
    ] == [
        {
            "song_id": confirmed_id,
            "title": "Known Song",
        }
    ]


def test_create_job_rejects_unknown_sample(
    test_database,
):
    with pytest.raises(
        ValueError,
        match="Unknown sample IDs",
    ):
        create_reconciliation_job(
            [999],
            job_key="job-missing",
        )


def test_get_next_pending_job(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-pending",
    )

    result = get_next_pending_job()

    assert result is not None
    assert result["job_key"] == "job-pending"
    assert result["status"] == "pending"


def test_get_next_pending_returns_none_when_empty(
    test_database,
):
    assert get_next_pending_job() is None


def test_start_job(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-start",
    )

    result = start_reconciliation_job(
        "job-start"
    )

    assert result["status"] == "processing"
    assert result["attempt_count"] == 1
    assert result["started_at"] is not None
    assert result["completed_at"] is None
    assert result["last_error"] is None


def test_processing_job_is_not_pending(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-processing",
    )

    start_reconciliation_job(
        "job-processing"
    )

    assert get_next_pending_job() is None


def test_complete_job_creates_proposal(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-complete",
    )

    start_reconciliation_job(
        "job-complete"
    )

    result = complete_reconciliation_job(
        "job-complete",
        valid_result(sample_id),
    )

    assert result == {
        "job_key": "job-complete",
        "status": "completed",
        "proposal_count": 1,
    }

    with test_database() as db:
        proposal = db.scalar(
            select(ReconciliationProposal)
        )

        sample = db.get(
            Sample,
            sample_id,
        )

        assert proposal is not None
        assert proposal.sample_id == sample_id
        assert proposal.proposal_type == "new_song"
        assert proposal.proposed_title == "Test Song"
        assert proposal.confidence == "high"
        assert proposal.purpose == ["chorus"]
        assert proposal.review_status == "pending"

        # Reconciliation remains only a proposal.
        assert sample.song_id is None


def test_completed_job_records_raw_result(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-result",
    )

    start_reconciliation_job(
        "job-result"
    )

    result = valid_result(
        sample_id
    )

    complete_reconciliation_job(
        "job-result",
        result,
    )

    stored = get_reconciliation_job(
        "job-result"
    )

    assert stored["status"] == "completed"
    assert stored["raw_result"] == result
    assert stored["completed_at"] is not None


def test_pending_job_cannot_be_completed(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-not-started",
    )

    with pytest.raises(
        ValueError,
        match="processing job",
    ):
        complete_reconciliation_job(
            "job-not-started",
            valid_result(sample_id),
        )


def test_processing_job_can_fail(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-fail",
    )

    start_reconciliation_job(
        "job-fail"
    )

    result = fail_reconciliation_job(
        "job-fail",
        "LM Studio unavailable",
    )

    assert result["status"] == "failed"
    assert result["attempt_count"] == 1
    assert result["last_error"] == (
        "LM Studio unavailable"
    )
    assert result["completed_at"] is not None


def test_pending_job_cannot_fail(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-not-processing",
    )

    with pytest.raises(
        ValueError,
        match="processing job",
    ):
        fail_reconciliation_job(
            "job-not-processing",
            "failure",
        )


def test_failed_job_can_be_retried(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-retry",
    )

    start_reconciliation_job(
        "job-retry"
    )

    fail_reconciliation_job(
        "job-retry",
        "Temporary failure",
    )

    result = retry_reconciliation_job(
        "job-retry"
    )

    assert result["status"] == "pending"
    assert result["attempt_count"] == 1
    assert result["started_at"] is None
    assert result["completed_at"] is None
    assert result["last_error"] is None


def test_retried_job_increments_attempt_again(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-attempts",
    )

    first = start_reconciliation_job(
        "job-attempts"
    )

    assert first["attempt_count"] == 1

    fail_reconciliation_job(
        "job-attempts",
        "Temporary failure",
    )

    retry_reconciliation_job(
        "job-attempts"
    )

    second = start_reconciliation_job(
        "job-attempts"
    )

    assert second["attempt_count"] == 2


def test_completed_job_cannot_be_retried(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-done",
    )

    start_reconciliation_job(
        "job-done"
    )

    complete_reconciliation_job(
        "job-done",
        valid_result(sample_id),
    )

    with pytest.raises(
        ValueError,
        match="failed job",
    ):
        retry_reconciliation_job(
            "job-done"
        )


def test_get_job(
    test_database,
):
    create_sample_in_database()

    sample_id = get_sample_id(
        test_database
    )

    create_reconciliation_job(
        [sample_id],
        job_key="job-get",
    )

    result = get_reconciliation_job(
        "job-get"
    )

    assert result is not None
    assert result["job_key"] == "job-get"
    assert result["status"] == "pending"


def test_get_unknown_job_returns_none(
    test_database,
):
    assert (
        get_reconciliation_job(
            "does-not-exist"
        )
        is None
    )