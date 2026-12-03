"""Tests for sample duplication, deletion, and retained ingest hashes."""

from datetime import datetime, timezone
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
import app.paths as paths
from app.database import Base, get_existing_content_hashes
from app.models import (
    ProcessedAudioHash,
    Sample,
    SampleTag,
    Song,
    Tag,
    TagCategory,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    library = tmp_path / "library"
    library.mkdir()
    monkeypatch.setattr(
        paths,
        "load_config",
        lambda: {"storage": {"library": str(library)}},
    )
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(database, "SessionLocal", Session)
    monkeypatch.setattr(web, "SessionLocal", Session)
    yield Session, library
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(test_database):
    return TestClient(web.app)


@pytest.fixture
def populated_sample(test_database):
    Session, library = test_database
    path = library / "sample.mp3"
    path.write_bytes(b"shared audio bytes")
    content_hash = sha256(path.read_bytes()).hexdigest()

    with Session() as db:
        song = Song(title="Song", status="provisional", bpm=120)
        category = TagCategory(
            name="Purpose",
            selection_mode="multiple",
            sort_order=10,
            active=True,
        )
        db.add_all([song, category])
        db.flush()
        tag = Tag(
            category_id=category.id,
            name="Chorus",
            sort_order=10,
            active=True,
        )
        db.add(tag)
        db.flush()

        ledger = ProcessedAudioHash(
            content_hash=content_hash,
            first_path=path.name,
        )
        sample = Sample(
            filename=path.name,
            title="Chorus take",
            content_hash=content_hash,
            path=path.name,
            created_at=datetime.now(timezone.utc),
            song_id=song.id,
            duration_seconds=20.0,
            preview_start_seconds=3.0,
            preview_end_seconds=12.0,
            bpm=120,
            beat_confidence=0.9,
            time_signature="4/4",
            time_signature_confidence=0.8,
            reconciliation_confidence="high",
            version="v2",
            analysis_error=None,
        )
        db.add_all([ledger, sample])
        db.flush()
        db.add(SampleTag(sample_id=sample.id, tag_id=tag.id))
        db.commit()
        return {
            "sample_id": sample.id,
            "song_id": song.id,
            "tag_id": tag.id,
            "path": path,
            "content_hash": content_hash,
        }


def test_duplicate_copies_metadata_tags_and_song_without_copying_file(
    client,
    test_database,
    populated_sample,
):
    response = client.post(
        f"/api/samples/{populated_sample['sample_id']}/duplicate"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] != populated_sample["sample_id"]
    assert body["title"] == "Chorus take"
    assert body["song"]["id"] == populated_sample["song_id"]
    assert body["preview_start_seconds"] == 3.0
    assert body["preview_end_seconds"] == 12.0
    assert [tag["id"] for tag in body["tags"]] == [
        populated_sample["tag_id"]
    ]

    Session, _ = test_database
    with Session() as db:
        original = db.get(Sample, populated_sample["sample_id"])
        duplicate = db.get(Sample, body["id"])
        assert duplicate.path == original.path
        assert duplicate.content_hash == original.content_hash

    assert list(populated_sample["path"].parent.glob("*.mp3")) == [
        populated_sample["path"]
    ]


def test_deleting_one_of_two_references_keeps_audio_file(
    client,
    populated_sample,
):
    duplicate = client.post(
        f"/api/samples/{populated_sample['sample_id']}/duplicate"
    ).json()

    response = client.delete(
        f"/api/samples/{populated_sample['sample_id']}"
    )

    assert response.status_code == 200
    assert response.json()["file_deleted"] is False
    assert populated_sample["path"].is_file()
    assert client.get(f"/api/samples/{duplicate['id']}/audio").status_code == 200


def test_deleting_final_reference_removes_file_but_retains_hash(
    client,
    test_database,
    populated_sample,
    monkeypatch,
):
    response = client.delete(
        f"/api/samples/{populated_sample['sample_id']}"
    )

    assert response.status_code == 200
    assert response.json() == {
        "sample_id": populated_sample["sample_id"],
        "file_deleted": True,
        "hash_retained": True,
    }
    assert not populated_sample["path"].exists()

    Session, _ = test_database
    monkeypatch.setattr(database, "SessionLocal", Session)
    assert get_existing_content_hashes(
        {populated_sample["content_hash"]}
    ) == {populated_sample["content_hash"]}

    with Session() as db:
        ledger = db.scalar(
            select(ProcessedAudioHash).where(
                ProcessedAudioHash.content_hash
                == populated_sample["content_hash"]
            )
        )
        assert ledger is not None
        assert db.get(Sample, populated_sample["sample_id"]) is None


def test_duplicate_and_delete_unknown_sample_return_404(client):
    assert client.post("/api/samples/999/duplicate").status_code == 404
    assert client.delete("/api/samples/999").status_code == 404
