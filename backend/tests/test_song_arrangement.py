"""Tests for persistent song sample arrangement ordering."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import Sample, Song, Tag, TagCategory, SampleTag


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
    yield Session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(test_database):
    return TestClient(web.app)


@pytest.fixture
def arrangement_data(test_database):
    Session = test_database
    with Session() as db:
        song = Song(title="Arrangement")
        second_song = Song(title="Other")
        status_category = TagCategory(
            name="Sample Status",
            selection_mode="single",
            sort_order=10,
            active=True,
        )
        purpose_category = TagCategory(
            name="Purpose",
            selection_mode="multiple",
            sort_order=20,
            active=True,
        )
        db.add_all([song, second_song, status_category, purpose_category])
        db.flush()
        hidden = Tag(
            category_id=status_category.id,
            name="Hidden",
            sort_order=10,
            active=True,
        )
        redundant = Tag(
            category_id=status_category.id,
            name="Redundant",
            sort_order=20,
            active=True,
        )
        db.add_all([hidden, redundant])
        db.flush()

        base = datetime.now(timezone.utc)
        samples = [
            Sample(
                filename=f"take-{index}.wav",
                title=f"Take {index}",
                path=f"take-{index}.wav",
                created_at=base + timedelta(seconds=index),
                song_id=song.id,
                duration_seconds=10,
            )
            for index in range(1, 4)
        ]
        db.add_all(samples)
        db.flush()
        db.commit()
        for position, sample in enumerate(samples, start=1):
            sample.song_order = position
        db.commit()
        return {
            "song_id": song.id,
            "second_song_id": second_song.id,
            "sample_ids": [sample.id for sample in samples],
            "hidden_tag_id": hidden.id,
            "redundant_tag_id": redundant.id,
        }


def test_reorder_song_samples(client, arrangement_data):
    song_id = arrangement_data["song_id"]
    sample_ids = list(reversed(arrangement_data["sample_ids"]))

    response = client.post(
        f"/api/songs/{song_id}/reorder",
        json={"ordered_ids": sample_ids},
    )

    assert response.status_code == 200
    detail = client.get(f"/api/songs/{song_id}")
    assert [sample["id"] for sample in detail.json()["samples"]] == sample_ids
    assert [
        sample["song_order"] for sample in detail.json()["samples"]
    ] == [1, 2, 3]


def test_status_change_removes_order_and_reactivation_appends(
    client,
    arrangement_data,
    test_database,
):
    Session = test_database
    song_id = arrangement_data["song_id"]
    sample_id = arrangement_data["sample_ids"][0]

    status_category = client.get("/api/tag-categories").json()
    status_category_id = next(
        category["id"]
        for category in status_category
        if category["name"] == "Sample Status"
    )
    response = client.put(
        f"/api/samples/{sample_id}/tags/{status_category_id}",
        json={"tag_ids": [arrangement_data["hidden_tag_id"]]},
    )
    assert response.status_code == 200

    with Session() as db:
        sample = db.get(Sample, sample_id)
        assert sample.song_order is None

    response = client.put(
        f"/api/samples/{sample_id}/tags/{status_category_id}",
        json={"tag_ids": []},
    )
    assert response.status_code == 200

    with Session() as db:
        sample = db.get(Sample, sample_id)
        assert sample.song_order == 3


def test_duplicate_is_inserted_after_active_source(client, arrangement_data, test_database):
    Session = test_database
    song_id = arrangement_data["song_id"]
    source_id = arrangement_data["sample_ids"][1]

    response = client.post(f"/api/samples/{source_id}/duplicate")
    assert response.status_code == 200
    duplicate_id = response.json()["id"]

    detail = client.get(f"/api/songs/{song_id}")
    ids = [sample["id"] for sample in detail.json()["samples"]]
    assert ids.index(duplicate_id) == ids.index(source_id) + 1

    with Session() as db:
        duplicate = db.get(Sample, duplicate_id)
        assert duplicate.song_id == song_id
        assert duplicate.song_order == 3
