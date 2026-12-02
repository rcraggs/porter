"""Tests for song candidate samples."""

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


def test_candidates_exclude_current_song_and_include_other_samples(
    client,
    test_database,
):
    Session, tmp_path = test_database
    with Session() as db:
        current_song = Song(title="Current", status="provisional")
        other_song = Song(title="Other", status="provisional")
        db.add_all([current_song, other_song])
        db.flush()

        rows = [
            ("current.mp3", current_song.id),
            ("unassigned.mp3", None),
            ("other.mp3", other_song.id),
        ]
        for filename, song_id in rows:
            path = tmp_path / filename
            path.write_bytes(b"audio")
            db.add(
                Sample(
                    filename=filename,
                    path=str(path),
                    created_at=datetime.now(timezone.utc),
                    song_id=song_id,
                )
            )
        db.commit()
        current_song_id = current_song.id

    response = client.get(
        f"/api/songs/{current_song_id}/candidates"
    )

    assert response.status_code == 200
    filenames = {
        sample["filename"]
        for sample in response.json()["samples"]
    }
    assert filenames == {"unassigned.mp3", "other.mp3"}


def test_candidates_for_unknown_song_return_404(client):
    response = client.get("/api/songs/999/candidates")
    assert response.status_code == 404
    assert response.json()["detail"] == "Song not found"
