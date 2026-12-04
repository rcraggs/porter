"""Database connection and ingest persistence functions."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import load_config
from app.paths import to_relative_library_path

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


def get_existing_content_hashes(
    content_hashes: set[str],
) -> set[str]:
    """Return hashes already stored in ingest history or existing samples."""
    if not content_hashes:
        return set()

    from app.models import ProcessedAudioHash, Sample

    with SessionLocal() as db:
        processed_hashes = set(
            db.scalars(
                select(ProcessedAudioHash.content_hash).where(
                    ProcessedAudioHash.content_hash.in_(content_hashes)
                )
            ).all()
        )
        sample_hashes = set(
            db.scalars(
                select(Sample.content_hash).where(
                    Sample.content_hash.in_(content_hashes)
                )
            ).all()
        )
        return processed_hashes | sample_hashes


def persist_ingest_batch(
    files: list[dict],
) -> dict:
    """Persist a completed ingest batch as one transaction.

    Samples are identified primarily by SHA-256 content hash and
    secondarily by permanent path for legacy compatibility.
    """
    from app.models import ProcessedAudioHash, RecordingSession, Sample

    created_sessions = 0
    created_samples = 0
    existing_samples = 0

    with SessionLocal() as db:
        try:
            session_cache = {}
            seen_hashes: set[str] = set()

            for item in files:
                content_hash = item["content_hash"]

                if content_hash in seen_hashes:
                    existing_samples += 1
                    continue

                processed = db.scalar(
                    select(ProcessedAudioHash).where(
                        ProcessedAudioHash.content_hash == content_hash
                    )
                )
                existing_sample = db.scalar(
                    select(Sample).where(
                        Sample.content_hash == content_hash
                    )
                )

                if processed is not None or existing_sample is not None:
                    existing_samples += 1
                    seen_hashes.add(content_hash)
                    continue

                stored_path = to_relative_library_path(item["path"])
                processed = ProcessedAudioHash(
                    content_hash=content_hash,
                    first_path=stored_path,
                )
                db.add(processed)

                session_code = item["session_id"]
                recording_session = session_cache.get(session_code)
                if recording_session is None:
                    recording_session = db.scalar(
                        select(RecordingSession).where(
                            RecordingSession.session_id == session_code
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
                    session_cache[session_code] = recording_session

                bpm_analysis_error = item.get(
                    "bpm_analysis_error",
                    item.get("analysis_error"),
                )
                db.add(
                    Sample(
                        filename=item["filename"],
                        content_hash=content_hash,
                        path=stored_path,
                        created_at=item["created_at"],
                        session_id=recording_session.id,
                        duration_seconds=item.get("duration_seconds"),
                        bpm=(
                            item.get("bpm")
                            if bpm_analysis_error is None
                            and item.get("bpm") is not None
                            else None
                        ),
                        beat_confidence=(
                            item.get("beat_confidence")
                            if bpm_analysis_error is None
                            and item.get("bpm") is not None
                            else None
                        ),
                        bpm_source=(
                            "analysis"
                            if bpm_analysis_error is None
                            and item.get("bpm") is not None
                            else None
                        ),
                        time_signature=None,
                        loudness_lufs=item.get("loudness_lufs"),
                        analysis_error=bpm_analysis_error,
                    )
                )
                seen_hashes.add(content_hash)
                created_samples += 1

            db.commit()
        except Exception:
            db.rollback()
            raise

    return {
        "created_sessions": created_sessions,
        "created_samples": created_samples,
        "existing_samples": existing_samples,
    }
