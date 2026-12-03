from datetime import datetime, timezone
from hashlib import sha256

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.paths as paths
from app.database import (
    Base,
    get_existing_content_hashes,
    persist_ingest_batch,
)
from app.models import (
    ReconciliationJob,
    ReconciliationProposal,
    ProcessedAudioHash,
    RecordingSession,
    Sample,
    Song,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated SQLite database for each test."""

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
        paths,
        "load_config",
        lambda: {"storage": {"library": "/music"}},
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
        "content_hash": sha256(path.encode("utf-8")).hexdigest(),
        "path": path,
        "created_at": created_at,
        "session_id": session_id,
        "duration_seconds": 120.5,
        "bpm": 118.2,
        "beat_confidence": 3.7,
        "time_signature": "4/4",
        "time_signature_confidence": 0.72,
        "analysis_error": None,
    }


# ---------------------------------------------------------------------------
# Ingest persistence tests
# ---------------------------------------------------------------------------


def test_persist_ingest_batch_creates_session_and_sample(
    test_database,
):
    result = persist_ingest_batch(
        [make_sample()]
    )

    assert result == {
        "created_sessions": 1,
        "created_samples": 1,
        "existing_samples": 0,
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
        assert sample.path == "sample.wav"
        ledger = db.scalar(select(ProcessedAudioHash))
        assert ledger.first_path == "sample.wav"
        assert sample.duration_seconds == 120.5
        assert sample.bpm == 118.2
        assert sample.beat_confidence == 3.7
        assert sample.time_signature == "4/4"
        assert sample.time_signature_confidence == 0.72
        assert sample.analysis_error is None

        assert sample.session_id == recording_session.id
        assert sample.song_id is None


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

    result = persist_ingest_batch(files)

    assert result == {
        "created_sessions": 1,
        "created_samples": 2,
        "existing_samples": 0,
    }

    with test_database() as db:
        samples = db.scalars(
            select(Sample).order_by(Sample.id)
        ).all()

        assert len(samples) == 2
        assert samples[0].session_id == samples[1].session_id


def test_different_sessions_create_different_database_sessions(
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

    result = persist_ingest_batch(files)

    assert result["created_sessions"] == 2
    assert result["created_samples"] == 2

    with test_database() as db:
        session_count = db.scalar(
            select(
                func.count(RecordingSession.id)
            )
        )

        assert session_count == 2


def test_repeated_batch_does_not_duplicate_samples(
    test_database,
):
    files = [make_sample()]

    first_result = persist_ingest_batch(files)
    second_result = persist_ingest_batch(files)

    assert first_result == {
        "created_sessions": 1,
        "created_samples": 1,
        "existing_samples": 0,
    }

    assert second_result == {
        "created_sessions": 0,
        "created_samples": 0,
        "existing_samples": 1,
    }

    with test_database() as db:
        sample_count = db.scalar(
            select(func.count(Sample.id))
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

    persist_ingest_batch([sample])

    with test_database() as db:
        stored_sample = db.scalar(
            select(Sample)
        )

        assert stored_sample.bpm is None
        assert stored_sample.beat_confidence is None
        assert stored_sample.time_signature is None
        assert stored_sample.time_signature_confidence is None
        assert stored_sample.analysis_error == (
            "RuntimeError: cannot decode"
        )


def test_existing_sample_is_not_modified(
    test_database,
):
    persist_ingest_batch(
        [make_sample()]
    )

    changed = make_sample()
    changed["bpm"] = 999.0

    result = persist_ingest_batch(
        [changed]
    )

    assert result["existing_samples"] == 1

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        assert sample.bpm == 118.2


def test_transaction_rolls_back_on_invalid_input(
    test_database,
):
    files = [
        make_sample(
            filename="good.wav",
            path="/music/good.wav",
        ),
        {
            "filename": "bad.wav",
            "path": "/music/bad.wav",
        },
    ]

    with pytest.raises(KeyError):
        persist_ingest_batch(files)

    with test_database() as db:
        sample_count = db.scalar(
            select(func.count(Sample.id))
        )

        session_count = db.scalar(
            select(func.count(RecordingSession.id))
        )

        assert sample_count == 0
        assert session_count == 0


def test_empty_batch_changes_nothing(
    test_database,
):
    result = persist_ingest_batch([])

    assert result == {
        "created_sessions": 0,
        "created_samples": 0,
        "existing_samples": 0,
    }


def test_same_hash_with_different_path_is_not_duplicated(test_database):
    first = make_sample(path="/music/original.wav")
    second = make_sample(
        filename="renamed.wav",
        path="/music/renamed.wav",
    )
    second["content_hash"] = first["content_hash"]

    first_result = persist_ingest_batch([first])
    second_result = persist_ingest_batch([second])

    assert first_result["created_samples"] == 1
    assert second_result["existing_samples"] == 1
    with test_database() as db:
        assert db.scalar(select(func.count(Sample.id))) == 1


def test_duplicate_hashes_in_same_batch_create_one_sample(test_database):
    first = make_sample(path="/music/one.wav")
    second = make_sample(path="/music/two.wav")
    second["content_hash"] = first["content_hash"]

    result = persist_ingest_batch([first, second])

    assert result == {
        "created_sessions": 1,
        "created_samples": 1,
        "existing_samples": 1,
    }


def test_samples_can_share_content_hash_and_path(test_database):
    with test_database() as db:
        first = Sample(
            filename="one.wav",
            content_hash="a" * 64,
            path="/music/shared.wav",
            created_at=datetime.now(timezone.utc),
        )
        second = Sample(
            filename="two.wav",
            content_hash="a" * 64,
            path="/music/shared.wav",
            created_at=datetime.now(timezone.utc),
        )
        db.add_all([first, second])
        db.commit()

        samples = db.scalars(
            select(Sample).order_by(Sample.id)
        ).all()
        assert len(samples) == 2
        assert samples[0].content_hash == samples[1].content_hash
        assert samples[0].path == samples[1].path


def test_processed_audio_hash_is_unique_at_database_level(test_database):
    with test_database() as db:
        first = ProcessedAudioHash(
            content_hash="a" * 64,
            first_path="/music/one.wav",
        )
        second = ProcessedAudioHash(
            content_hash="a" * 64,
            first_path="/music/two.wav",
        )
        db.add_all([first, second])

        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_existing_content_hashes_are_read_from_ledger(
    test_database,
    monkeypatch,
):
    content_hash = "b" * 64

    with test_database() as db:
        db.add(
            ProcessedAudioHash(
                content_hash=content_hash,
                first_path="/music/sample.wav",
            )
        )
        db.commit()

    monkeypatch.setattr(database, "SessionLocal", test_database)

    assert get_existing_content_hashes(
        {content_hash, "c" * 64}
    ) == {content_hash}


# ---------------------------------------------------------------------------
# Reconciliation model tests
# ---------------------------------------------------------------------------


def test_reconciliation_job_defaults(
    test_database,
):
    with test_database() as db:
        job = ReconciliationJob(
            job_key="job-001",
            payload={
                "files": [
                    {
                        "file_id": 1,
                        "filename": "sample.mp3",
                    }
                ]
            },
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        assert job.status == "pending"
        assert job.protocol_version == "1"
        assert job.attempt_count == 0
        assert job.raw_result is None
        assert job.started_at is None
        assert job.completed_at is None
        assert job.last_error is None
        assert job.created_at is not None


def test_reconciliation_job_stores_json_payload(
    test_database,
):
    payload = {
        "files": [
            {
                "file_id": 1,
                "filename": "Poster Child Piano.mp3",
            }
        ],
        "songs": [
            {
                "song_id": 4,
                "title": "Poster Child",
            }
        ],
    }

    with test_database() as db:
        job = ReconciliationJob(
            job_key="job-002",
            payload=payload,
        )

        db.add(job)
        db.commit()

        stored = db.scalar(
            select(ReconciliationJob).where(
                ReconciliationJob.job_key == "job-002"
            )
        )

        assert stored.payload == payload


def test_proposal_links_job_and_sample(
    test_database,
):
    persist_ingest_batch(
        [make_sample()]
    )

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        job = ReconciliationJob(
            job_key="job-003",
            payload={"files": []},
        )

        db.add(job)
        db.flush()

        proposal = ReconciliationProposal(
            job_id=job.id,
            sample_id=sample.id,
            proposal_type="new_song",
            proposed_title="Test Song",
            proposed_group_key="group-1",
            confidence="high",
            purpose=["chorus"],
            content=[],
            variant=[],
            version="V1",
        )

        db.add(proposal)
        db.commit()

        stored = db.scalar(
            select(ReconciliationProposal)
        )

        assert stored.job_id == job.id
        assert stored.sample_id == sample.id
        assert stored.proposal_type == "new_song"
        assert stored.proposed_title == "Test Song"
        assert stored.confidence == "high"
        assert stored.purpose == ["chorus"]
        assert stored.version == "V1"
        assert stored.review_status == "pending"


def test_proposal_can_reference_existing_song(
    test_database,
):
    persist_ingest_batch(
        [make_sample()]
    )

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        song = Song(
            title="Existing Song",
            status="confirmed",
        )

        job = ReconciliationJob(
            job_key="job-004",
            payload={"files": []},
        )

        db.add_all([song, job])
        db.flush()

        proposal = ReconciliationProposal(
            job_id=job.id,
            sample_id=sample.id,
            proposal_type="existing_song",
            proposed_song_id=song.id,
            confidence="high",
            purpose=[],
            content=[],
            variant=[],
        )

        db.add(proposal)
        db.commit()

        assert proposal.proposed_song_id == song.id

        # Proposal does not modify the authoritative assignment.
        assert sample.song_id is None


def test_unassigned_proposal_does_not_assign_song(
    test_database,
):
    persist_ingest_batch(
        [make_sample()]
    )

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        job = ReconciliationJob(
            job_key="job-005",
            payload={"files": []},
        )

        db.add(job)
        db.flush()

        proposal = ReconciliationProposal(
            job_id=job.id,
            sample_id=sample.id,
            proposal_type="unassigned",
            reason="Insufficient filename evidence",
            purpose=[],
            content=[],
            variant=[],
        )

        db.add(proposal)
        db.commit()

        assert proposal.proposed_song_id is None
        assert proposal.proposed_title is None
        assert proposal.reason == (
            "Insufficient filename evidence"
        )

        assert sample.song_id is None


def test_only_one_proposal_per_job_and_sample(
    test_database,
):
    persist_ingest_batch(
        [make_sample()]
    )

    with test_database() as db:
        sample = db.scalar(
            select(Sample)
        )

        job = ReconciliationJob(
            job_key="job-006",
            payload={"files": []},
        )

        db.add(job)
        db.flush()

        first = ReconciliationProposal(
            job_id=job.id,
            sample_id=sample.id,
            proposal_type="unassigned",
            purpose=[],
            content=[],
            variant=[],
        )

        db.add(first)
        db.commit()

        duplicate = ReconciliationProposal(
            job_id=job.id,
            sample_id=sample.id,
            proposal_type="new_song",
            proposed_title="Duplicate",
            purpose=[],
            content=[],
            variant=[],
        )

        db.add(duplicate)

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()