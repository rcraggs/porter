"""Tests for song listing and creation from one sample."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample, Song


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    monkeypatch.setattr(web, "SessionLocal", Session)
    yield Session, tmp_path
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(test_database):
    return TestClient(web.app)


@pytest.fixture
def sample_id(test_database):
    Session, tmp_path = test_database
    path = tmp_path / "late-night-guitar.m4a"
    path.write_bytes(b"audio")
    with Session() as db:
        sample = Sample(
            filename=path.name,
            path=str(path),
            created_at=datetime.now(timezone.utc),
        )
        db.add(sample)
        db.commit()
        db.refresh(sample)
        return sample.id


def test_get_songs_returns_newest_first(client, test_database):
    Session, _ = test_database
    with Session() as db:
        first = Song(title="Older", status="provisional")
        second = Song(title="Newer", status="provisional")
        db.add_all([first, second])
        db.commit()

    response = client.get("/api/songs")

    assert response.status_code == 200
    assert [song["title"] for song in response.json()] == ["Newer", "Older"]


def test_create_song_from_sample_uses_filename_stem(client, sample_id):
    response = client.post(f"/api/songs/from-sample/{sample_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["sample_id"] == sample_id
    assert body["song"]["title"] == "late-night-guitar"
    assert body["song"]["tags"] == []

    samples = client.get("/api/samples").json()
    assert samples[0]["song"]["id"] == body["song"]["id"]


def test_create_song_from_unknown_sample_returns_404(client):
    response = client.post("/api/songs/from-sample/999")
    assert response.status_code == 404


def test_cannot_create_second_song_for_assigned_sample(client, sample_id):
    first = client.post(f"/api/songs/from-sample/{sample_id}")
    assert first.status_code == 200

    second = client.post(f"/api/songs/from-sample/{sample_id}")
    assert second.status_code == 409
    assert second.json()["detail"] == "Sample already belongs to a song"
