"""Administration API for tag categories and tags."""

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import SampleTag, SongTag, Tag, TagCategory

router = APIRouter(prefix="/api/tag-admin", tags=["tag administration"])


class CategoryCreate(BaseModel):
    name: str
    selection_mode: str = "multiple"
    applies_to_samples: bool = True
    applies_to_songs: bool = True


class CategoryUpdate(BaseModel):
    name: str | None = None
    selection_mode: str | None = None
    applies_to_samples: bool | None = None
    applies_to_songs: bool | None = None
    active: bool | None = None
    sort_order: int | None = None


class TagCreate(BaseModel):
    name: str


class TagUpdate(BaseModel):
    name: str | None = None
    active: bool | None = None
    sort_order: int | None = None


class ReorderRequest(BaseModel):
    ordered_ids: list[int]


def _clean_name(value: str, label: str) -> str:
    value = value.strip()
    if not value:
        raise HTTPException(status_code=422, detail=f"{label} name cannot be empty")
    return value


def _validate_selection_mode(value: str) -> str:
    if value not in {"single", "multiple"}:
        raise HTTPException(
            status_code=422,
            detail="selection_mode must be 'single' or 'multiple'",
        )
    return value


def _commit(db, duplicate_message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=duplicate_message) from exc


def _usage_counts(db, association, tag_ids: list[int]) -> dict[int, int]:
    if not tag_ids:
        return {}
    rows = db.execute(
        select(association.tag_id, func.count())
        .where(association.tag_id.in_(tag_ids))
        .group_by(association.tag_id)
    ).all()
    return {tag_id: count for tag_id, count in rows}


def _serialise_all(db) -> list[dict]:
    categories = list(
        db.scalars(
            select(TagCategory).order_by(
                TagCategory.sort_order,
                TagCategory.name,
                TagCategory.id,
            )
        ).all()
    )
    tags = list(
        db.scalars(
            select(Tag).order_by(Tag.category_id, Tag.sort_order, Tag.name, Tag.id)
        ).all()
    )
    tag_ids = [tag.id for tag in tags]
    sample_counts = _usage_counts(db, SampleTag, tag_ids)
    song_counts = _usage_counts(db, SongTag, tag_ids)
    tags_by_category: dict[int, list[dict]] = {}
    for tag in tags:
        tags_by_category.setdefault(tag.category_id, []).append(
            {
                "id": tag.id,
                "name": tag.name,
                "sort_order": tag.sort_order,
                "active": tag.active,
                "sample_usage_count": sample_counts.get(tag.id, 0),
                "song_usage_count": song_counts.get(tag.id, 0),
            }
        )
    return [
        {
            "id": category.id,
            "name": category.name,
            "selection_mode": category.selection_mode,
            "sort_order": category.sort_order,
            "active": category.active,
            "applies_to_samples": category.applies_to_samples,
            "applies_to_songs": category.applies_to_songs,
            "tags": tags_by_category.get(category.id, []),
        }
        for category in categories
    ]


def _category_has_multiple_assignments(db, category_id: int) -> bool:
    for association, entity_column in (
        (SampleTag, SampleTag.sample_id),
        (SongTag, SongTag.song_id),
    ):
        result = db.execute(
            select(entity_column)
            .join(Tag, association.tag_id == Tag.id)
            .where(Tag.category_id == category_id)
            .group_by(entity_column)
            .having(func.count(association.tag_id) > 1)
            .limit(1)
        ).first()
        if result is not None:
            return True
    return False


@router.get("/categories")
def list_categories() -> list[dict]:
    with SessionLocal() as db:
        return _serialise_all(db)


@router.post("/categories", status_code=201)
def create_category(request: CategoryCreate) -> dict:
    name = _clean_name(request.name, "Category")
    selection_mode = _validate_selection_mode(request.selection_mode)
    with SessionLocal() as db:
        next_order = db.scalar(select(func.max(TagCategory.sort_order)))
        category = TagCategory(
            name=name,
            selection_mode=selection_mode,
            sort_order=(next_order if next_order is not None else -1) + 1,
            active=True,
            applies_to_samples=request.applies_to_samples,
            applies_to_songs=request.applies_to_songs,
        )
        db.add(category)
        _commit(db, "A category with this name already exists")
        db.refresh(category)
        return {"id": category.id}


@router.patch("/categories/{category_id}")
def update_category(category_id: int, request: CategoryUpdate) -> dict:
    with SessionLocal() as db:
        category = db.get(TagCategory, category_id)
        if category is None:
            raise HTTPException(status_code=404, detail="Tag category not found")
        fields = request.model_fields_set
        if "name" in fields:
            category.name = _clean_name(request.name or "", "Category")
        if "selection_mode" in fields:
            mode = _validate_selection_mode(request.selection_mode or "")
            if mode == "single" and _category_has_multiple_assignments(db, category_id):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This category has songs or samples with multiple selected tags. "
                        "Remove the extra assignments before changing it to single-select."
                    ),
                )
            category.selection_mode = mode
        for field in (
            "applies_to_samples",
            "applies_to_songs",
            "active",
            "sort_order",
        ):
            if field in fields:
                setattr(category, field, getattr(request, field))
        _commit(db, "A category with this name already exists")
        return {"id": category.id}


@router.post("/categories/reorder")
def reorder_categories(request: ReorderRequest) -> dict:
    with SessionLocal() as db:
        categories = list(db.scalars(select(TagCategory)).all())
        known = {category.id: category for category in categories}
        if set(request.ordered_ids) != set(known) or len(request.ordered_ids) != len(known):
            raise HTTPException(
                status_code=422,
                detail="ordered_ids must contain every category exactly once",
            )
        for index, category_id in enumerate(request.ordered_ids):
            known[category_id].sort_order = index
        db.commit()
        return {"ordered_ids": request.ordered_ids}


@router.post("/categories/{category_id}/tags", status_code=201)
def create_tag(category_id: int, request: TagCreate) -> dict:
    name = _clean_name(request.name, "Tag")
    with SessionLocal() as db:
        if db.get(TagCategory, category_id) is None:
            raise HTTPException(status_code=404, detail="Tag category not found")
        next_order = db.scalar(
            select(func.max(Tag.sort_order)).where(Tag.category_id == category_id)
        )
        tag = Tag(
            category_id=category_id,
            name=name,
            sort_order=(next_order if next_order is not None else -1) + 1,
            active=True,
        )
        db.add(tag)
        _commit(db, "A tag with this name already exists in the category")
        db.refresh(tag)
        return {"id": tag.id}


@router.patch("/tags/{tag_id}")
def update_tag(tag_id: int, request: TagUpdate) -> dict:
    with SessionLocal() as db:
        tag = db.get(Tag, tag_id)
        if tag is None:
            raise HTTPException(status_code=404, detail="Tag not found")
        fields = request.model_fields_set
        if "name" in fields:
            tag.name = _clean_name(request.name or "", "Tag")
        if "active" in fields:
            tag.active = request.active
        if "sort_order" in fields:
            tag.sort_order = request.sort_order
        _commit(db, "A tag with this name already exists in the category")
        return {"id": tag.id}


@router.post("/categories/{category_id}/tags/reorder")
def reorder_tags(category_id: int, request: ReorderRequest) -> dict:
    with SessionLocal() as db:
        tags = list(
            db.scalars(select(Tag).where(Tag.category_id == category_id)).all()
        )
        known = {tag.id: tag for tag in tags}
        if set(request.ordered_ids) != set(known) or len(request.ordered_ids) != len(known):
            raise HTTPException(
                status_code=422,
                detail="ordered_ids must contain every tag in the category exactly once",
            )
        for index, tag_id in enumerate(request.ordered_ids):
            known[tag_id].sort_order = index
        db.commit()
        return {"ordered_ids": request.ordered_ids}
