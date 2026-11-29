"""Web routes for the music-samples application."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Sample, SampleTag, Song, SongTag, Tag, TagCategory

app = FastAPI(title="Music Samples")


class TagSelectionUpdate(BaseModel):
    tag_ids: list[int]


class SampleUpdate(BaseModel):
    title: str | None = None


class SampleSongUpdate(BaseModel):
    song_id: int | None


class CreateSongGroupRequest(BaseModel):
    sample_ids: list[int]


class SongUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    bpm: float | None = None


def _get_tags(db, association, entity_column, entity_id: int) -> list[dict]:
    rows = db.execute(
        select(Tag, TagCategory)
        .join(association, association.tag_id == Tag.id)
        .join(TagCategory, Tag.category_id == TagCategory.id)
        .where(entity_column == entity_id)
        .order_by(TagCategory.sort_order, Tag.sort_order, Tag.name)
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


def get_sample_tags(db, sample_id: int) -> list[dict]:
    return _get_tags(db, SampleTag, SampleTag.sample_id, sample_id)


def get_song_tags(db, song_id: int) -> list[dict]:
    return _get_tags(db, SongTag, SongTag.song_id, song_id)


def serialise_song(db, song: Song) -> dict:
    return {
        "id": song.id,
        "title": song.title,
        "status": song.status,
        "notes": song.notes,
        "bpm": song.bpm,
        "created_at": song.created_at.isoformat() if song.created_at else None,
        "tags": get_song_tags(db, song.id),
    }


def serialise_sample(db, sample: Sample) -> dict:
    return {
        "id": sample.id,
        "filename": sample.filename,
        "title": sample.title,
        "created_at": sample.created_at,
        "tags": get_sample_tags(db, sample.id),
        "session": (
            sample.recording_session.session_id
            if sample.recording_session
            else None
        ),
        "song": serialise_song(db, sample.song) if sample.song else None,
        "duration_seconds": sample.duration_seconds,
        "music_start_seconds": sample.music_start_seconds,
        "bpm": sample.bpm,
        "beat_confidence": sample.beat_confidence,
        "time_signature": sample.time_signature,
        "time_signature_confidence": sample.time_signature_confidence,
        "version": sample.version,
        "analysis_error": sample.analysis_error,
        "audio_url": f"/samples/{sample.id}/audio",
    }


def _validate_tag_selection(
    db,
    category_id: int,
    tag_ids: list[int],
    *,
    entity_type: str,
) -> TagCategory:
    category = db.get(TagCategory, category_id)
    if category is None or not category.active:
        raise HTTPException(status_code=404, detail="Tag category not found")
    if entity_type == "sample" and not category.applies_to_samples:
        raise HTTPException(
            status_code=422,
            detail="Tag category does not apply to samples",
        )
    if entity_type == "song" and not category.applies_to_songs:
        raise HTTPException(
            status_code=422,
            detail="Tag category does not apply to songs",
        )
    if category.selection_mode == "single" and len(tag_ids) > 1:
        raise HTTPException(
            status_code=422,
            detail=f"{category.name} allows only one selected tag",
        )
    if not tag_ids:
        return category

    tags = list(db.scalars(select(Tag).where(Tag.id.in_(tag_ids))).all())
    found_ids = {tag.id for tag in tags}
    missing_ids = [tag_id for tag_id in tag_ids if tag_id not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=422,
            detail={"message": "Unknown tag IDs", "tag_ids": missing_ids},
        )
    invalid_ids = [
        tag.id
        for tag in tags
        if tag.category_id != category_id or not tag.active
    ]
    if invalid_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Tags do not belong to this active category",
                "tag_ids": invalid_ids,
            },
        )
    return category


def _replace_tags(
    db,
    association,
    entity_column,
    entity_id: int,
    category_id: int,
    tag_ids: list[int],
) -> None:
    existing = list(
        db.scalars(
            select(association)
            .join(Tag, association.tag_id == Tag.id)
            .where(
                entity_column == entity_id,
                Tag.category_id == category_id,
            )
        ).all()
    )
    for assignment in existing:
        db.delete(assignment)
    for tag_id in tag_ids:
        values = {entity_column.key: entity_id, "tag_id": tag_id}
        db.add(association(**values))


@app.get("/tag-categories")
def get_tag_categories() -> list[dict]:
    with SessionLocal() as db:
        categories = db.scalars(
            select(TagCategory)
            .where(TagCategory.active.is_(True))
            .order_by(TagCategory.sort_order, TagCategory.name)
        ).all()
        return [
            {
                "id": category.id,
                "name": category.name,
                "selection_mode": category.selection_mode,
                "applies_to_samples": category.applies_to_samples,
                "applies_to_songs": category.applies_to_songs,
                "tags": [
                    {"id": tag.id, "name": tag.name}
                    for tag in db.scalars(
                        select(Tag)
                        .where(
                            Tag.category_id == category.id,
                            Tag.active.is_(True),
                        )
                        .order_by(Tag.sort_order, Tag.name)
                    ).all()
                ],
            }
            for category in categories
        ]


@app.put("/samples/{sample_id}/tags/{category_id}")
def update_sample_tags(
    sample_id: int,
    category_id: int,
    update: TagSelectionUpdate,
) -> dict:
    tag_ids = list(dict.fromkeys(update.tag_ids))
    with SessionLocal() as db:
        if db.get(Sample, sample_id) is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        _validate_tag_selection(db, category_id, tag_ids, entity_type="sample")
        _replace_tags(
            db,
            SampleTag,
            SampleTag.sample_id,
            sample_id,
            category_id,
            tag_ids,
        )
        db.commit()
        return {
            "sample_id": sample_id,
            "category_id": category_id,
            "tag_ids": tag_ids,
        }


@app.put("/songs/{song_id}/tags/{category_id}")
def update_song_tags(
    song_id: int,
    category_id: int,
    update: TagSelectionUpdate,
) -> dict:
    tag_ids = list(dict.fromkeys(update.tag_ids))
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")
        _validate_tag_selection(db, category_id, tag_ids, entity_type="song")
        _replace_tags(
            db,
            SongTag,
            SongTag.song_id,
            song_id,
            category_id,
            tag_ids,
        )
        db.commit()
        db.refresh(song)
        return serialise_song(db, song)


@app.patch("/samples/{sample_id}")
def update_sample(sample_id: int, update: SampleUpdate) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if "title" in update.model_fields_set:
            sample.title = update.title.strip() if update.title else None
        db.commit()
        db.refresh(sample)
        return {
            "id": sample.id,
            "title": sample.title,
            "filename": sample.filename,
        }


@app.patch("/samples/{sample_id}/song")
def assign_sample_to_song(sample_id: int, update: SampleSongUpdate) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if update.song_id is not None and db.get(Song, update.song_id) is None:
            raise HTTPException(status_code=404, detail="Song not found")
        sample.song_id = update.song_id
        db.commit()
        db.refresh(sample)
        return {"id": sample.id, "song_id": sample.song_id}


@app.patch("/songs/{song_id}")
def update_song(song_id: int, update: SongUpdate) -> dict:
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")
        fields_set = update.model_fields_set
        if "title" in fields_set:
            title = update.title.strip() if update.title else ""
            if not title:
                raise HTTPException(
                    status_code=400,
                    detail="Song title cannot be empty",
                )
            song.title = title
        if "notes" in fields_set:
            song.notes = update.notes.strip() if update.notes else None
        if "bpm" in fields_set:
            if update.bpm is not None and update.bpm <= 0:
                raise HTTPException(
                    status_code=400,
                    detail="BPM must be greater than zero",
                )
            song.bpm = update.bpm
        db.commit()
        db.refresh(song)
        return serialise_song(db, song)


@app.get("/songs")
def get_songs() -> list[dict]:
    with SessionLocal() as db:
        songs = db.scalars(
            select(Song).order_by(Song.created_at.desc(), Song.id.desc())
        ).all()
        return [serialise_song(db, song) for song in songs]


@app.get("/songs/{song_id}")
def get_song(song_id: int) -> dict:
    """Return one song and all samples currently assigned to it."""

    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")

        samples = db.scalars(
            select(Sample)
            .where(Sample.song_id == song_id)
            .order_by(Sample.created_at.desc(), Sample.id.desc())
        ).all()

        return {
            "song": serialise_song(db, song),
            "samples": [serialise_sample(db, sample) for sample in samples],
        }



QUALITY_POINTS = {
    "Great": 20,
    "Good": 14,
    "OK": 7,
}


def _tag_names(tags: list[dict], category: str) -> set[str]:
    return {
        tag["name"]
        for tag in tags
        if tag["category"] == category
    }


def _bpm_score(song_bpm: float | None, sample_bpm: float | None) -> tuple[int, str | None]:
    if song_bpm is None or sample_bpm is None or song_bpm <= 0 or sample_bpm <= 0:
        return 0, None

    candidates = [sample_bpm, sample_bpm * 2, sample_bpm / 2]
    closest = min(abs(candidate - song_bpm) for candidate in candidates)
    relative = closest / song_bpm

    if relative <= 0.02:
        return 30, "BPM +30"
    if relative <= 0.05:
        return 24, "BPM +24"
    if relative <= 0.10:
        return 15, "BPM +15"
    if relative <= 0.15:
        return 7, "BPM +7"
    return 0, None


def _score_candidate(song: Song, song_tags: list[dict], sample: Sample, sample_tags: list[dict]) -> dict:
    score = 0
    reasons: list[str] = []

    bpm_points, bpm_reason = _bpm_score(song.bpm, sample.bpm)
    score += bpm_points
    if bpm_reason:
        reasons.append(bpm_reason)

    song_purposes = _tag_names(song_tags, "Purpose")
    sample_purposes = _tag_names(sample_tags, "Purpose")
    if not sample_purposes:
        score += 10
        reasons.append("No Purpose +10")
    else:
        missing = sample_purposes - song_purposes
        if missing:
            score += 15
            reasons.append(f"Missing Purpose +15 ({', '.join(sorted(missing))})")
        else:
            score += 3
            reasons.append("Purpose already represented +3")

    quality = _tag_names(sample_tags, "Quality")
    if quality:
        best_quality = max(
            quality,
            key=lambda name: QUALITY_POINTS.get(name, 0),
        )
        points = QUALITY_POINTS.get(best_quality, 0)
    else:
        best_quality = None
        points = 5

    score += points
    if best_quality:
        reasons.append(f"{best_quality} quality +{points}")
    else:
        reasons.append("No Quality +5")

    song_moods = _tag_names(song_tags, "Mood")
    sample_moods = _tag_names(sample_tags, "Mood")
    shared_moods = song_moods & sample_moods
    if shared_moods:
        mood_points = min(15, 8 + (len(shared_moods) - 1) * 4)
        score += mood_points
        reasons.append(
            f"Shared Mood +{mood_points} ({', '.join(sorted(shared_moods))})"
        )

    shared_other = {
        (tag["category"], tag["name"])
        for tag in sample_tags
        if tag["category"] not in {"Purpose", "Quality", "Mood", "Sample Status"}
    } & {
        (tag["category"], tag["name"])
        for tag in song_tags
        if tag["category"] not in {"Purpose", "Quality", "Mood", "Song Status"}
    }
    if shared_other:
        other_points = min(10, len(shared_other) * 5)
        score += other_points
        reasons.append(f"Shared tags +{other_points}")

    sample_status = _tag_names(sample_tags, "Sample Status")
    if "Pinned" in sample_status:
        score += 8
        reasons.append("Pinned +8")

    if sample.song_id is None:
        score += 5
        reasons.append("Unassigned +5")

    return {
        "score": score,
        "score_reasons": reasons,
    }


@app.get("/songs/{song_id}/candidates")
def get_song_candidates(song_id: int) -> dict:
    """Return samples that are not currently assigned to this song."""

    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")

        candidates = db.scalars(
            select(Sample)
            .where(
                (Sample.song_id.is_(None))
                | (Sample.song_id != song_id)
            )
            .order_by(
                Sample.song_id.is_not(None),
                Sample.created_at.desc(),
                Sample.id.desc(),
            )
        ).all()

        song_tags = get_song_tags(db, song.id)
        scored_candidates = []

        for sample in candidates:
            sample_data = serialise_sample(db, sample)
            scoring = _score_candidate(
                song,
                song_tags,
                sample,
                sample_data["tags"],
            )
            sample_data.update(scoring)
            scored_candidates.append(sample_data)

        scored_candidates.sort(
            key=lambda item: (
                -item["score"],
                item["song"] is not None,
                item["filename"].lower(),
            )
        )

        return {
            "song_id": song_id,
            "samples": scored_candidates,
        }


@app.post("/songs/from-sample/{sample_id}")
def create_song_from_sample(sample_id: int) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if sample.song_id is not None:
            raise HTTPException(
                status_code=409,
                detail="Sample already belongs to a song",
            )
        title = Path(sample.filename).stem.strip() or "Untitled"
        song = Song(title=title, status="provisional")
        db.add(song)
        db.flush()
        sample.song_id = song.id
        db.commit()
        db.refresh(song)
        return {
            "song": serialise_song(db, song),
            "sample_id": sample.id,
        }


@app.post("/songs/from-samples")
def create_song_from_samples(request: CreateSongGroupRequest) -> dict:
    unique_ids = list(dict.fromkeys(request.sample_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least two samples are required",
        )
    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample).where(Sample.id.in_(unique_ids))
        ).all()
        if len(samples) != len(unique_ids):
            raise HTTPException(
                status_code=404,
                detail="One or more samples were not found",
            )
        song = Song(title="Untitled", status="provisional")
        db.add(song)
        db.flush()
        for sample in samples:
            sample.song_id = song.id
        db.commit()
        db.refresh(song)
        return {
            "song": serialise_song(db, song),
            "sample_ids": unique_ids,
        }


@app.get("/samples")
def get_samples() -> list[dict]:
    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample).order_by(
                Sample.created_at.desc(),
                Sample.id.desc(),
            )
        ).all()
        return [serialise_sample(db, sample) for sample in samples]


@app.get("/samples/{sample_id}/audio")
def get_sample_audio(
    sample_id: int,
    range_header: str | None = Header(default=None, alias="Range"),
):
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        path = Path(sample.path)

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Audio file not found")

    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    file_size = path.stat().st_size

    if range_header is None:
        return FileResponse(
            path,
            media_type=media_type,
            headers={"Accept-Ranges": "bytes"},
        )

    if not range_header.startswith("bytes="):
        raise HTTPException(status_code=416, detail="Invalid Range header")

    try:
        start_text, end_text = range_header.removeprefix("bytes=").split("-", 1)
        start = int(start_text) if start_text else 0
        end = int(end_text) if end_text else file_size - 1
    except (ValueError, TypeError):
        raise HTTPException(status_code=416, detail="Invalid Range header")

    if start < 0 or end < start or start >= file_size:
        raise HTTPException(
            status_code=416,
            detail="Requested range not satisfiable",
        )

    end = min(end, file_size - 1)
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
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(length),
        },
    )
