"""Tests for song editing and song tag routes."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample, Song, Tag, TagCategory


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
        purpose = TagCategory(
            name="Purpose", selection_mode="multiple", sort_order=20, active=True,
        )
        db.add(purpose)
        db.flush()
        verse = Tag(category_id=purpose.id, name="Verse", sort_order=10, active=True)
        chorus = Tag(category_id=purpose.id, name="Chorus", sort_order=20, active=True)
        db.add_all([verse, chorus])
        song = Song(title="Draft song", status=None)
        db.add(song)
        db.commit()
        db.refresh(song)
        return {
            "song_id": song.id,
            "purpose_id": purpose.id,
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


def test_update_and_clear_song_shorthand_name(client, song_data):
    response = client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"shorthand_name": "  CHR  "},
    )
    assert response.status_code == 200
    assert response.json()["shorthand_name"] == "CHR"

    response = client.patch(
        f"/api/songs/{song_data['song_id']}",
        json={"short_name": None},
    )
    assert response.status_code == 200
    assert response.json()["shorthand_name"] is None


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


@pytest.mark.parametrize("status", ["Current", "Finished", "Recorded", "Abandoned", None])
def test_song_status_can_be_updated(client, song_data, status):
    response = client.patch(f"/api/songs/{song_data['song_id']}", json={"status": status})
    assert response.status_code == 200
    assert response.json()["status"] == status

def test_song_status_rejects_unknown_value(client, song_data):
    response = client.patch(f"/api/songs/{song_data['song_id']}", json={"status": "provisional"})
    assert response.status_code == 400


def test_delete_song_unallocates_member_samples(client, song_data, test_database):
    Session, tmp_path = test_database
    path = tmp_path / "member.mp3"
    path.write_bytes(b"audio")
    with Session() as db:
        sample = Sample(
            filename="member.mp3",
            path=str(path),
            created_at=datetime.now(timezone.utc),
            song_id=song_data["song_id"],
        )
        db.add(sample)
        db.commit()
        sample_id = sample.id

    response = client.delete(f"/api/songs/{song_data['song_id']}")
    assert response.status_code == 200
    assert response.json() == {
        "song_id": song_data["song_id"],
        "samples_unallocated": 1,
    }

    with Session() as db:
        sample = db.get(Sample, sample_id)
        assert sample.song_id is None
        assert sample.allocation_status == "unallocated"
        assert db.get(Song, song_data["song_id"]) is None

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
        json={"notes": "Notes", "bpm": 100, "status": "Current"},
    )
    response = client.get("/api/samples")
    assert response.status_code == 200
    song = response.json()[0]["song"]
    assert song["notes"] == "Notes"
    assert song["bpm"] == 100
    assert song["created_at"] is not None
    assert song["status"] == "Current"
