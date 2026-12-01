"""Tests for the tag administration API."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Song, SongTag, Tag, TagCategory
from app.web import app
import app.tag_admin as tag_admin


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(tag_admin, "SessionLocal", TestingSession)
    with TestClient(app) as test_client:
        yield test_client, TestingSession


def test_create_rename_retire_and_reactivate_tag(client):
    api, _ = client
    response = api.post("/tag-admin/categories", json={"name": "Mood"})
    assert response.status_code == 201
    category_id = response.json()["id"]

    response = api.post(
        f"/tag-admin/categories/{category_id}/tags",
        json={"name": "Reflective"},
    )
    assert response.status_code == 201
    tag_id = response.json()["id"]

    assert api.patch(f"/tag-admin/tags/{tag_id}", json={"name": "Thoughtful"}).status_code == 200
    assert api.patch(f"/tag-admin/tags/{tag_id}", json={"active": False}).status_code == 200
    data = api.get("/tag-admin/categories").json()
    assert data[0]["tags"][0]["name"] == "Thoughtful"
    assert data[0]["tags"][0]["active"] is False
    assert api.patch(f"/tag-admin/tags/{tag_id}", json={"active": True}).status_code == 200


def test_duplicate_tag_name_is_rejected(client):
    api, _ = client
    category_id = api.post("/tag-admin/categories", json={"name": "Mood"}).json()["id"]
    assert api.post(f"/tag-admin/categories/{category_id}/tags", json={"name": "Calm"}).status_code == 201
    response = api.post(f"/tag-admin/categories/{category_id}/tags", json={"name": "Calm"})
    assert response.status_code == 409


def test_usage_counts_are_returned(client):
    api, Session = client
    with Session() as db:
        category = TagCategory(name="Mood", selection_mode="multiple", sort_order=0)
        db.add(category)
        db.flush()
        tag = Tag(category_id=category.id, name="Calm", sort_order=0)
        song = Song(title="Example", status="provisional")
        db.add_all([tag, song])
        db.flush()
        db.add(SongTag(song_id=song.id, tag_id=tag.id))
        db.commit()

    tag_data = api.get("/tag-admin/categories").json()[0]["tags"][0]
    assert tag_data["song_usage_count"] == 1
    assert tag_data["sample_usage_count"] == 0


def test_single_select_change_is_blocked_when_existing_assignments_conflict(client):
    api, Session = client
    with Session() as db:
        category = TagCategory(name="Mood", selection_mode="multiple", sort_order=0)
        db.add(category)
        db.flush()
        first = Tag(category_id=category.id, name="Calm", sort_order=0)
        second = Tag(category_id=category.id, name="Bright", sort_order=1)
        song = Song(title="Example", status="provisional")
        db.add_all([first, second, song])
        db.flush()
        db.add_all([
            SongTag(song_id=song.id, tag_id=first.id),
            SongTag(song_id=song.id, tag_id=second.id),
        ])
        db.commit()
        category_id = category.id

    response = api.patch(
        f"/tag-admin/categories/{category_id}",
        json={"selection_mode": "single"},
    )
    assert response.status_code == 409
