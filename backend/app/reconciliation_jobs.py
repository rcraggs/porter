"""Spare-side reconciliation job queue service."""

from datetime import datetime, timedelta, timezone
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


DEFAULT_LEASE_MINUTES = 15
DEFAULT_MAX_ATTEMPTS = 3


def _utc_now() -> datetime:
    """Return the current UTC time."""

    return datetime.now(timezone.utc)


def create_reconciliation_job(
    sample_ids: list[int],
    *,
    job_key: str | None = None,
) -> dict:
    """Create a pending reconciliation job.

    The payload contains unmatched sample details and all confirmed
    songs currently available for matching.
    """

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

        songs = db.scalars(
            select(Song)
            .where(Song.status == "confirmed")
            .order_by(Song.id)
        ).all()

        song_records = [
            {
                "id": song.id,
                "title": song.title,
            }
            for song in songs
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

        return _job_to_dict(
            job
        )


def claim_reconciliation_job(
    worker_id: str,
    *,
    lease_minutes: int = DEFAULT_LEASE_MINUTES,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> dict | None:
    """Claim the oldest available reconciliation job.

    Expired claims are made available for retry. Returns ``None`` when
    no job is available.
    """

    if not worker_id.strip():
        raise ValueError(
            "worker_id must not be empty"
        )

    if lease_minutes <= 0:
        raise ValueError(
            "lease_minutes must be greater than zero"
        )

    if max_attempts <= 0:
        raise ValueError(
            "max_attempts must be greater than zero"
        )

    now = _utc_now()
    lease_expires_at = now + timedelta(
        minutes=lease_minutes
    )

    with SessionLocal() as db:
        try:
            claimed_jobs = db.scalars(
                select(ReconciliationJob).where(
                    ReconciliationJob.status == "claimed"
                )
            ).all()

            for expired_job in claimed_jobs:
                if (
                    expired_job.lease_expires_at is None
                    or _as_utc(
                        expired_job.lease_expires_at
                    ) > now
                ):
                    continue

                if (
                    expired_job.attempt_count
                    >= max_attempts
                ):
                    expired_job.status = "failed"
                    expired_job.last_error = (
                        "Maximum attempts reached after "
                        "worker lease expired"
                    )
                else:
                    expired_job.status = "pending"

                expired_job.claimed_by = None
                expired_job.claimed_at = None
                expired_job.lease_expires_at = None
                        
            # Make expired-job state changes visible to the
            # following pending-job query.
            db.flush()

            job = db.scalar(
                select(ReconciliationJob)
                .where(
                    ReconciliationJob.status == "pending",
                    ReconciliationJob.attempt_count < max_attempts,
                )
                .order_by(
                    ReconciliationJob.created_at,
                    ReconciliationJob.id,
                )
                .limit(1)
            )
                

            job = db.scalar(
                select(ReconciliationJob)
                .where(
                    ReconciliationJob.status
                    == "pending",
                    ReconciliationJob.attempt_count
                    < max_attempts,
                )
                .order_by(
                    ReconciliationJob.created_at,
                    ReconciliationJob.id,
                )
                .limit(1)
            )

            if job is None:
                db.commit()
                return None

            job.status = "claimed"
            job.claimed_by = worker_id
            job.claimed_at = now
            job.lease_expires_at = (
                lease_expires_at
            )
            job.attempt_count += 1
            job.last_error = None

            db.commit()
            db.refresh(job)

            return _job_to_dict(
                job
            )

        except Exception:
            db.rollback()
            raise


def complete_reconciliation_job(
    job_key: str,
    worker_id: str,
    result: dict,
) -> dict:
    """Validate a worker result and persist reviewable proposals."""

    now = _utc_now()

    with SessionLocal() as db:
        try:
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

            _validate_claimed_job(
                job,
                worker_id,
                now,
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
            job.completed_at = now
            job.claimed_by = None
            job.claimed_at = None
            job.lease_expires_at = None
            job.last_error = None

            db.commit()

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
    worker_id: str,
    error: str,
    *,
    retry: bool = True,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> dict:
    """Record a worker failure and optionally return the job to pending."""

    if not error.strip():
        raise ValueError(
            "error must not be empty"
        )

    with SessionLocal() as db:
        try:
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

            if job.status != "claimed":
                raise ValueError(
                    "Only a claimed job can be failed"
                )

            if job.claimed_by != worker_id:
                raise ValueError(
                    "Job is claimed by another worker"
                )

            should_retry = (
                retry
                and job.attempt_count
                < max_attempts
            )

            job.status = (
                "pending"
                if should_retry
                else "failed"
            )

            job.last_error = error
            job.claimed_by = None
            job.claimed_at = None
            job.lease_expires_at = None

            db.commit()
            db.refresh(job)

            return _job_to_dict(
                job
            )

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

        return _job_to_dict(
            job
        )


def _as_utc(value: datetime) -> datetime:
    """Treat database timestamps consistently as UTC."""

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)

def _validate_claimed_job(
    job: ReconciliationJob,
    worker_id: str,
    now: datetime,
) -> None:
    """Check that a worker may complete a claimed job."""

    if job.status != "claimed":
        raise ValueError(
            "Only a claimed job can be completed"
        )

    if job.claimed_by != worker_id:
        raise ValueError(
            "Job is claimed by another worker"
        )

    if (
        job.lease_expires_at is not None
        and _as_utc(job.lease_expires_at) < now
    ):
        raise ValueError(
            "The job lease has expired"
        )


def _job_to_dict(
    job: ReconciliationJob,
) -> dict:
    """Convert a job model into the worker-facing contract."""

    return {
        "job_key": job.job_key,
        "protocol_version": (
            job.protocol_version
        ),
        "status": job.status,
        "payload": job.payload,
        "attempt_count": job.attempt_count,
        "claimed_by": job.claimed_by,
        "created_at": job.created_at,
        "claimed_at": job.claimed_at,
        "lease_expires_at": (
            job.lease_expires_at
        ),
        "completed_at": job.completed_at,
        "last_error": job.last_error,
    }