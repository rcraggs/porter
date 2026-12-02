"""Tests for working BPM rounding and song BPM validation."""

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


@pytest.mark.parametrize(
    ("actual", "expected"),
    [
        (None, None),
        (81.2, 80),
        (84.9, 80),
        (85.1, 90),
        (123.4, 120),
        (127.8, 130),
        (136.1, 140),
    ],
)
def test_working_bpm_rounds_to_nearest_ten(actual, expected):
    assert web.working_bpm(actual) == expected


def test_song_bpm_accepts_controlled_value(client, test_database):
    Session, _ = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional")
        db.add(song)
        db.commit()
        song_id = song.id

    response = client.patch(f"/api/songs/{song_id}", json={"bpm": 120})
    assert response.status_code == 200
    assert response.json()["bpm"] == 120


def test_song_bpm_can_be_cleared(client, test_database):
    Session, _ = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional", bpm=120)
        db.add(song)
        db.commit()
        song_id = song.id

    response = client.patch(f"/api/songs/{song_id}", json={"bpm": None})
    assert response.status_code == 200
    assert response.json()["bpm"] is None


def test_song_bpm_rejects_non_controlled_value(client, test_database):
    Session, _ = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional")
        db.add(song)
        db.commit()
        song_id = song.id

    response = client.patch(f"/api/songs/{song_id}", json={"bpm": 123})
    assert response.status_code == 400
    assert response.json()["detail"].startswith("Song BPM must be one of:")


def test_scoring_uses_rounded_sample_bpm_and_half_time(
    client,
    test_database,
    candidate_scoring,
):
    Session, tmp_path = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional", bpm=140)
        db.add(song)
        db.flush()

        path = tmp_path / "half-time.mp3"
        path.write_bytes(b"audio")
        db.add(
            Sample(
                filename="half-time.mp3",
                path=str(path),
                created_at=datetime.now(timezone.utc),
                bpm=68.2,
            )
        )
        db.commit()
        song_id = song.id

    response = client.get(f"/api/songs/{song_id}/candidates")
    assert response.status_code == 200
    candidate = response.json()["samples"][0]
    bpm_reason = next(
        reason
        for reason in candidate["score_reasons"]
        if reason["label"] == "BPM"
    )
    assert bpm_reason["points"] == candidate_scoring["bpm_exact"]
    assert "68.2" in bpm_reason["detail"]
    assert "70" in bpm_reason["detail"]
    assert "140" in bpm_reason["detail"]
