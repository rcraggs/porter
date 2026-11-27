from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.reconciliation_jobs as jobs
from app.database import Base, persist_ingest_batch
from app.models import (
    ReconciliationJob,
    ReconciliationProposal,
    Sample,
    Song,
)
from app.reconciliation_jobs import (
    claim_reconciliation_job,
    complete_reconciliation_job,
    create_reconciliation_job,
    fail_reconciliation_job,
    get_reconciliation_job,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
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

    yield TestSessionLocal

    Base.metadata.drop_all(engine)
    engine.dispose()


def make_sample(
    filename="sample.mp3",
    path="/music/sample.mp3",
):
    return {
        "filename": filename,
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
        "music_start_seconds": 0.0,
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


def valid_result(sample_id):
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


def test_create_job(test_database):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

    result = create_reconciliation_job(
        [sample.id],
        job_key="job-create",
    )

    assert result["job_key"] == "job-create"
    assert result["status"] == "pending"
    assert result["attempt_count"] == 0

    assert result["payload"]["files"] == [
        {
            "file_id": sample.id,
            "session_id": "session-001",
            "filename": "sample.mp3",
        }
    ]


def test_job_contains_confirmed_songs(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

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

        sample_id = sample.id
        confirmed_id = confirmed.id

    result = create_reconciliation_job(
        [sample_id],
        job_key="job-songs",
    )

    assert result["payload"]["existing_songs"] == [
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


def test_claim_job(test_database):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-claim",
    )

    result = claim_reconciliation_job(
        "m5-worker",
    )

    assert result["job_key"] == "job-claim"
    assert result["status"] == "claimed"
    assert result["claimed_by"] == "m5-worker"
    assert result["attempt_count"] == 1
    assert result["claimed_at"] is not None
    assert result["lease_expires_at"] is not None


def test_claim_returns_none_when_queue_empty(
    test_database,
):
    assert (
        claim_reconciliation_job(
            "m5-worker"
        )
        is None
    )


def test_complete_job_creates_proposal(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-complete",
    )

    claim_reconciliation_job(
        "m5-worker"
    )

    result = complete_reconciliation_job(
        "job-complete",
        "m5-worker",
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

        # Reconciliation remains a proposal only.
        assert sample.song_id is None


def test_wrong_worker_cannot_complete_job(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(select(Sample))
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-owner",
    )

    claim_reconciliation_job(
        "m5-worker"
    )

    with pytest.raises(
        ValueError,
        match="another worker",
    ):
        complete_reconciliation_job(
            "job-owner",
            "other-worker",
            valid_result(sample_id),
        )


def test_failure_returns_job_to_pending(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(select(Sample))
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-retry",
    )

    claim_reconciliation_job(
        "m5-worker"
    )

    result = fail_reconciliation_job(
        "job-retry",
        "m5-worker",
        "Ollama unavailable",
        retry=True,
    )

    assert result["status"] == "pending"
    assert result["attempt_count"] == 1
    assert result["last_error"] == (
        "Ollama unavailable"
    )
    assert result["claimed_by"] is None


def test_failure_marks_job_failed_at_max_attempts(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(select(Sample))
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-fail",
    )

    claim_reconciliation_job(
        "m5-worker",
        max_attempts=1,
    )

    result = fail_reconciliation_job(
        "job-fail",
        "m5-worker",
        "Permanent failure",
        retry=True,
        max_attempts=1,
    )

    assert result["status"] == "failed"
    assert result["attempt_count"] == 1


def test_expired_job_can_be_claimed_again(
    test_database,
):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(select(Sample))
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-expired",
    )

    claim_reconciliation_job(
        "worker-one"
    )

    with test_database() as db:
        job = db.scalar(
            select(ReconciliationJob).where(
                ReconciliationJob.job_key
                == "job-expired"
            )
        )

        job.lease_expires_at = (
            datetime.now(timezone.utc)
            - timedelta(minutes=1)
        )

        db.commit()

    result = claim_reconciliation_job(
        "worker-two"
    )

    assert result["job_key"] == "job-expired"
    assert result["status"] == "claimed"
    assert result["claimed_by"] == "worker-two"
    assert result["attempt_count"] == 2


def test_get_job(test_database):
    create_sample_in_database()

    with test_database() as db:
        sample = db.scalar(select(Sample))
        sample_id = sample.id

    create_reconciliation_job(
        [sample_id],
        job_key="job-get",
    )

    result = get_reconciliation_job(
        "job-get"
    )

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