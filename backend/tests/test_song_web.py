"""Tests for song editing and song tag routes."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample, Song, SongTag, Tag, TagCategory


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(database, "SessionLocal", Session)
    monkeypatch.setattr(web, "SessionLocal", Session)
    yield Session, tmp_path
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(test_database):
    return TestClient(web.app)


@pytest.fixture
def song_data(test_database):
    Session, tmp_path = test_database
    with Session() as db:
        status = TagCategory(
            name="Status",
            selection_mode="single",
            sort_order=10,
            active=True,
        )
        purpose = TagCategory(
            name="Purpose",
            selection_mode="multiple",
            sort_order=20,
            active=True,
        )
        db.add_all([status, purpose])
        db.flush()
        current = Tag(category_id=status.id, name="Current", sort_order=10, active=True)
        finished = Tag(category_id=status.id, name="Finished", sort_order=40, active=True)
        verse = Tag(category_id=purpose.id, name="Verse", sort_order=10, active=True)
        chorus = Tag(category_id=purpose.id, name="Chorus", sort_order=20, active=True)
        db.add_all([current, finished, verse, chorus])
        song = Song(title="Draft song", status="provisional")
        db.add(song)
        db.commit()
        db.refresh(song)
        return {
            "song_id": song.id,
            "status_id": status.id,
            "purpose_id": purpose.id,
            "current_id": current.id,
            "finished_id": finished.id,
            "verse_id": verse.id,
            "chorus_id": chorus.id,
        }


def test_update_song_title_notes_and_bpm(client, song_data):
    response = client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"title": "Finished title", "notes": "Second verse quieter", "bpm": 110},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Finished title"
    assert body["notes"] == "Second verse quieter"
    assert body["bpm"] == 110
    assert body["created_at"] is not None
    assert body["tags"] == []


def test_song_update_can_clear_notes_and_bpm(client, song_data):
    client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"notes": "Temporary", "bpm": 90},
    )
    response = client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"notes": None, "bpm": None},
    )
    assert response.status_code == 200
    assert response.json()["notes"] is None
    assert response.json()["bpm"] is None


@pytest.mark.parametrize("payload", [{"title": ""}, {"title": "   "}, {"title": None}])
def test_song_title_cannot_be_empty(client, song_data, payload):
    response = client.patch(f"/api/songs/{song_data['song_id']}", json=payload)
    assert response.status_code == 400


def test_song_bpm_rejects_value_outside_controlled_set(client, song_data):
    response = client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"bpm": 112},
    )
    assert response.status_code == 400
    assert response.json()["detail"].startswith(
        "Song BPM must be one of:"
    )


def test_song_tags_allow_multiple_values(client, song_data):
    response = client.put(
        f"/api/songs/{song_data['song_id']}/tags/{song_data['purpose_id']}",
        json={"tag_ids": [song_data["verse_id"], song_data["chorus_id"]]},
    )
    assert response.status_code == 200
    assert [tag["name"] for tag in response.json()["tags"]] == ["Verse", "Chorus"]


def test_status_rejects_multiple_values(client, song_data):
    response = client.put(
        f"/api/songs/{song_data['song_id']}/tags/{song_data['status_id']}",
        json={"tag_ids": [song_data["current_id"], song_data["finished_id"]]},
    )
    assert response.status_code == 422


def test_status_selection_replaces_previous_value(client, song_data, test_database):
    Session, _ = test_database
    for tag_id in [song_data["current_id"], song_data["finished_id"]]:
        response = client.put(
            f"/api/songs/{song_data['song_id']}/tags/{song_data['status_id']}",
            json={"tag_ids": [tag_id]},
        )
        assert response.status_code == 200
    with Session() as db:
        assignments = db.scalars(
            select(SongTag).where(SongTag.song_id == song_data["song_id"])
        ).all()
        assert [item.tag_id for item in assignments] == [song_data["finished_id"]]


def test_samples_return_full_song_metadata(client, song_data, test_database):
    Session, tmp_path = test_database
    path = tmp_path / "sample.mp3"
    path.write_bytes(b"audio")
    with Session() as db:
        sample = Sample(
            filename="sample.mp3",
            path=str(path),
            created_at=datetime.now(timezone.utc),
            song_id=song_data["song_id"],
        )
        db.add(sample)
        db.commit()
    client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"notes": "Notes", "bpm": 100},
    )
    client.put(
        f"/api/songs/{song_data['song_id']}/tags/{song_data['status_id']}",
        json={"tag_ids": [song_data["current_id"]]},
    )
    response = client.get("/api/samples")
    assert response.status_code == 200
    song = response.json()[0]["song"]
    assert song["notes"] == "Notes"
    assert song["bpm"] == 100
    assert song["created_at"] is not None
    assert song["tags"][0]["name"] == "Current"
