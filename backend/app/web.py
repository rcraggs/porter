"""Web routes for the music-samples application."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import select

from app.database import SessionLocal
from app.models import MetadataOption, Sample, Song

from pydantic import BaseModel





app = FastAPI(
    title="Music Samples",
)

class SampleSongUpdate(BaseModel):
    song_id: int | None

class SampleUpdate(BaseModel):
    purpose: list[str]


@app.patch("/samples/{sample_id}")
def update_sample(
    sample_id: int,
    update: SampleUpdate,
) -> dict:
    """Update editable metadata for a sample."""

    purpose = list(
        dict.fromkeys(
            value.strip()
            for value in update.purpose
            if value.strip()
        )
    )

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)

        if sample is None:
            raise HTTPException(
                status_code=404,
                detail="Sample not found",
            )

        allowed_purposes = set(
            get_active_metadata_values(
                db,
                "purpose",
            )
        )

        invalid_purposes = [
            value
            for value in purpose
            if value not in allowed_purposes
        ]

        if invalid_purposes:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Invalid purpose values",
                    "values": invalid_purposes,
                },
            )

        sample.purpose = purpose

        db.commit()
        db.refresh(sample)

        return {
            "id": sample.id,
            "purpose": sample.purpose or [],
        }

def get_active_metadata_values(
    db,
    category: str,
) -> list[str]:
    return list(
        db.scalars(
            select(MetadataOption.value)
            .where(
                MetadataOption.category == category,
                MetadataOption.active.is_(True),
            )
            .order_by(
                MetadataOption.sort_order,
                MetadataOption.value,
            )
        ).all()
    )
    
@app.patch("/samples/{sample_id}/song")
def assign_sample_to_song(
    sample_id: int,
    update: SampleSongUpdate,
) -> dict:
    """Assign a sample to a song, or unassign it."""

    with SessionLocal() as db:
        sample = db.get(
            Sample,
            sample_id,
        )

        if sample is None:
            raise HTTPException(
                status_code=404,
                detail="Sample not found",
            )

        if update.song_id is not None:
            song = db.get(
                Song,
                update.song_id,
            )

            if song is None:
                raise HTTPException(
                    status_code=404,
                    detail="Song not found",
                )

        sample.song_id = update.song_id

        db.commit()
        db.refresh(sample)

        return {
            "id": sample.id,
            "song_id": sample.song_id,
        }

@app.get("/metadata/options")
def get_metadata_options() -> dict[str, list[str]]:
    """Return active controlled-vocabulary options."""

    with SessionLocal() as db:
        options = db.scalars(
            select(MetadataOption)
            .where(MetadataOption.active.is_(True))
            .order_by(
                MetadataOption.category,
                MetadataOption.sort_order,
                MetadataOption.value,
            )
        ).all()

        result: dict[str, list[str]] = {}

        for option in options:
            result.setdefault(
                option.category,
                [],
            ).append(option.value)

        return result


@app.get("/samples/{sample_id}/audio")
def get_sample_audio(
    sample_id: int,
    range_header: str | None = Header(
        default=None,
        alias="Range",
    ),
):
    """Serve sample audio with HTTP Range support."""

    with SessionLocal() as db:
        sample = db.scalar(
            select(Sample).where(
                Sample.id == sample_id
            )
        )

        if sample is None:
            raise HTTPException(
                status_code=404,
                detail="Sample not found",
            )

        path = Path(sample.path)

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Audio file not found",
        )

    media_type = (
        mimetypes.guess_type(path.name)[0]
        or "application/octet-stream"
    )

    file_size = path.stat().st_size

    if range_header is None:
        return FileResponse(
            path,
            media_type=media_type,
            headers={
                "Accept-Ranges": "bytes",
            },
        )

    if not range_header.startswith("bytes="):
        raise HTTPException(
            status_code=416,
            detail="Invalid Range header",
        )

    try:
        range_value = range_header.removeprefix(
            "bytes="
        )

        start_text, end_text = range_value.split(
            "-",
            maxsplit=1,
        )

        start = (
            int(start_text)
            if start_text
            else 0
        )

        end = (
            int(end_text)
            if end_text
            else file_size - 1
        )

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=416,
            detail="Invalid Range header",
        )

    if (
        start < 0
        or end < start
        or start >= file_size
    ):
        raise HTTPException(
            status_code=416,
            detail="Requested range not satisfiable",
        )

    end = min(
        end,
        file_size - 1,
    )

    length = end - start + 1

    with path.open("rb") as file:
        file.seek(start)
        data = file.read(length)

    return Response(
        content=data,
        status_code=206,
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Range": (
                f"bytes {start}-{end}/{file_size}"
            ),
            "Content-Length": str(length),
        },
    )

@app.get("/samples")
def get_samples() -> list[dict]:
    """Return metadata for the Samples screen."""

    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample)
            .order_by(
                Sample.created_at.desc(),
                Sample.id.desc(),
            )
        ).all()

        return [
            {
                "id": sample.id,
                "filename": sample.filename,
                "created_at": sample.created_at,
                "session": (
                    sample.recording_session.session_id
                    if sample.recording_session
                    else None
                ),
                "song": (
                    {
                        "id": sample.song.id,
                        "title": sample.song.title,
                        "status": sample.song.status,
                    }
                    if sample.song
                    else None
                ),
                "duration_seconds": sample.duration_seconds,
                "music_start_seconds": sample.music_start_seconds,
                "bpm": sample.bpm,
                "beat_confidence": sample.beat_confidence,
                "time_signature": sample.time_signature,
                "time_signature_confidence": (
                    sample.time_signature_confidence
                ),
                "purpose": sample.purpose or [],
                "content": sample.content or [],
                "variant": sample.variant or [],
                "version": sample.version,
                "analysis_error": sample.analysis_error,
                "audio_url": (
                    f"/samples/{sample.id}/audio"
                ),
            }
            for sample in samples
        ]  

class CreateSongGroupRequest(BaseModel):
    sample_ids: list[int]


@app.post("/songs/from-samples")
def create_song_from_samples(
    request: CreateSongGroupRequest,
) -> dict:
    """Create a provisional song containing the supplied samples."""

    unique_ids = list(dict.fromkeys(request.sample_ids))

    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least two samples are required",
        )

    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample).where(
                Sample.id.in_(unique_ids)
            )
        ).all()

        if len(samples) != len(unique_ids):
            raise HTTPException(
                status_code=404,
                detail="One or more samples were not found",
            )

        # Temporary title until the group is named by the user
        # or subsequently reconciled.
        song = Song(
            title="Untitled",
            status="provisional",
        )

        db.add(song)
        db.flush()

        for sample in samples:
            sample.song_id = song.id

        db.commit()
        db.refresh(song)

        return {
            "song": {
                "id": song.id,
                "title": song.title,
                "status": song.status,
            },
            "sample_ids": unique_ids,
        }

class SongTitleUpdate(BaseModel):
    title: str


@app.patch("/songs/{song_id}")
def update_song_title(
    song_id: int,
    update: SongTitleUpdate,
) -> dict:
    title = update.title.strip()

    if not title:
        raise HTTPException(
            status_code=400,
            detail="Song title cannot be empty",
        )

    with SessionLocal() as db:
        song = db.get(Song, song_id)

        if song is None:
            raise HTTPException(
                status_code=404,
                detail="Song not found",
            )

        song.title = title
        db.commit()
        db.refresh(song)

        return {
            "id": song.id,
            "title": song.title,
            "status": song.status,
        }  