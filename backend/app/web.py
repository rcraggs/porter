"""Web routes for the music-samples application."""

import mimetypes
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from threading import Lock, Thread
from pathlib import Path
from random import choice

from fastapi import APIRouter, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import delete, func, select

from app.config import load_config
from app.diagnostics import collect_diagnostics
from app.database import SessionLocal
from app.models import (
    ProcessedAudioHash,
    Sample,
    SampleTag,
    SampleSongMatchRejection,
    Song,
    SongTag,
    Tag,
    TagCategory,
)
from app.workflow import run_ingest_workflow
from app.tag_admin import router as tag_admin_router
from app.preview import PreviewRangeError, validate_preview_range
from app.paths import resolve_library_path
from app.membership_matching import score_membership
from app.creative_suggestions import time_signature_matches
from app.analyse import BPMWorkerError, analyse_bpm_batch


app = FastAPI(
    title="Music Samples",
    telemetry={
        "tracing": False,
        "metrics": False,
        "logs": False,
    },
)
api_router = APIRouter(prefix="/api")
app.include_router(tag_admin_router)


@api_router.get("/health")
def health() -> dict:
    """Return the active config, database and migration diagnostics."""
    return collect_diagnostics(validate=False)

_ingest_lock = Lock()
_ingest_state = {
    "status": "idle",
    "started_at": None,
    "finished_at": None,
    "workflow_status": None,
    "files_processed": 0,
    "sessions_created": 0,
    "samples_created": 0,
    "existing_samples": 0,
    "error": None,
}


def _ingest_snapshot() -> dict:
    with _ingest_lock:
        return dict(_ingest_state)


def _run_ingest_job() -> None:
    try:
        result = run_ingest_workflow(keep_source=False)
        persistence = result.persistence or {}
        with _ingest_lock:
            _ingest_state.update(
                status="completed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                workflow_status=str(result.status),
                files_processed=len(result.files),
                sessions_created=persistence.get("created_sessions", 0),
                samples_created=persistence.get("created_samples", 0),
                existing_samples=persistence.get("existing_samples", 0),
                error=None,
            )
    except Exception as exc:
        with _ingest_lock:
            _ingest_state.update(
                status="failed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                error=str(exc),
            )


@api_router.post("/ingest", status_code=202)
def start_ingest() -> dict:
    with _ingest_lock:
        if _ingest_state["status"] == "running":
            raise HTTPException(
                status_code=409,
                detail="An ingest is already running",
            )
        _ingest_state.update(
            status="running",
            started_at=datetime.now(timezone.utc).isoformat(),
            finished_at=None,
            workflow_status=None,
            files_processed=0,
            sessions_created=0,
            samples_created=0,
            existing_samples=0,
            error=None,
        )
        response = dict(_ingest_state)

    Thread(target=_run_ingest_job, daemon=True).start()
    return response


@api_router.get("/ingest/status")
def get_ingest_status() -> dict:
    return _ingest_snapshot()


class TagSelectionUpdate(BaseModel):
    tag_ids: list[int]


class SongOrderUpdate(BaseModel):
    ordered_ids: list[int]


class SampleUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    bpm: float | None = None
    time_signature: str | None = None
    preview_start_seconds: float | None = None
    preview_end_seconds: float | None = None

class SamplePreviewUpdate(BaseModel):
    start_seconds: float | None = None
    end_seconds: float | None = None

class SampleSongUpdate(BaseModel):
    song_id: int | None


class SongMetadataInheritanceRequest(BaseModel):
    bpm: bool = True
    time_signature: bool = True


class CreateSongGroupRequest(BaseModel):
    sample_ids: list[int]


SONG_BPM_VALUES = tuple(range(60, 201, 10))
SAMPLE_BPM_VALUES = SONG_BPM_VALUES
TIME_SIGNATURE_VALUES = ("4/4", "3/4", "6/8", "2/4", "Unknown")


def working_bpm(value: float | None) -> int | None:
    """Round an analysed BPM to the nearest 10 for matching."""
    if value is None:
        return None
    return int(round(value / 10.0) * 10)


class SongUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    shorthand_name: str | None = None
    short_name: str | None = None
    shorthand: str | None = None
    bpm: float | None = None
    time_signature: str | None = None
    status: str | None = None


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
            "color": category.color,
            "category": category.name,
        }
        for tag, category in rows
    ]


def get_sample_tags(db, sample_id: int) -> list[dict]:
    return _get_tags(db, SampleTag, SampleTag.sample_id, sample_id)


def get_song_tags(db, song_id: int) -> list[dict]:
    return _get_tags(db, SongTag, SongTag.song_id, song_id)


def _sample_status_names(db, sample_id: int) -> set[str]:
    rows = db.execute(
        select(Tag.name)
        .join(SampleTag, SampleTag.tag_id == Tag.id)
        .join(TagCategory, TagCategory.id == Tag.category_id)
        .where(
            SampleTag.sample_id == sample_id,
            TagCategory.name == "Sample Status",
        )
    ).all()
    return {row[0] for row in rows}


def _is_active_song_sample(db, sample: Sample) -> bool:
    return (
        sample.song_id is not None
        and not (_sample_status_names(db, sample.id) & {"Hidden", "Redundant"})
    )


def _normalize_song_order(db, song_id: int | None) -> None:
    if song_id is None:
        return
    samples = db.scalars(
        select(Sample)
        .where(Sample.song_id == song_id)
        .order_by(
            Sample.song_order.asc().nulls_last(),
            Sample.created_at.asc(),
            Sample.id.asc(),
        )
    ).all()

    active = [sample for sample in samples if _is_active_song_sample(db, sample)]
    active_ids = {sample.id for sample in active}
    for sample in samples:
        if sample.id not in active_ids:
            sample.song_order = None
    for position, sample in enumerate(active, start=1):
        sample.song_order = position


def serialise_song(db, song: Song) -> dict:
    return {
        "id": song.id,
        "title": song.title,
        "status": song.status,
        "notes": song.notes,
        "shorthand_name": song.shorthand_name,
        "short_name": song.shorthand_name,
        "shorthand": song.shorthand_name,
        "bpm": song.bpm,
        "time_signature": song.time_signature,
        "created_at": song.created_at.isoformat() if song.created_at else None,
        "tags": get_song_tags(db, song.id),
    }


def serialise_sample(db, sample: Sample) -> dict:
    return {
        "id": sample.id,
        "filename": sample.filename,
        "title": sample.title,
        "notes": sample.notes,
        "created_at": sample.created_at,
        "tags": get_sample_tags(db, sample.id),
        "session": (
            sample.recording_session.session_id
            if sample.recording_session
            else None
        ),
        "song": serialise_song(db, sample.song) if sample.song else None,
        "triaged_at": sample.triaged_at.isoformat() if sample.triaged_at else None,
        "reviewed": sample.reviewed,
        "allocation_status": sample.allocation_status,
        "song_order": sample.song_order,
        "duration_seconds": sample.duration_seconds,
        "loudness_lufs": sample.loudness_lufs,
        "preview_start_seconds": sample.preview_start_seconds,
        "preview_end_seconds": sample.preview_end_seconds,
        "bpm": sample.bpm,
        "beat_confidence": sample.beat_confidence,
        "bpm_source": sample.bpm_source,
        "time_signature": sample.time_signature,
        "version": sample.version,
        "analysis_error": sample.analysis_error,
        "audio_version": sample.content_hash,
        "audio_url": (
            f"/api/samples/{sample.id}/audio?v={sample.content_hash}"
            if sample.content_hash
            else f"/api/samples/{sample.id}/audio"
        ),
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


@api_router.get("/tag-categories")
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
                "color": category.color,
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


@api_router.put("/samples/{sample_id}/tags/{category_id}")
def update_sample_tags(
    sample_id: int,
    category_id: int,
    update: TagSelectionUpdate,
) -> dict:
    tag_ids = list(dict.fromkeys(update.tag_ids))
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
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
        db.flush()
        _normalize_song_order(db, sample.song_id)
        db.commit()
        return {
            "sample_id": sample_id,
            "category_id": category_id,
            "tag_ids": tag_ids,
        }


@api_router.put("/songs/{song_id}/tags/{category_id}")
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

@api_router.put("/samples/{sample_id}/preview")
def update_sample_preview(
    sample_id: int,
    update: SamplePreviewUpdate,
) -> dict:
    """Validate and persist one sample's explicit preview range."""

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)

        if sample is None:
            raise HTTPException(
                status_code=404,
                detail="Sample not found",
            )

        try:
            preview = validate_preview_range(
                start_seconds=update.start_seconds,
                end_seconds=update.end_seconds,
                duration_seconds=sample.duration_seconds,
            )
        except PreviewRangeError as exc:
            raise HTTPException(
                status_code=422,
                detail=exc.detail(),
            ) from exc

        preview_changed = (
            sample.preview_start_seconds != preview.start_seconds
            or sample.preview_end_seconds != preview.end_seconds
        )
        sample.preview_start_seconds = preview.start_seconds
        sample.preview_end_seconds = preview.end_seconds

        db.commit()
        db.refresh(sample)

        return serialise_sample(db, sample)

@api_router.patch("/samples/{sample_id}")
def update_sample(sample_id: int, update: SampleUpdate) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        fields_set = update.model_fields_set

        if "title" in fields_set:
            sample.title = update.title.strip() if update.title else None
        if "notes" in fields_set:
            sample.notes = update.notes.strip() if update.notes else None

        if "bpm" in fields_set:
            if (
                update.bpm is not None
                and update.bpm != sample.bpm
                and update.bpm not in SAMPLE_BPM_VALUES
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Sample BPM must be one of: "
                        + ", ".join(
                            str(value)
                            for value in SAMPLE_BPM_VALUES
                        )
                    ),
                )

            sample.bpm = update.bpm
            sample.beat_confidence = None
            sample.bpm_source = "manual" if update.bpm is not None else None

        if "time_signature" in fields_set:
            sample.time_signature = update.time_signature

        preview_fields = {
            "preview_start_seconds",
            "preview_end_seconds",
        }
        if fields_set & preview_fields:
            next_start = (
                update.preview_start_seconds
                if "preview_start_seconds" in fields_set
                else sample.preview_start_seconds
            )
            next_end = (
                update.preview_end_seconds
                if "preview_end_seconds" in fields_set
                else sample.preview_end_seconds
            )
            effective_start = (
                next_start
                if next_start is not None
                else 0.0
            )
            effective_end = (
                next_end
                if next_end is not None
                else sample.duration_seconds
            )

            if effective_start < 0:
                raise HTTPException(
                    status_code=400,
                    detail="Preview start must not be negative",
                )
            if effective_end is None:
                raise HTTPException(
                    status_code=400,
                    detail="Preview end requires a known sample duration",
                )
            if (
                sample.duration_seconds is not None
                and effective_end > sample.duration_seconds
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Preview end must not exceed sample duration",
                )
            if effective_end - effective_start < 0.25:
                raise HTTPException(
                    status_code=400,
                    detail="Preview must be at least 0.25 seconds long",
                )

            preview_changed = (
                sample.preview_start_seconds != next_start
                or sample.preview_end_seconds != next_end
            )
            sample.preview_start_seconds = next_start
            sample.preview_end_seconds = next_end


        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


@api_router.post("/samples/{sample_id}/confirm-bpm")
def confirm_sample_bpm(sample_id: int) -> dict:
    """Make the sample's current analysed BPM user-authoritative."""

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if sample.bpm is None:
            raise HTTPException(status_code=400, detail="Sample has no BPM to confirm")

        sample.bpm_source = "manual"
        sample.beat_confidence = None
        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


@api_router.post("/samples/{sample_id}/inherit-song-metadata")
def inherit_sample_song_metadata(sample_id: int, request: SongMetadataInheritanceRequest) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if sample.song_id is None or sample.song is None:
            raise HTTPException(status_code=400, detail="Sample does not belong to a song")
        if request.bpm and sample.song.bpm is not None:
            sample.bpm = sample.song.bpm
            sample.beat_confidence = None
            sample.bpm_source = "song"
        if request.time_signature and sample.song.time_signature not in (None, "", "Unknown"):
            sample.time_signature = sample.song.time_signature
        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


def _result_bpm_error(result: dict) -> str | None:
    return result.get(
        "bpm_analysis_error",
        result.get("analysis_error"),
    )


def _result_loudness_error(result: dict) -> str | None:
    return result.get("loudness_analysis_error")


def _apply_reanalysis(db, result: dict) -> tuple[Sample | None, dict]:
    """Apply one completed worker result to the latest sample state."""

    sample = db.get(Sample, result["sample_id"])
    if sample is None:
        return None, {
            "bpm_detected": result.get("bpm"),
            "beat_confidence_detected": result.get("beat_confidence"),
            "bpm_updated": False,
            "bpm_preserved_because": None,
            "loudness_detected": result.get("loudness_lufs"),
            "loudness_updated": False,
            "analysis_error": "Sample no longer exists",
            "bpm_analysis_error": "Sample no longer exists",
            "loudness_analysis_error": "Sample no longer exists",
            "stale": False,
        }

    stale = (
        sample.preview_start_seconds != result["preview_start_seconds"]
        or sample.preview_end_seconds != result["preview_end_seconds"]
    )
    bpm_error = _result_bpm_error(result)
    loudness_error = _result_loudness_error(result)
    if stale:
        return sample, {
            "bpm_detected": result.get("bpm"),
            "beat_confidence_detected": result.get("beat_confidence"),
            "bpm_updated": False,
            "bpm_preserved_because": None,
            "loudness_detected": result.get("loudness_lufs"),
            "loudness_updated": False,
            "analysis_error": "Preview range changed during analysis",
            "bpm_analysis_error": "Preview range changed during analysis",
            "loudness_analysis_error": "Preview range changed during analysis",
            "stale": True,
        }

    preserved_because = None
    bpm_updated = False
    if bpm_error is None and result.get("bpm") is not None:
        if sample.bpm_source not in (None, "analysis"):
            preserved_because = sample.bpm_source
        else:
            sample.bpm = result["bpm"]
            sample.beat_confidence = result["beat_confidence"]
            sample.bpm_source = "analysis"
            sample.analysis_error = None
            bpm_updated = True

    loudness_updated = False
    if loudness_error is None and result.get("loudness_lufs") is not None:
        sample.loudness_lufs = result["loudness_lufs"]
        loudness_updated = True

    return sample, {
        "bpm_detected": result.get("bpm"),
        "beat_confidence_detected": result.get("beat_confidence"),
        "bpm_updated": bpm_updated,
        "bpm_preserved_because": preserved_because,
        "loudness_detected": result.get("loudness_lufs"),
        "loudness_updated": loudness_updated,
        "analysis_error": bpm_error,
        "bpm_analysis_error": bpm_error,
        "loudness_analysis_error": loudness_error,
        "stale": False,
    }


def _effective_range(sample: Sample) -> tuple[float, float | None]:
    start = (
        sample.preview_start_seconds
        if sample.preview_start_seconds is not None
        else 0.0
    )
    return start, sample.preview_end_seconds


def _capture_reanalysis_work(samples: list[Sample]) -> tuple[list[dict], list[dict]]:
    work = []
    failures = []
    for sample in samples:
        try:
            path = resolve_library_path(sample.path)
            start, end = _effective_range(sample)
        except ValueError as exc:
            failures.append({"sample_id": sample.id, "error": str(exc)})
            continue
        if not path.is_file():
            failures.append(
                {"sample_id": sample.id, "error": "Audio file not found"}
            )
            continue
        work.append(
            {
                "sample_id": sample.id,
                "path": str(path),
                "start_seconds": start,
                "end_seconds": end,
                "preview_start_seconds": sample.preview_start_seconds,
                "preview_end_seconds": sample.preview_end_seconds,
            }
        )
    return work, failures


def _run_bpm_reanalysis(files: list[dict]) -> list[dict]:
    if not files:
        return []
    try:
        return analyse_bpm_batch(files)
    except BPMWorkerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@api_router.post("/samples/{sample_id}/reanalyse")
def reanalyse_sample(sample_id: int) -> dict:
    """Reanalyse one sample without replacing protected BPM metadata."""

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        try:
            work, failures = _capture_reanalysis_work([sample])
        except ValueError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        if failures:
            detail = failures[0]["error"]
            status = 404 if detail == "Audio file not found" else 422
            raise HTTPException(status_code=status, detail=detail)

    result = _run_bpm_reanalysis(work)[0]

    with SessionLocal() as db:
        sample, analysis = _apply_reanalysis(db, result)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample no longer exists")
        db.commit()
        db.refresh(sample)
        return {
            "sample": serialise_sample(db, sample),
            "analysis": analysis,
        }


@api_router.post("/samples/reanalyse")
def reanalyse_all_samples() -> dict:
    """Reanalyse the library in one BPM-worker batch."""

    with SessionLocal() as db:
        samples = list(
            db.scalars(select(Sample).order_by(Sample.id)).all()
        )
        total = len(samples)
        work, failures = _capture_reanalysis_work(samples)

    results = []
    for offset in range(0, len(work), 100):
        results.extend(_run_bpm_reanalysis(work[offset:offset + 100]))
    analysed = 0
    bpm_updated = 0
    manual_bpm_preserved = 0
    song_bpm_preserved = 0
    loudness_updated = 0

    with SessionLocal() as db:
        for result in results:
            sample, analysis = _apply_reanalysis(db, result)
            if sample is None:
                failures.append(
                    {
                        "sample_id": result["sample_id"],
                        "error": analysis["analysis_error"],
                    }
                )
                continue
            errors = [
                error
                for error in (
                    analysis["bpm_analysis_error"],
                    analysis["loudness_analysis_error"],
                )
                if error is not None
            ]
            if errors:
                failures.append(
                    {
                        "sample_id": result["sample_id"],
                        "error": "; ".join(errors),
                    }
                )
            else:
                analysed += 1
            if analysis["loudness_updated"]:
                loudness_updated += 1
            if analysis["bpm_updated"]:
                bpm_updated += 1
            elif analysis["bpm_preserved_because"] == "manual":
                manual_bpm_preserved += 1
            elif analysis["bpm_preserved_because"] == "song":
                song_bpm_preserved += 1
        db.commit()

    return {
        "total": total,
        "analysed": analysed,
        "failed": len(failures),
        "bpm_updated": bpm_updated,
        "loudness_updated": loudness_updated,
        "manual_bpm_preserved": manual_bpm_preserved,
        "song_bpm_preserved": song_bpm_preserved,
        "failures": failures,
    }


@api_router.post("/samples/reanalyse-missing-loudness")
@api_router.post("/samples/reanalyse-catch-up")
def reanalyse_samples_missing_loudness() -> dict:
    """Reanalyse only samples whose current effective range has no loudness."""

    with SessionLocal() as db:
        samples = list(
            db.scalars(
                select(Sample)
                .where(Sample.loudness_lufs.is_(None))
                .order_by(Sample.id)
            ).all()
        )
        total = len(samples)
        work, failures = _capture_reanalysis_work(samples)

    results = []
    for offset in range(0, len(work), 100):
        results.extend(_run_bpm_reanalysis(work[offset:offset + 100]))

    loudness_updated = 0
    bpm_updated = 0
    with SessionLocal() as db:
        for result in results:
            _sample, analysis = _apply_reanalysis(db, result)
            if analysis["loudness_updated"]:
                loudness_updated += 1
            if analysis["bpm_updated"]:
                bpm_updated += 1
            errors = [
                error
                for error in (
                    analysis["bpm_analysis_error"],
                    analysis["loudness_analysis_error"],
                )
                if error is not None
            ]
            if errors:
                failures.append(
                    {
                        "sample_id": result["sample_id"],
                        "error": "; ".join(errors),
                    }
                )
        db.commit()

    return {
        "total": total,
        "analysed": len(results),
        "failed": len(failures),
        "bpm_updated": bpm_updated,
        "loudness_updated": loudness_updated,
        "failures": failures,
    }


@api_router.post("/samples/{sample_id}/duplicate")
def duplicate_sample(sample_id: int) -> dict:
    """Duplicate sample metadata while sharing the same audio file."""

    with SessionLocal() as db:
        source = db.get(Sample, sample_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Sample not found")

        if source.content_hash:
            ledger = db.scalar(
                select(ProcessedAudioHash).where(
                    ProcessedAudioHash.content_hash == source.content_hash
                )
            )
            if ledger is None:
                db.add(
                    ProcessedAudioHash(
                        content_hash=source.content_hash,
                        first_path=source.path,
                    )
                )

        duplicate = Sample(
            filename=source.filename,
            title=source.title,
            notes=source.notes,
            content_hash=source.content_hash,
            path=source.path,
            created_at=source.created_at,
            session_id=source.session_id,
            song_id=source.song_id,
            song_order=None,
            allocation_status=source.allocation_status,
            duration_seconds=source.duration_seconds,
            loudness_lufs=source.loudness_lufs,
            preview_start_seconds=source.preview_start_seconds,
            preview_end_seconds=source.preview_end_seconds,
            bpm=source.bpm,
            beat_confidence=source.beat_confidence,
            bpm_source=source.bpm_source,
            time_signature=source.time_signature,
            version=source.version,
            analysis_error=source.analysis_error,
        )
        db.add(duplicate)
        db.flush()

        tag_ids = db.scalars(
            select(SampleTag.tag_id).where(
                SampleTag.sample_id == source.id
            )
        ).all()
        for tag_id in tag_ids:
            db.add(SampleTag(sample_id=duplicate.id, tag_id=tag_id))

        db.flush()
        if source.song_id is not None and _is_active_song_sample(db, source):
            existing = db.scalars(
                select(Sample)
                .where(
                    Sample.song_id == source.song_id,
                    Sample.id != duplicate.id,
                )
                .order_by(Sample.song_order.asc().nulls_last(), Sample.id.asc())
            ).all()
            active_existing = [
                sample for sample in existing
                if _is_active_song_sample(db, sample)
            ]
            source_index = next(
                index
                for index, sample in enumerate(active_existing)
                if sample.id == source.id
            )
            ordered = (
                active_existing[:source_index + 1]
                + [duplicate]
                + active_existing[source_index + 1:]
            )
            for position, sample in enumerate(ordered, start=1):
                sample.song_order = position
            for sample in existing:
                if sample not in active_existing:
                    sample.song_order = None
            duplicate.song_order = source_index + 2
        db.commit()
        db.refresh(duplicate)
        return serialise_sample(db, duplicate)


@api_router.delete("/samples/{sample_id}")
def delete_sample(sample_id: int) -> dict:
    """Delete one sample and remove unreferenced audio from disk.

    The processed hash ledger is deliberately retained permanently.
    """

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")

        try:
            path = resolve_library_path(sample.path)
        except ValueError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        remaining_references = db.scalar(
            select(func.count(Sample.id)).where(
                Sample.path == sample.path,
                Sample.id != sample.id,
            )
        )

        if sample.content_hash:
            ledger = db.scalar(
                select(ProcessedAudioHash).where(
                    ProcessedAudioHash.content_hash == sample.content_hash
                )
            )
            if ledger is None:
                db.add(
                    ProcessedAudioHash(
                        content_hash=sample.content_hash,
                        first_path=sample.path,
                    )
                )

        db.execute(
            delete(SampleTag).where(SampleTag.sample_id == sample.id)
        )
        db.delete(sample)
        db.flush()
        _normalize_song_order(db, sample.song_id)

        file_deleted = False
        if remaining_references == 0 and path.is_file():
            try:
                path.unlink()
                file_deleted = True
            except OSError as exc:
                db.rollback()
                raise HTTPException(
                    status_code=500,
                    detail=f"Audio file could not be deleted: {exc}",
                ) from exc

        db.commit()
        return {
            "sample_id": sample_id,
            "file_deleted": file_deleted,
            "hash_retained": sample.content_hash is not None,
        }


@api_router.patch("/samples/{sample_id}/song")
def assign_sample_to_song(sample_id: int, update: SampleSongUpdate) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if update.song_id is not None and db.get(Song, update.song_id) is None:
            raise HTTPException(status_code=404, detail="Song not found")
        old_song_id = sample.song_id
        sample.song_id = update.song_id
        sample.allocation_status = None
        if update.song_id is None:
            sample.song_order = None
        db.flush()
        _normalize_song_order(db, old_song_id)
        if update.song_id is not None:
            _normalize_song_order(db, update.song_id)
        db.commit()
        db.refresh(sample)
        return {
            "id": sample.id,
            "song_id": sample.song_id,
            "triaged_at": (
                sample.triaged_at.isoformat()
                if sample.triaged_at
                else None
            ),
            "reviewed": sample.reviewed,
            "allocation_status": sample.allocation_status,
        }


@api_router.post("/samples/{sample_id}/review")
def review_sample(sample_id: int) -> dict:
    """Mark a sample as reviewed without changing its song assignment."""

    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if sample.triaged_at is None:
            sample.triaged_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


@api_router.post("/samples/{sample_id}/triage/unassigned")
def triage_sample_unassigned(sample_id: int) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        old_song_id = sample.song_id
        sample.song_id = None
        sample.allocation_status = "unallocated"
        sample.song_order = None
        db.flush()
        _normalize_song_order(db, old_song_id)
        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


@api_router.post("/samples/{sample_id}/triage/inbox")
def return_sample_to_inbox(sample_id: int) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        old_song_id = sample.song_id
        sample.song_id = None
        sample.allocation_status = None
        sample.song_order = None
        db.flush()
        _normalize_song_order(db, old_song_id)
        db.commit()
        db.refresh(sample)
        return serialise_sample(db, sample)


@api_router.patch("/songs/{song_id}")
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
        shorthand_fields = {
            "shorthand_name",
            "short_name",
            "shorthand",
        } & fields_set
        if shorthand_fields:
            field_name = next(iter(shorthand_fields))
            value = getattr(update, field_name)
            shorthand = value.strip() if value else None
            if shorthand is not None and len(shorthand) > 10:
                raise HTTPException(
                    status_code=400,
                    detail="Song shorthand must be 10 characters or fewer",
                )
            song.shorthand_name = shorthand
        if "bpm" in fields_set:
            if (
                update.bpm is not None
                and update.bpm not in SONG_BPM_VALUES
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Song BPM must be one of: "
                        + ", ".join(str(value) for value in SONG_BPM_VALUES)
                    ),
                )
            song.bpm = update.bpm

        if "time_signature" in fields_set:
            song.time_signature = update.time_signature
        if "status" in fields_set:
            allowed_statuses = {"Current", "Finished", "Recorded", "Abandoned"}
            if update.status is not None and update.status not in allowed_statuses:
                raise HTTPException(status_code=400, detail="Invalid song status")
            song.status = update.status

        db.commit()
        db.refresh(song)
        return serialise_song(db, song)


@api_router.delete("/songs/{song_id}")
def delete_song(song_id: int) -> dict:
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")

        samples = db.scalars(
            select(Sample).where(Sample.song_id == song_id)
        ).all()
        for sample in samples:
            sample.song_id = None
            sample.allocation_status = "unallocated"
            sample.song_order = None

        db.execute(delete(SongTag).where(SongTag.song_id == song_id))
        db.execute(
            delete(SampleSongMatchRejection).where(
                SampleSongMatchRejection.song_id == song_id
            )
        )
        db.delete(song)
        db.commit()
        return {
            "song_id": song_id,
            "samples_unallocated": len(samples),
        }


@api_router.post("/songs/{song_id}/reorder")
def reorder_song_samples(song_id: int, update: SongOrderUpdate) -> dict:
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")

        active = [
            sample
            for sample in db.scalars(
                select(Sample)
                .where(Sample.song_id == song_id)
                .order_by(Sample.song_order.asc().nulls_last(), Sample.id.asc())
            ).all()
            if _is_active_song_sample(db, sample)
        ]
        active_by_id = {sample.id: sample for sample in active}
        requested = list(dict.fromkeys(update.ordered_ids))
        if any(sample_id not in active_by_id for sample_id in requested):
            raise HTTPException(
                status_code=400,
                detail="Ordered IDs must belong to active samples in this song",
            )
        if len(requested) != len(active_by_id):
            raise HTTPException(
                status_code=400,
                detail="All active samples must be included in the order",
            )

        for position, sample_id in enumerate(requested, start=1):
            active_by_id[sample_id].song_order = position
        for sample in db.scalars(
            select(Sample).where(Sample.song_id == song_id)
        ).all():
            if not _is_active_song_sample(db, sample):
                sample.song_order = None
        db.commit()
        return {
            "song_id": song_id,
            "ordered_ids": requested,
        }


@api_router.post("/songs/{song_id}/apply-metadata-to-samples")
def apply_song_metadata_to_samples(song_id: int, request: SongMetadataInheritanceRequest) -> dict:
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")
        samples = list(db.scalars(select(Sample).where(Sample.song_id == song_id)).all())
        bpm_updated = 0
        time_signature_updated = 0
        updated_ids = set()
        for sample in samples:
            if request.bpm and song.bpm is not None:
                if (
                    sample.bpm != song.bpm
                    or sample.bpm_source != "song"
                    or sample.beat_confidence is not None
                ):
                    sample.bpm = song.bpm
                    sample.beat_confidence = None
                    sample.bpm_source = "song"
                    bpm_updated += 1
                    updated_ids.add(sample.id)
            if request.time_signature and song.time_signature not in (None, "", "Unknown"):
                if sample.time_signature != song.time_signature:
                    sample.time_signature = song.time_signature
                    time_signature_updated += 1
                    updated_ids.add(sample.id)
        db.commit()
        return {
            "song_id": song_id,
            "samples_updated": len(updated_ids),
            "bpm_updated": bpm_updated,
            "time_signature_updated": time_signature_updated,
        }


@api_router.get("/songs")
def get_songs() -> list[dict]:
    with SessionLocal() as db:
        songs = db.scalars(
            select(Song).order_by(Song.created_at.desc(), Song.id.desc())
        ).all()
        return [serialise_song(db, song) for song in songs]


@api_router.get("/songs/{song_id}")
def get_song(song_id: int) -> dict:
    """Return one song and all samples currently assigned to it."""

    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")

        samples = db.scalars(
            select(Sample)
            .where(Sample.song_id == song_id)
            .order_by(
                Sample.song_order.asc().nulls_last(),
                Sample.created_at.desc(),
                Sample.id.desc(),
            )
        ).all()

        return {
            "song": serialise_song(db, song),
            "samples": [serialise_sample(db, sample) for sample in samples],
        }



def _candidate_scoring_config() -> dict:
    return load_config()["candidate_scoring"]


def _candidate_name_matching_config() -> dict:
    return load_config()["candidate_name_matching"]


def _membership_matching_config() -> dict:
    return load_config()["membership_matching"]

def _tag_names(tags: list[dict], category: str) -> set[str]:
    return {
        tag["name"]
        for tag in tags
        if tag["category"] == category
    }


def _bpm_points(
    song_bpm: float | None,
    sample_bpm: float | None,
    scoring: dict,
) -> int:
    rounded_song_bpm = working_bpm(song_bpm)
    rounded_sample_bpm = working_bpm(sample_bpm)

    if (
        rounded_song_bpm is None
        or rounded_sample_bpm is None
        or rounded_song_bpm <= 0
        or rounded_sample_bpm <= 0
    ):
        return 0

    candidate_bpms = [
        rounded_sample_bpm,
        rounded_sample_bpm * 2,
        rounded_sample_bpm / 2,
    ]
    closest = min(
        abs(candidate - rounded_song_bpm)
        for candidate in candidate_bpms
    )
    relative = closest / rounded_song_bpm

    if relative <= 0.02:
        return scoring["bpm_exact"]
    if relative <= 0.05:
        return scoring["bpm_close"]
    if relative <= 0.10:
        return scoring["bpm_near"]
    if relative <= 0.15:
        return scoring["bpm_loose"]
    return 0


def normalise_candidate_name(text: str | None, config: dict) -> str:
    if not text:
        return ""
    value = Path(text).stem.casefold()
    value = re.sub(r"[_\-.]+", " ", value)
    for pattern in config["strip_patterns"]:
        value = re.sub(pattern, " ", value, flags=re.IGNORECASE)
    terms = sorted(
        (term.casefold().strip() for term in config["strip_terms"] if term.strip()),
        key=len,
        reverse=True,
    )
    for term in terms:
        value = re.sub(
            rf"(?<!\w){re.escape(term)}(?!\w)",
            " ",
            value,
            flags=re.IGNORECASE,
        )
    value = re.sub(r"[^\w\s]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) >= 3 else ""


def _token_similarity(first: str, second: str) -> int:
    if not first or not second:
        return 0
    first_value = " ".join(sorted(set(first.split())))
    second_value = " ".join(sorted(set(second.split())))
    if first_value == second_value:
        return 100
    return round(100 * SequenceMatcher(None, first_value, second_value).ratio())


def _best_name_similarity(
    candidate: Sample,
    included_samples: list[Sample],
    config: dict,
) -> tuple[int, str | None, str | None]:
    candidate_values = [
        (candidate.filename, normalise_candidate_name(candidate.filename, config)),
        (candidate.title, normalise_candidate_name(candidate.title, config)),
    ]
    included_values = [
        (value, normalise_candidate_name(value, config))
        for included in included_samples
        for value in (included.filename, included.title)
    ]
    best = (0, None, None)
    for candidate_original, candidate_normalised in candidate_values:
        if not candidate_normalised:
            continue
        for included_original, included_normalised in included_values:
            if not included_normalised:
                continue
            similarity = _token_similarity(candidate_normalised, included_normalised)
            if similarity > best[0]:
                best = (similarity, candidate_original, included_original)
    return best


def _recording_context_reason(
    sample: Sample,
    included_samples: list[Sample],
    scoring: dict,
) -> dict:
    if sample.session_id is not None and any(
        included.session_id == sample.session_id
        for included in included_samples
    ):
        return {
            "label": "Recording session",
            "points": scoring["same_recording_session"],
            "detail": "Same session as an included sample",
        }
    sample_day = sample.created_at.date() if sample.created_at else None
    if sample_day is not None and any(
        included.created_at and included.created_at.date() == sample_day
        for included in included_samples
    ):
        return {
            "label": "Recording day",
            "points": scoring["same_recording_day"],
            "detail": "Recorded on the same day as an included sample",
        }
    return {
        "label": "Recording context",
        "points": 0,
        "detail": "Different recording session and day",
    }


def _score_candidate(
    song: Song,
    song_tags: list[dict],
    sample: Sample,
    sample_tags: list[dict],
    included_samples: list[Sample],
    requested_purpose: str | None = None,
) -> dict:
    scoring = _candidate_scoring_config()
    quality_points_by_name = {
        "Great": scoring["quality_great"],
        "Good": scoring["quality_good"],
        "OK": scoring["quality_ok"],
    }

    score = 0
    reasons: list[dict] = []

    bpm_points = _bpm_points(song.bpm, sample.bpm, scoring)
    score += bpm_points
    if song.bpm is not None and sample.bpm is not None:
        bpm_detail = (
            f"sample {sample.bpm:.1f} → {working_bpm(sample.bpm)}; "
            f"song {working_bpm(song.bpm)} BPM"
        )
    elif song.bpm is None:
        bpm_detail = "Song BPM not set"
    else:
        bpm_detail = "Sample BPM unavailable"
    reasons.append({"label": "BPM", "points": bpm_points, "detail": bpm_detail})

    song_purposes = _tag_names(song_tags, "Purpose")
    sample_purposes = _tag_names(sample_tags, "Purpose")

    if requested_purpose and requested_purpose in sample_purposes:
        purpose_points = scoring["requested_purpose"]
        purpose_detail = f"Requested Purpose: {requested_purpose}"
    elif not sample_purposes:
        purpose_points = scoring["untagged_purpose"]
        purpose_detail = (
            f"No Purpose tag; looking for {requested_purpose}"
            if requested_purpose
            else "No Purpose tag"
        )
    else:
        missing = sample_purposes - song_purposes
        if missing:
            purpose_points = scoring["missing_purpose"]
            purpose_detail = f"Missing from song: {', '.join(sorted(missing))}"
        else:
            purpose_points = scoring["existing_purpose"]
            purpose_detail = "Purpose already represented"

    score += purpose_points
    reasons.append({
        "label": "Purpose",
        "points": purpose_points,
        "detail": purpose_detail,
    })

    quality = _tag_names(sample_tags, "Quality")
    if quality:
        best_quality = max(quality, key=lambda name: quality_points_by_name.get(name, 0))
        quality_points = quality_points_by_name.get(best_quality, 0)
        quality_detail = best_quality
    else:
        quality_points = scoring["quality_untagged"]
        quality_detail = "No Quality tag"
    score += quality_points
    reasons.append({"label": "Quality", "points": quality_points, "detail": quality_detail})

    song_moods = _tag_names(song_tags, "Mood")
    sample_moods = _tag_names(sample_tags, "Mood")
    shared_moods = song_moods & sample_moods
    mood_points = min(
        scoring["mood_max"],
        scoring["mood_first_match"]
        + (len(shared_moods) - 1) * scoring["mood_additional_match"],
    ) if shared_moods else 0
    score += mood_points
    reasons.append({
        "label": "Mood",
        "points": mood_points,
        "detail": ", ".join(sorted(shared_moods)) if shared_moods else "No shared Mood",
    })

    shared_other = {
        (tag["category"], tag["name"])
        for tag in sample_tags
        if tag["category"] not in {"Purpose", "Quality", "Mood", "Sample Status"}
    } & {
        (tag["category"], tag["name"])
        for tag in song_tags
        if tag["category"] not in {"Purpose", "Quality", "Mood"}
    }
    shared_points = min(
        scoring["shared_tag_max"],
        len(shared_other) * scoring["shared_tag"],
    )
    score += shared_points
    reasons.append({
        "label": "Shared tags",
        "points": shared_points,
        "detail": (
            ", ".join(f"{category}: {name}" for category, name in sorted(shared_other))
            if shared_other else "No other shared tags"
        ),
    })

    sample_status = _tag_names(sample_tags, "Sample Status")
    pinned_points = scoring["pinned"] if "Pinned" in sample_status else 0
    score += pinned_points
    reasons.append({
        "label": "Pinned",
        "points": pinned_points,
        "detail": "Pinned sample" if pinned_points else "Not pinned",
    })

    unassigned_points = scoring["unassigned"] if sample.song_id is None else 0
    score += unassigned_points
    reasons.append({
        "label": "Unassigned",
        "points": unassigned_points,
        "detail": "Not assigned to a song" if unassigned_points else "Already assigned to another song",
    })

    return {"score": score, "score_reasons": reasons}


@api_router.get("/songs/{song_id}/candidates")
@api_router.get("/songs/{song_id}/suggestions")
def get_song_candidates(
    song_id: int,
    purpose: str | None = Query(default=None),
    match_time_signature: bool = Query(default=True),
) -> dict:
    """Return creatively useful samples ranked independently of membership."""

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
        included_samples = list(db.scalars(
            select(Sample).where(Sample.song_id == song_id)
        ).all())
        scored_candidates = []
        for sample in candidates:
            if match_time_signature and not time_signature_matches(
                song.time_signature, sample.time_signature
            ):
                continue
            sample_data = serialise_sample(db, sample)
            scoring = _score_candidate(
                song,
                song_tags,
                sample,
                sample_data["tags"],
                included_samples,
                requested_purpose=purpose,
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
            "requested_purpose": purpose,
            "match_time_signature": match_time_signature,
            "samples": scored_candidates,
        }


def _possible_matches(db, song: Song) -> list[dict]:
    included_samples = list(db.scalars(
        select(Sample).where(Sample.song_id == song.id)
    ).all())
    rejected_sample_ids = set(db.scalars(
        select(SampleSongMatchRejection.sample_id).where(
            SampleSongMatchRejection.song_id == song.id
        )
    ).all())
    candidates = list(db.scalars(
        select(Sample)
        .where(Sample.song_id.is_(None))
        .order_by(Sample.created_at.desc(), Sample.id.desc())
    ).all())
    scoring = _membership_matching_config()
    results = []
    for sample in candidates:
        if sample.id in rejected_sample_ids:
            continue
        match = score_membership(
            song,
            included_samples,
            sample,
            _candidate_name_matching_config(),
            scoring,
        )
        if not match["eligible"] or match["score"] < scoring["minimum_score"]:
            continue
        sample_data = serialise_sample(db, sample)
        sample_data.update(match)
        results.append(sample_data)
    results.sort(key=lambda item: (-item["score"], item["filename"].casefold()))
    return results


@api_router.get("/songs/{song_id}/possible-matches")
def get_possible_song_matches(song_id: int) -> dict:
    with SessionLocal() as db:
        song = db.get(Song, song_id)
        if song is None:
            raise HTTPException(status_code=404, detail="Song not found")
        return {"song_id": song_id, "samples": _possible_matches(db, song)}


@api_router.post("/songs/{song_id}/possible-matches/{sample_id}/reject")
def reject_possible_song_match(song_id: int, sample_id: int) -> dict:
    with SessionLocal() as db:
        if db.get(Song, song_id) is None:
            raise HTTPException(status_code=404, detail="Song not found")
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        existing = db.scalar(
            select(SampleSongMatchRejection).where(
                SampleSongMatchRejection.song_id == song_id,
                SampleSongMatchRejection.sample_id == sample_id,
            )
        )
        if existing is None:
            db.add(SampleSongMatchRejection(song_id=song_id, sample_id=sample_id))
            db.commit()
        return {"song_id": song_id, "sample_id": sample_id, "rejected": True}


@api_router.get("/samples/{sample_id}/possible-songs")
def get_possible_songs_for_sample(sample_id: int) -> dict:
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        if sample.song_id is not None:
            return {"sample_id": sample_id, "songs": []}

        rejected_song_ids = set(db.scalars(
            select(SampleSongMatchRejection.song_id).where(
                SampleSongMatchRejection.sample_id == sample_id
            )
        ).all())
        scoring = _membership_matching_config()
        results = []
        for song in db.scalars(select(Song)).all():
            if song.id in rejected_song_ids:
                continue
            included_samples = list(db.scalars(
                select(Sample).where(Sample.song_id == song.id)
            ).all())
            match = score_membership(
                song,
                included_samples,
                sample,
                _candidate_name_matching_config(),
                scoring,
            )
            if not match["eligible"] or match["score"] < scoring["minimum_score"]:
                continue
            song_data = serialise_song(db, song)
            song_data.update(match)
            results.append(song_data)
        results.sort(key=lambda item: (-item["score"], item["title"].casefold()))
        return {"sample_id": sample_id, "songs": results[:6]}


@api_router.post("/songs/from-sample/{sample_id}")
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
        song = Song(
            title=title,
            status=None,
            bpm=working_bpm(sample.bpm),
            time_signature=sample.time_signature or "Unknown",
        )
        db.add(song)
        db.flush()
        sample.song_id = song.id
        sample.allocation_status = None
        db.flush()
        _normalize_song_order(db, song.id)
        db.commit()
        db.refresh(song)
        return {
            "song": serialise_song(db, song),
            "sample_id": sample.id,
        }


@api_router.post("/songs/from-samples")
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
        samples_with_bpm = [
            sample
            for sample in samples
            if sample.bpm is not None
        ]
        initial_bpm = (
            working_bpm(choice(samples_with_bpm).bpm)
            if samples_with_bpm
            else None
        )

        samples_by_id = {sample.id: sample for sample in samples}
        first_sample = samples_by_id[unique_ids[0]]

        song = Song(
            title="Untitled",
            status=None,
            bpm=initial_bpm,
            time_signature=first_sample.time_signature or "Unknown",
        )
        db.add(song)
        db.flush()
        for sample in samples:
            sample.song_id = song.id
            sample.allocation_status = None
        db.flush()
        _normalize_song_order(db, song.id)
        db.commit()
        db.refresh(song)
        return {
            "song": serialise_song(db, song),
            "sample_ids": unique_ids,
        }


@api_router.get("/samples")
def get_samples() -> list[dict]:
    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample).order_by(
                Sample.created_at.desc(),
                Sample.id.desc(),
            )
        ).all()
        return [serialise_sample(db, sample) for sample in samples]


@api_router.get("/samples/{sample_id}/audio")
def get_sample_audio(
    sample_id: int,
    range_header: str | None = Header(default=None, alias="Range"),
):
    with SessionLocal() as db:
        sample = db.get(Sample, sample_id)
        if sample is None:
            raise HTTPException(status_code=404, detail="Sample not found")
        try:
            path = resolve_library_path(sample.path)
        except ValueError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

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

app.include_router(api_router)
