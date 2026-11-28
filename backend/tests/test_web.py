"""Tests for web audio routes."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.web as web
from app.database import Base
from app.models import MetadataOption, RecordingSession, Sample

@pytest.fixture
def metadata_options(test_database):
    TestSessionLocal, _ = test_database

    with TestSessionLocal() as db:
        db.add_all(
            [
                MetadataOption(
                    category="purpose",
                    value="Verse",
                    sort_order=10,
                    active=True,
                ),
                MetadataOption(
                    category="purpose",
                    value="Chorus",
                    sort_order=20,
                    active=True,
                ),
                MetadataOption(
                    category="purpose",
                    value="Retired",
                    sort_order=30,
                    active=False,
                ),
            ]
        )

        db.commit()

@pytest.fixture
def test_database(tmp_path, monkeypatch):
    database_path = tmp_path / "test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(engine)

    TestSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    monkeypatch.setattr(
        database,
        "SessionLocal",
        TestSessionLocal,
    )

    monkeypatch.setattr(
        web,
        "SessionLocal",
        TestSessionLocal,
    )

    yield TestSessionLocal, tmp_path

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def audio_sample(test_database):
    TestSessionLocal, tmp_path = test_database

    audio_path = tmp_path / "sample.mp3"
    audio_path.write_bytes(
        b"0123456789abcdefghij"
    )

    with TestSessionLocal() as db:
        recording_session = RecordingSession(
            session_id="session-001",
            started_at=datetime(
                2026,
                11,
                27,
                10,
                0,
                tzinfo=timezone.utc,
            ),
        )

        db.add(recording_session)
        db.flush()

        sample = Sample(
            filename="sample.mp3",
            path=str(audio_path),
            created_at=datetime(
                2026,
                11,
                27,
                10,
                0,
                tzinfo=timezone.utc,
            ),
            session_id=recording_session.id,
        )

        db.add(sample)
        db.commit()
        db.refresh(sample)

        return sample.id, audio_path


@pytest.fixture
def client():
    return TestClient(web.app)


def test_full_audio_file(
    client,
    audio_sample,
):
    sample_id, audio_path = audio_sample

    response = client.get(
        f"/samples/{sample_id}/audio"
    )

    assert response.status_code == 200
    assert response.content == (
        audio_path.read_bytes()
    )

    assert response.headers[
        "accept-ranges"
    ] == "bytes"

    assert response.headers[
        "content-type"
    ].startswith("audio/mpeg")


def test_partial_audio_range(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/samples/{sample_id}/audio",
        headers={
            "Range": "bytes=5-9",
        },
    )

    assert response.status_code == 206
    assert response.content == b"56789"

    assert response.headers[
        "content-range"
    ] == "bytes 5-9/20"

    assert response.headers[
        "content-length"
    ] == "5"

    assert response.headers[
        "accept-ranges"
    ] == "bytes"


def test_open_ended_range(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/samples/{sample_id}/audio",
        headers={
            "Range": "bytes=15-",
        },
    )

    assert response.status_code == 206
    assert response.content == b"fghij"

    assert response.headers[
        "content-range"
    ] == "bytes 15-19/20"


def test_range_end_is_clamped_to_file_size(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/samples/{sample_id}/audio",
        headers={
            "Range": "bytes=15-999",
        },
    )

    assert response.status_code == 206
    assert response.content == b"fghij"

    assert response.headers[
        "content-range"
    ] == "bytes 15-19/20"


def test_unknown_sample_returns_404(
    client,
    test_database,
):
    response = client.get(
        "/samples/999/audio"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Sample not found"
    )


def test_missing_audio_file_returns_404(
    client,
    test_database,
):
    TestSessionLocal, tmp_path = test_database

    missing_path = tmp_path / "missing.mp3"

    with TestSessionLocal() as db:
        sample = Sample(
            filename="missing.mp3",
            path=str(missing_path),
            created_at=datetime(
                2026,
                11,
                27,
                10,
                0,
                tzinfo=timezone.utc,
            ),
        )

        db.add(sample)
        db.commit()
        db.refresh(sample)

        sample_id = sample.id

    response = client.get(
        f"/samples/{sample_id}/audio"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Audio file not found"
    )


@pytest.mark.parametrize(
    "range_header",
    [
        "invalid",
        "bytes=abc-def",
        "bytes=10-5",
        "bytes=999-",
    ],
)
def test_invalid_ranges_return_416(
    client,
    audio_sample,
    range_header,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/samples/{sample_id}/audio",
        headers={
            "Range": range_header,
        },
    )

    assert response.status_code == 416

def test_update_sample_purpose(
    client,
    audio_sample,
    test_database,
    metadata_options
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    response = client.patch(
        f"/samples/{sample_id}",
        json={
            "purpose": [
                "Verse",
                "Chorus",
            ],
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": sample_id,
        "purpose": [
            "Verse",
            "Chorus",
        ],
    }

    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)

        assert sample.purpose == [
            "Verse",
            "Chorus",
        ]


def test_update_sample_purpose_can_be_cleared(
    client,
    audio_sample,
    test_database,
    metadata_options,
):
    sample_id, _ = audio_sample

    response = client.patch(
        f"/samples/{sample_id}",
        json={"purpose": []},
    )

    assert response.status_code == 200
    assert response.json()["purpose"] == []


def test_update_unknown_sample_returns_404(
    client,
    test_database,
):
    response = client.patch(
        "/samples/999",
        json={"purpose": ["Verse"]},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Sample not found"
    )

def test_get_metadata_options(
    client,
    metadata_options,
):
    response = client.get("/metadata/options")

    assert response.status_code == 200
    assert response.json() == {
        "purpose": [
            "Verse",
            "Chorus",
        ],
    }


def test_update_sample_rejects_unknown_purpose(
    client,
    audio_sample,
    metadata_options,
):
    sample_id, _ = audio_sample

    response = client.patch(
        f"/samples/{sample_id}",
        json={
            "purpose": [
                "Verse",
                "Unknown",
            ],
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == {
        "message": "Invalid purpose values",
        "values": ["Unknown"],
    }


def test_update_sample_rejects_inactive_purpose(
    client,
    audio_sample,
    metadata_options,
):
    sample_id, _ = audio_sample

    response = client.patch(
        f"/samples/{sample_id}",
        json={
            "purpose": ["Retired"],
        },
    )

    assert response.status_code == 422