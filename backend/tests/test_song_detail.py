"""Focused tests for GET /songs/{song_id}."""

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


def test_get_song_returns_metadata_tags_and_only_its_samples(
    client,
    test_database,
):
    Session, tmp_path = test_database
    with Session() as db:
        first_song = Song(title="First", status="Current", bpm=120)
        second_song = Song(title="Second", status=None)
        db.add_all([first_song, second_song])
        db.flush()
        first_path = tmp_path / "first.mp3"
        second_path = tmp_path / "second.mp3"
        first_path.write_bytes(b"first")
        second_path.write_bytes(b"second")
        db.add_all(
            [
                Sample(
                    filename="first.mp3",
                    title="First sample",
                    path=str(first_path),
                    created_at=datetime.now(timezone.utc),
                    song_id=first_song.id,
                ),
                Sample(
                    filename="second.mp3",
                    path=str(second_path),
                    created_at=datetime.now(timezone.utc),
                    song_id=second_song.id,
                ),
            ]
        )
        db.commit()
        first_song_id = first_song.id

    response = client.get(f"/api/songs/{first_song_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["song"]["title"] == "First"
    assert body["song"]["bpm"] == 120
    assert body["song"]["status"] == "Current"
    assert body["song"]["tags"] == []
    assert [sample["filename"] for sample in body["samples"]] == ["first.mp3"]
    assert body["samples"][0]["title"] == "First sample"


def test_get_unknown_song_returns_404(client):
    response = client.get("/api/songs/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Song not found"
