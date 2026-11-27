"""Spare-side reconciliation job queue service."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import delete, select

from app.database import SessionLocal
from app.models import (
    ReconciliationJob,
    ReconciliationProposal,
    Sample,
    Song,
)
from app.reconcile import (
    build_reconciliation_payload,
    reconciliation_result_to_proposals,
    validate_reconciliation_result,
)


def _utc_now() -> datetime:
    """Return the current UTC time."""

    return datetime.now(timezone.utc)


def create_reconciliation_job(
    sample_ids: list[int],
    *,
    job_key: str | None = None,
) -> dict:
    """Create a pending reconciliation job."""

    if not sample_ids:
        raise ValueError(
            "At least one sample ID is required"
        )

    if len(set(sample_ids)) != len(sample_ids):
        raise ValueError(
            "Sample IDs must not contain duplicates"
        )

    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample)
            .where(Sample.id.in_(sample_ids))
            .order_by(Sample.id)
        ).all()

        found_ids = {
            sample.id
            for sample in samples
        }

        missing_ids = sorted(
            set(sample_ids) - found_ids
        )

        if missing_ids:
            raise ValueError(
                "Unknown sample IDs: "
                + ", ".join(
                    str(sample_id)
                    for sample_id in missing_ids
                )
            )

        sample_records = []

        for sample in samples:
            if sample.recording_session is None:
                raise ValueError(
                    f"Sample {sample.id} has no recording session"
                )

            sample_records.append(
                {
                    "id": sample.id,
                    "filename": sample.filename,
                    "session_id": (
                        sample.recording_session.session_id
                    ),
                }
            )

        confirmed_songs = db.scalars(
            select(Song)
            .where(Song.status == "confirmed")
            .order_by(Song.id)
        ).all()

        song_records = [
            {
                "id": song.id,
                "title": song.title,
            }
            for song in confirmed_songs
        ]

        payload = build_reconciliation_payload(
            sample_records,
            song_records,
        )

        resolved_job_key = (
            job_key
            if job_key is not None
            else str(uuid4())
        )

        existing_job = db.scalar(
            select(ReconciliationJob).where(
                ReconciliationJob.job_key
                == resolved_job_key
            )
        )

        if existing_job is not None:
            raise ValueError(
                f"Job key already exists: {resolved_job_key}"
            )

        job = ReconciliationJob(
            job_key=resolved_job_key,
            protocol_version=payload[
                "protocol_version"
            ],
            status="pending",
            payload=payload,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        return _job_to_dict(job)


def get_next_pending_job() -> dict | None:
    """Return the oldest pending job without changing it."""

    with SessionLocal() as db:
        job = db.scalar(
            select(ReconciliationJob)
            .where(
                ReconciliationJob.status
                == "pending"
            )
            .order_by(
                ReconciliationJob.created_at,
                ReconciliationJob.id,
            )
            .limit(1)
        )

        if job is None:
            return None

        return _job_to_dict(job)


def start_reconciliation_job(
    job_key: str,
) -> dict:
    """Mark a pending or failed job as processing."""

    with SessionLocal() as db:
        try:
            job = _get_job_or_raise(
                db,
                job_key,
            )

            if job.status not in {
                "pending",
                "failed",
            }:
                raise ValueError(
                    "Only pending or failed jobs "
                    "can be started"
                )

            job.status = "processing"
            job.started_at = _utc_now()
            job.completed_at = None
            job.attempt_count += 1
            job.last_error = None

            db.commit()
            db.refresh(job)

            return _job_to_dict(job)

        except Exception:
            db.rollback()
            raise


def complete_reconciliation_job(
    job_key: str,
    result: dict,
) -> dict:
    """Validate a result and persist reviewable proposals."""

    with SessionLocal() as db:
        try:
            job = _get_job_or_raise(
                db,
                job_key,
            )

            if job.status != "processing":
                raise ValueError(
                    "Only a processing job can be completed"
                )

            validated_result = (
                validate_reconciliation_result(
                    result,
                    job.payload,
                )
            )

            proposal_data = (
                reconciliation_result_to_proposals(
                    validated_result
                )
            )

            db.execute(
                delete(
                    ReconciliationProposal
                ).where(
                    ReconciliationProposal.job_id
                    == job.id
                )
            )

            for item in proposal_data:
                proposal = ReconciliationProposal(
                    job_id=job.id,
                    sample_id=item["sample_id"],
                    proposal_type=item[
                        "proposal_type"
                    ],
                    proposed_song_id=item[
                        "proposed_song_id"
                    ],
                    proposed_title=item[
                        "proposed_title"
                    ],
                    proposed_group_key=item[
                        "proposed_group_key"
                    ],
                    confidence=item["confidence"],
                    purpose=item["purpose"],
                    content=item["content"],
                    variant=item["variant"],
                    version=item["version"],
                    reason=item["reason"],
                    review_status="pending",
                )

                db.add(proposal)

            job.status = "completed"
            job.raw_result = validated_result
            job.completed_at = _utc_now()
            job.last_error = None

            db.commit()
            db.refresh(job)

            return {
                "job_key": job.job_key,
                "status": job.status,
                "proposal_count": len(
                    proposal_data
                ),
            }

        except Exception:
            db.rollback()
            raise


def fail_reconciliation_job(
    job_key: str,
    error: str,
) -> dict:
    """Mark a processing job as failed."""

    if not error.strip():
        raise ValueError(
            "error must not be empty"
        )

    with SessionLocal() as db:
        try:
            job = _get_job_or_raise(
                db,
                job_key,
            )

            if job.status != "processing":
                raise ValueError(
                    "Only a processing job can be failed"
                )

            job.status = "failed"
            job.last_error = error
            job.completed_at = _utc_now()

            db.commit()
            db.refresh(job)

            return _job_to_dict(job)

        except Exception:
            db.rollback()
            raise


def retry_reconciliation_job(
    job_key: str,
) -> dict:
    """Return a failed job to pending."""

    with SessionLocal() as db:
        try:
            job = _get_job_or_raise(
                db,
                job_key,
            )

            if job.status != "failed":
                raise ValueError(
                    "Only a failed job can be retried"
                )

            job.status = "pending"
            job.started_at = None
            job.completed_at = None
            job.last_error = None

            db.commit()
            db.refresh(job)

            return _job_to_dict(job)

        except Exception:
            db.rollback()
            raise


def get_reconciliation_job(
    job_key: str,
) -> dict | None:
    """Return one reconciliation job."""

    with SessionLocal() as db:
        job = db.scalar(
            select(ReconciliationJob).where(
                ReconciliationJob.job_key
                == job_key
            )
        )

        if job is None:
            return None

        return _job_to_dict(job)


def _get_job_or_raise(
    db,
    job_key: str,
) -> ReconciliationJob:
    """Return a job or raise a clear error."""

    job = db.scalar(
        select(ReconciliationJob).where(
            ReconciliationJob.job_key
            == job_key
        )
    )

    if job is None:
        raise ValueError(
            f"Unknown reconciliation job: {job_key}"
        )

    return job


def _job_to_dict(
    job: ReconciliationJob,
) -> dict:
    """Convert a job into the application-facing contract."""

    return {
        "job_key": job.job_key,
        "protocol_version": (
            job.protocol_version
        ),
        "status": job.status,
        "payload": job.payload,
        "raw_result": job.raw_result,
        "attempt_count": job.attempt_count,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
        "last_error": job.last_error,
    }