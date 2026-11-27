"""Web routes for the music-samples application."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Sample


app = FastAPI(
    title="Music Samples",
)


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