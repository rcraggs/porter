"""Regression tests for requested Purpose candidate scoring."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample, SampleTag, Song, Tag, TagCategory


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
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
def purpose_candidates(test_database):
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
        db.add_all([bridge, verse])

        song = Song(
            title="Test song",
            status="provisional",
            bpm=120,
        )
        db.add(song)
        db.flush()

        bridge_path = tmp_path / "bridge.mp3"
        verse_path = tmp_path / "verse.mp3"
        untagged_path = tmp_path / "untagged.mp3"
        bridge_path.write_bytes(b"bridge")
        verse_path.write_bytes(b"verse")
        untagged_path.write_bytes(b"untagged")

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
        untagged_sample = Sample(
            filename="untagged.mp3",
            path=str(untagged_path),
            created_at=datetime.now(timezone.utc),
            bpm=120,
        )
        db.add_all([
            bridge_sample,
            verse_sample,
            untagged_sample,
        ])
        db.flush()

        db.add_all([
            SampleTag(
                sample_id=bridge_sample.id,
                tag_id=bridge.id,
            ),
            SampleTag(
                sample_id=verse_sample.id,
                tag_id=verse.id,
            ),
        ])
        db.commit()

        return song.id


def _purpose_reason(candidate):
    return next(
        reason
        for reason in candidate["score_reasons"]
        if reason["label"] == "Purpose"
    )


def test_bridge_request_gives_bridge_sample_configured_bonus(
    client,
    purpose_candidates,
    candidate_scoring,
):
    response = client.get(
        f"/api/songs/{purpose_candidates}/candidates?purpose=Bridge"
    )

    assert response.status_code == 200
    body = response.json()

    bridge = next(
        sample
        for sample in body["samples"]
        if sample["filename"] == "bridge.mp3"
    )

    assert body["requested_purpose"] == "Bridge"
    assert _purpose_reason(bridge) == {
        "label": "Purpose",
        "points": candidate_scoring["requested_purpose"],
        "detail": "Requested Purpose: Bridge",
    }


def test_requested_purpose_changes_relative_scores(
    client,
    purpose_candidates,
    candidate_scoring,
):
    bridge_response = client.get(
        f"/api/songs/{purpose_candidates}/candidates?purpose=Bridge"
    )
    verse_response = client.get(
        f"/api/songs/{purpose_candidates}/candidates?purpose=Verse"
    )

    assert bridge_response.status_code == 200
    assert verse_response.status_code == 200

    bridge_results = {
        sample["filename"]: sample
        for sample in bridge_response.json()["samples"]
    }
    verse_results = {
        sample["filename"]: sample
        for sample in verse_response.json()["samples"]
    }

    assert bridge_results["bridge.mp3"]["score"] > bridge_results["verse.mp3"]["score"]
    assert verse_results["verse.mp3"]["score"] > verse_results["bridge.mp3"]["score"]

    assert _purpose_reason(bridge_results["bridge.mp3"])["points"] == candidate_scoring["requested_purpose"]
    assert _purpose_reason(bridge_results["verse.mp3"])["points"] == candidate_scoring["missing_purpose"]
    assert _purpose_reason(verse_results["verse.mp3"])["points"] == candidate_scoring["requested_purpose"]
    assert _purpose_reason(verse_results["bridge.mp3"])["points"] == candidate_scoring["missing_purpose"]


def test_requested_purpose_does_not_filter_non_matching_samples(
    client,
    purpose_candidates,
    candidate_scoring,
):
    response = client.get(
        f"/api/songs/{purpose_candidates}/candidates?purpose=Bridge"
    )

    assert response.status_code == 200
    filenames = {
        sample["filename"]
        for sample in response.json()["samples"]
    }

    assert filenames == {
        "bridge.mp3",
        "verse.mp3",
        "untagged.mp3",
    }

    untagged = next(
        sample
        for sample in response.json()["samples"]
        if sample["filename"] == "untagged.mp3"
    )
    assert _purpose_reason(untagged)["points"] == candidate_scoring["untagged_purpose"]
