"""Database connection and persistence functions."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import load_config


config = load_config()

DATABASE_URL = config["database"]["url"]


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {},
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""

    pass


def persist_processed_batch(
    files: list[dict],
) -> dict:
    """Persist processed recording sessions and samples.

    Existing samples are identified by their unique path and
    are not inserted again.

    The complete operation is committed as one transaction.
    """

    # Import here to avoid circular imports:
    # models.py imports Base from this file.
    from app.models import RecordingSession, Sample

    created_sessions = 0
    created_samples = 0
    skipped_samples = 0

    with SessionLocal() as db:
        try:
            session_cache = {}

            for item in files:
                session_code = item["session_id"]

                recording_session = session_cache.get(
                    session_code
                )

                if recording_session is None:
                    recording_session = db.scalar(
                        select(RecordingSession).where(
                            RecordingSession.session_id
                            == session_code
                        )
                    )

                    if recording_session is None:
                        recording_session = RecordingSession(
                            session_id=session_code,
                            started_at=item["created_at"],
                        )

                        db.add(recording_session)
                        db.flush()

                        created_sessions += 1

                    session_cache[
                        session_code
                    ] = recording_session

                existing_sample = db.scalar(
                    select(Sample).where(
                        Sample.path == item["path"]
                    )
                )

                if existing_sample is not None:
                    skipped_samples += 1
                    continue

                sample = Sample(
                    filename=item["filename"],
                    path=item["path"],
                    created_at=item["created_at"],
                    session_id=recording_session.id,
                    duration_seconds=item.get(
                        "duration_seconds"
                    ),
                    music_start_seconds=item.get(
                        "music_start_seconds"
                    ),
                    bpm=item.get(
                        "bpm"
                    ),
                    beat_confidence=item.get(
                        "beat_confidence"
                    ),
                    time_signature=item.get(
                        "time_signature"
                    ),
                    time_signature_confidence=item.get(
                        "time_signature_confidence"
                    ),
                    analysis_error=item.get(
                        "analysis_error"
                    ),
                )

                db.add(sample)

                created_samples += 1

            db.commit()

        except Exception:
            db.rollback()
            raise

    return {
        "created_sessions": created_sessions,
        "created_samples": created_samples,
        "skipped_samples": skipped_samples,
    }