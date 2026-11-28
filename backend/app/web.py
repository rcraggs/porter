"""Web routes for the music-samples application."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import select

from app.database import SessionLocal
from app.models import (
    Sample,
    SampleTag,
    Song,
    Tag,
    TagCategory,
)

from pydantic import BaseModel

app = FastAPI(
    title="Music Samples",
)

class SampleTagsUpdate(BaseModel):
    tag_ids: list[int]

class SampleSongUpdate(BaseModel):
    song_id: int | None


def get_sample_tags(
    db,
    sample_id: int,
) -> list[dict]:
    rows = db.execute(
        select(Tag, TagCategory)
        .join(
            SampleTag,
            SampleTag.tag_id == Tag.id,
        )
        .join(
            TagCategory,
            Tag.category_id == TagCategory.id,
        )
        .where(
            SampleTag.sample_id == sample_id,
        )
        .order_by(
            TagCategory.sort_order,
            Tag.sort_order,
            Tag.name,
        )
    ).all()

    return [
        {
            "id": tag.id,
            "name": tag.name,
            "category_id": category.id,
            "category": category.name,
        }
        for tag, category in rows
    ]

@app.put("/samples/{sample_id}/tags/{category_id}")
def update_sample_tags(
    sample_id: int,
    category_id: int,
    update: SampleTagsUpdate,
) -> dict:
    """Replace a sample's tag selections for one category."""

    tag_ids = list(dict.fromkeys(update.tag_ids))

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)

        if sample is None:
            raise HTTPException(
                status_code=404,
                detail="Sample not found",
            )

        category = db.get(TagCategory, category_id)

        if category is None or not category.active:
            raise HTTPException(
                status_code=404,
                detail="Tag category not found",
            )

        if (
            category.selection_mode == "single"
            and len(tag_ids) > 1
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"{category.name} allows only "
                    "one selected tag"
                ),
            )

        tags = []

        if tag_ids:
            tags = list(
                db.scalars(
                    select(Tag).where(
                        Tag.id.in_(tag_ids)
                    )
                ).all()
            )

            found_ids = {
                tag.id
                for tag in tags
            }

            missing_ids = [
                tag_id
                for tag_id in tag_ids
                if tag_id not in found_ids
            ]

            if missing_ids:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "message": "Unknown tag IDs",
                        "tag_ids": missing_ids,
                    },
                )

            invalid_tags = [
                tag.id
                for tag in tags
                if (
                    tag.category_id != category_id
                    or not tag.active
                )
            ]

            if invalid_tags:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "message": (
                            "Tags do not belong to this "
                            "active category"
                        ),
                        "tag_ids": invalid_tags,
                    },
                )

        existing = list(
            db.scalars(
                select(SampleTag)
                .join(
                    Tag,
                    SampleTag.tag_id == Tag.id,
                )
                .where(
                    SampleTag.sample_id == sample_id,
                    Tag.category_id == category_id,
                )
            ).all()
        )

        for sample_tag in existing:
            db.delete(sample_tag)

        for tag_id in tag_ids:
            db.add(
                SampleTag(
                    sample_id=sample_id,
                    tag_id=tag_id,
                )
            )

        db.commit()

        return {
            "sample_id": sample_id,
            "category_id": category_id,
            "tag_ids": tag_ids,
        }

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

@app.get("/tag-categories")
def get_tag_categories() -> list[dict]:
    """Return active tag categories and their active tags."""

    with SessionLocal() as db:
        categories = db.scalars(
            select(TagCategory)
            .where(TagCategory.active.is_(True))
            .order_by(
                TagCategory.sort_order,
                TagCategory.name,
            )
        ).all()

        result = []

        for category in categories:
            tags = db.scalars(
                select(Tag)
                .where(
                    Tag.category_id == category.id,
                    Tag.active.is_(True),
                )
                .order_by(
                    Tag.sort_order,
                    Tag.name,
                )
            ).all()

            result.append(
                {
                    "id": category.id,
                    "name": category.name,
                    "selection_mode": category.selection_mode,
                    "tags": [
                        {
                            "id": tag.id,
                            "name": tag.name,
                        }
                        for tag in tags
                    ],
                }
            )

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
                "tags": get_sample_tags(db, sample.id),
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