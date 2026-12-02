"""Tests for initial song BPM inherited from source samples."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample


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


def _sample(db, tmp_path, filename, bpm):
    path = tmp_path / filename
    path.write_bytes(b"audio")
    sample = Sample(
        filename=filename,
        path=str(path),
        created_at=datetime.now(timezone.utc),
        bpm=bpm,
    )
    db.add(sample)
    db.flush()
    return sample


def test_song_from_one_sample_inherits_rounded_bpm(client, test_database):
    Session, tmp_path = test_database
    with Session() as db:
        sample = _sample(db, tmp_path, "idea.mp3", 123.4)
        db.commit()
        sample_id = sample.id

    response = client.post(f"/api/songs/from-sample/{sample_id}")

    assert response.status_code == 200
    assert response.json()["song"]["bpm"] == 120


def test_song_from_one_sample_without_bpm_has_no_bpm(client, test_database):
    Session, tmp_path = test_database
    with Session() as db:
        sample = _sample(db, tmp_path, "idea.mp3", None)
        db.commit()
        sample_id = sample.id

    response = client.post(f"/api/songs/from-sample/{sample_id}")

    assert response.status_code == 200
    assert response.json()["song"]["bpm"] is None


def test_song_from_multiple_samples_uses_one_sample_with_bpm(
    client,
    test_database,
    monkeypatch,
):
    Session, tmp_path = test_database
    with Session() as db:
        no_bpm = _sample(db, tmp_path, "none.mp3", None)
        first = _sample(db, tmp_path, "first.mp3", 117.8)
        second = _sample(db, tmp_path, "second.mp3", 141.2)
        db.commit()
        ids = [no_bpm.id, first.id, second.id]

    # Make the random choice deterministic for the unit test.
    monkeypatch.setattr(web, "choice", lambda samples: samples[0])

    response = client.post(
        "/api/songs/from-samples",
        json={"sample_ids": ids},
    )

    assert response.status_code == 200
    assert response.json()["song"]["bpm"] == 120


def test_song_from_multiple_samples_without_any_bpm_has_no_bpm(
    client,
    test_database,
):
    Session, tmp_path = test_database
    with Session() as db:
        first = _sample(db, tmp_path, "first.mp3", None)
        second = _sample(db, tmp_path, "second.mp3", None)
        db.commit()
        ids = [first.id, second.id]

    response = client.post(
        "/api/songs/from-samples",
        json={"sample_ids": ids},
    )

    assert response.status_code == 200
    assert response.json()["song"]["bpm"] is None
