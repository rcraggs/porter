"""Tests for deterministic song candidate scoring."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import RecordingSession, Sample, SampleTag, Song, Tag, TagCategory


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


def test_candidate_scoring_ranks_compatible_unassigned_sample_first(
    client,
    test_database,
    candidate_scoring,
):
    Session, tmp_path = test_database
    with Session() as db:
        quality = TagCategory(
            name="Quality",
            selection_mode="single",
            sort_order=10,
            active=True,
            applies_to_samples=True,
            applies_to_songs=True,
        )
        status = TagCategory(
            name="Sample Status",
            selection_mode="single",
            sort_order=20,
            active=True,
            applies_to_samples=True,
            applies_to_songs=False,
        )
        db.add_all([quality, status])
        db.flush()
        great = Tag(category_id=quality.id, name="Great", sort_order=10, active=True)
        pinned = Tag(category_id=status.id, name="Pinned", sort_order=10, active=True)
        db.add_all([great, pinned])

        song = Song(title="Song", status="provisional", bpm=120)
        other_song = Song(title="Other", status="provisional")
        db.add_all([song, other_song])
        db.flush()

        good_path = tmp_path / "good.mp3"
        weak_path = tmp_path / "weak.mp3"
        good_path.write_bytes(b"good")
        weak_path.write_bytes(b"weak")
        strong = Sample(
            filename="good.mp3",
            path=str(good_path),
            created_at=datetime.now(timezone.utc),
            bpm=60,
        )
        weak = Sample(
            filename="weak.mp3",
            path=str(weak_path),
            created_at=datetime.now(timezone.utc),
            bpm=95,
            song_id=other_song.id,
        )
        db.add_all([strong, weak])
        db.flush()
        db.add_all([
            SampleTag(sample_id=strong.id, tag_id=great.id),
            SampleTag(sample_id=strong.id, tag_id=pinned.id),
        ])
        db.commit()
        song_id = song.id

    response = client.get(f"/api/songs/{song_id}/candidates")
    assert response.status_code == 200
    samples = response.json()["samples"]
    assert samples[0]["filename"] == "good.mp3"
    assert samples[0]["score"] > samples[1]["score"]
    reasons = {
        reason["label"]: reason
        for reason in samples[0]["score_reasons"]
    }
    assert reasons["BPM"] == {
        "label": "BPM",
        "points": candidate_scoring["bpm_exact"],
        "detail": "sample 60.0 → 60; song 120 BPM",
    }
    assert reasons["Quality"] == {
        "label": "Quality",
        "points": candidate_scoring["quality_great"],
        "detail": "Great",
    }
    assert reasons["Pinned"]["points"] == candidate_scoring["pinned"]
    assert reasons["Unassigned"]["points"] == candidate_scoring["unassigned"]


def test_candidate_without_song_bpm_still_has_non_bpm_score(
    client,
    test_database,
    candidate_scoring,
):
    Session, tmp_path = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional")
        db.add(song)
        db.flush()
        path = tmp_path / "candidate.mp3"
        path.write_bytes(b"audio")
        db.add(
            Sample(
                filename="candidate.mp3",
                path=str(path),
                created_at=datetime.now(timezone.utc),
                bpm=120,
            )
        )
        db.commit()
        song_id = song.id

    response = client.get(f"/api/songs/{song_id}/candidates")
    assert response.status_code == 200
    candidate = response.json()["samples"][0]
    assert candidate["score"] >= 15
    bpm_reason = next(
        reason
        for reason in candidate["score_reasons"]
        if reason["label"] == "BPM"
    )
    assert bpm_reason == {
        "label": "BPM",
        "points": 0,
        "detail": "Song BPM not set",
    }



def test_requested_purpose_gets_strong_bonus_and_changes_ranking(
    client,
    test_database,
    candidate_scoring,
):
    Session, tmp_path = test_database
    with Session() as db:
        purpose = TagCategory(
            name="Purpose",
            selection_mode="multiple",
            sort_order=10,
            active=True,
            applies_to_samples=True,
            applies_to_songs=False,
        )
        db.add(purpose)
        db.flush()
        bridge = Tag(
            category_id=purpose.id,
            name="Bridge",
            sort_order=10,
            active=True,
        )
        verse = Tag(
            category_id=purpose.id,
            name="Verse",
            sort_order=20,
            active=True,
        )
        song = Song(title="Song", status="provisional", bpm=120)
        db.add_all([bridge, verse, song])
        db.flush()

        bridge_path = tmp_path / "bridge.mp3"
        verse_path = tmp_path / "verse.mp3"
        bridge_path.write_bytes(b"bridge")
        verse_path.write_bytes(b"verse")
        bridge_sample = Sample(
            filename="bridge.mp3",
            path=str(bridge_path),
            created_at=datetime.now(timezone.utc),
            bpm=120,
        )
        verse_sample = Sample(
            filename="verse.mp3",
            path=str(verse_path),
            created_at=datetime.now(timezone.utc),
            bpm=120,
        )
        db.add_all([bridge_sample, verse_sample])
        db.flush()
        db.add_all([
            SampleTag(sample_id=bridge_sample.id, tag_id=bridge.id),
            SampleTag(sample_id=verse_sample.id, tag_id=verse.id),
        ])
        db.commit()
        song_id = song.id

    response = client.get(
        f"/api/songs/{song_id}/candidates?purpose=Bridge"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["requested_purpose"] == "Bridge"
    assert body["samples"][0]["filename"] == "bridge.mp3"

    purpose_reason = next(
        reason
        for reason in body["samples"][0]["score_reasons"]
        if reason["label"] == "Purpose"
    )
    assert purpose_reason == {
        "label": "Purpose",
        "points": candidate_scoring["requested_purpose"],
        "detail": "Requested Purpose: Bridge",
    }

    verse_candidate = next(
        sample
        for sample in body["samples"]
        if sample["filename"] == "verse.mp3"
    )
    assert body["samples"][0]["score"] > verse_candidate["score"]


def test_requested_purpose_does_not_filter_other_candidates(
    client,
    test_database,
    candidate_scoring,
):
    Session, tmp_path = test_database
    with Session() as db:
        song = Song(title="Song", status="provisional")
        db.add(song)
        db.flush()
        path = tmp_path / "untagged.mp3"
        path.write_bytes(b"audio")
        db.add(
            Sample(
                filename="untagged.mp3",
                path=str(path),
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        song_id = song.id

    response = client.get(
        f"/api/songs/{song_id}/candidates?purpose=Bridge"
    )

    assert response.status_code == 200
    assert [
        sample["filename"]
        for sample in response.json()["samples"]
    ] == ["untagged.mp3"]



def _reason(candidate, label):
    return next(
        reason
        for reason in candidate["score_reasons"]
        if reason["label"] == label
    )
