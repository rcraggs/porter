"""Tests for the music-samples web routes."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.paths as paths
import app.web as web
from app.database import Base
from app.models import (
    RecordingSession,
    Sample,
    SampleTag,
    Song,
    Tag,
    TagCategory,
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Provide an isolated SQLite database for each test."""

    database_path = tmp_path / "test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
        },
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

    library = tmp_path / "library"
    library.mkdir()
    monkeypatch.setattr(
        paths,
        "load_config",
        lambda: {"storage": {"library": str(library)}},
    )
    yield TestSessionLocal, library

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(test_database):
    """Provide a FastAPI test client using the test database."""

    return TestClient(web.app)


@pytest.fixture
def audio_sample(test_database):
    """Create one sample with a real temporary audio file."""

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
            path=audio_path.name,
            created_at=datetime(
                2026,
                11,
                27,
                10,
                0,
                tzinfo=timezone.utc,
            ),
            session_id=recording_session.id,
            duration_seconds=20.0,
        )

        db.add(sample)
        db.commit()
        db.refresh(sample)

        return sample.id, audio_path


@pytest.fixture
def second_audio_sample(test_database):
    """Create a second sample for multi-sample tests."""

    TestSessionLocal, tmp_path = test_database

    audio_path = tmp_path / "second.mp3"
    audio_path.write_bytes(b"second sample audio")

    with TestSessionLocal() as db:
        sample = Sample(
            filename="second.mp3",
            path=audio_path.name,
            created_at=datetime(
                2026,
                11,
                27,
                11,
                0,
                tzinfo=timezone.utc,
            ),
        )

        db.add(sample)
        db.commit()
        db.refresh(sample)

        return sample.id, audio_path


@pytest.fixture
def tag_data(test_database):
    """Create representative active and inactive tag data."""

    TestSessionLocal, _ = test_database

    with TestSessionLocal() as db:
        purpose = TagCategory(
            name="Purpose",
            selection_mode="multiple",
            sort_order=10,
            active=True,
        )

        quality = TagCategory(
            name="Quality",
            selection_mode="single",
            sort_order=20,
            active=True,
        )

        inactive_category = TagCategory(
            name="Retired category",
            selection_mode="multiple",
            sort_order=30,
            active=False,
        )

        db.add_all(
            [
                purpose,
                quality,
                inactive_category,
            ]
        )

        db.flush()

        verse = Tag(
            category_id=purpose.id,
            name="Verse",
            sort_order=10,
            active=True,
        )

        chorus = Tag(
            category_id=purpose.id,
            name="Chorus",
            sort_order=20,
            active=True,
        )

        inactive_purpose = Tag(
            category_id=purpose.id,
            name="Retired purpose",
            sort_order=30,
            active=False,
        )

        great = Tag(
            category_id=quality.id,
            name="Great",
            sort_order=10,
            active=True,
        )

        good = Tag(
            category_id=quality.id,
            name="Good",
            sort_order=20,
            active=True,
        )

        inactive_category_tag = Tag(
            category_id=inactive_category.id,
            name="Retired tag",
            sort_order=10,
            active=True,
        )

        db.add_all(
            [
                verse,
                chorus,
                inactive_purpose,
                great,
                good,
                inactive_category_tag,
            ]
        )

        db.commit()

        return {
            "purpose_id": purpose.id,
            "quality_id": quality.id,
            "inactive_category_id": inactive_category.id,
            "verse_id": verse.id,
            "chorus_id": chorus.id,
            "inactive_purpose_id": inactive_purpose.id,
            "great_id": great.id,
            "good_id": good.id,
            "inactive_category_tag_id": (
                inactive_category_tag.id
            ),
        }


# Audio routes


def test_full_audio_file(
    client,
    audio_sample,
):
    sample_id, audio_path = audio_sample

    response = client.get(
        f"/api/samples/{sample_id}/audio"
    )

    assert response.status_code == 200
    assert response.content == audio_path.read_bytes()
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers[
        "content-type"
    ].startswith("audio/mpeg")


def test_partial_audio_range(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/api/samples/{sample_id}/audio",
        headers={
            "Range": "bytes=5-9",
        },
    )

    assert response.status_code == 206
    assert response.content == b"56789"
    assert response.headers[
        "content-range"
    ] == "bytes 5-9/20"
    assert response.headers["content-length"] == "5"
    assert response.headers["accept-ranges"] == "bytes"


def test_open_ended_range(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get(
        f"/api/samples/{sample_id}/audio",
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
        f"/api/samples/{sample_id}/audio",
        headers={
            "Range": "bytes=15-999",
        },
    )

    assert response.status_code == 206
    assert response.content == b"fghij"
    assert response.headers[
        "content-range"
    ] == "bytes 15-19/20"


def test_unknown_audio_sample_returns_404(
    client,
):
    response = client.get(
        "/api/samples/999/audio"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Sample not found"
    )


def test_missing_audio_file_returns_404(
    client,
    test_database,
):
    TestSessionLocal, library = test_database
    missing_path = library / "missing.mp3"

    with TestSessionLocal() as db:
        sample = Sample(
            filename="missing.mp3",
            path=missing_path.name,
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
        f"/api/samples/{sample_id}/audio"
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
        f"/api/samples/{sample_id}/audio",
        headers={
            "Range": range_header,
        },
    )

    assert response.status_code == 416


# Tag-category routes


def test_get_tag_categories(
    client,
    tag_data,
):
    response = client.get("/api/tag-categories")

    assert response.status_code == 200

    assert response.json() == [
        {
            "id": tag_data["purpose_id"],
            "name": "Purpose",
            "selection_mode": "multiple",
            "applies_to_samples": True,
            "color": "blue",
            "applies_to_songs": True,
            "tags": [
                {
                    "id": tag_data["verse_id"],
                    "name": "Verse",
                },
                {
                    "id": tag_data["chorus_id"],
                    "name": "Chorus",
                },
            ],
        },
        {
            "id": tag_data["quality_id"],
            "name": "Quality",
            "selection_mode": "single",
            "color": "blue",
            "applies_to_samples": True,
            "applies_to_songs": True,
            "tags": [
                {
                    "id": tag_data["great_id"],
                    "name": "Great",
                },
                {
                    "id": tag_data["good_id"],
                    "name": "Good",
                },
            ],
        },
    ]


def test_tag_categories_exclude_inactive_categories(
    client,
    tag_data,
):
    response = client.get("/api/tag-categories")

    assert response.status_code == 200

    category_ids = {
        category["id"]
        for category in response.json()
    }

    assert (
        tag_data["inactive_category_id"]
        not in category_ids
    )


def test_tag_categories_exclude_inactive_tags(
    client,
    tag_data,
):
    response = client.get("/api/tag-categories")

    assert response.status_code == 200

    returned_tag_ids = {
        tag["id"]
        for category in response.json()
        for tag in category["tags"]
    }

    assert (
        tag_data["inactive_purpose_id"]
        not in returned_tag_ids
    )


def test_tag_categories_are_returned_in_sort_order(
    client,
    tag_data,
):
    response = client.get("/api/tag-categories")

    assert response.status_code == 200

    assert [
        category["name"]
        for category in response.json()
    ] == [
        "Purpose",
        "Quality",
    ]


def test_tags_are_returned_in_sort_order(
    client,
    tag_data,
):
    response = client.get("/api/tag-categories")

    purpose = next(
        category
        for category in response.json()
        if category["id"] == tag_data["purpose_id"]
    )

    assert [
        tag["name"]
        for tag in purpose["tags"]
    ] == [
        "Verse",
        "Chorus",
    ]


# Generic sample-tag updating


def test_update_sample_tags_multiple(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
                tag_data["chorus_id"],
            ],
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "sample_id": sample_id,
        "category_id": tag_data["purpose_id"],
        "tag_ids": [
            tag_data["verse_id"],
            tag_data["chorus_id"],
        ],
    }

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag)
            .where(
                SampleTag.sample_id == sample_id
            )
            .order_by(SampleTag.tag_id)
        ).all()

        assert {
            assignment.tag_id
            for assignment in assignments
        } == {
            tag_data["verse_id"],
            tag_data["chorus_id"],
        }


def test_duplicate_tag_ids_are_removed(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
                tag_data["verse_id"],
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["tag_ids"] == [
        tag_data["verse_id"],
    ]

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag).where(
                SampleTag.sample_id == sample_id
            )
        ).all()

        assert len(assignments) == 1


def test_update_single_category_with_one_tag(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["good_id"],
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["tag_ids"] == [
        tag_data["good_id"],
    ]


def test_single_category_rejects_multiple_tags(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["good_id"],
                tag_data["great_id"],
            ],
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Quality allows only one selected tag"
    )


def test_single_category_selection_can_be_replaced(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    first_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["good_id"],
            ],
        },
    )

    assert first_response.status_code == 200

    second_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["great_id"],
            ],
        },
    )

    assert second_response.status_code == 200

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag)
            .where(
                SampleTag.sample_id == sample_id
            )
        ).all()

        assert [
            assignment.tag_id
            for assignment in assignments
        ] == [
            tag_data["great_id"],
        ]


def test_replacing_one_category_preserves_other_categories(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    purpose_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
            ],
        },
    )

    assert purpose_response.status_code == 200

    quality_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["good_id"],
            ],
        },
    )

    assert quality_response.status_code == 200

    replace_quality_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["great_id"],
            ],
        },
    )

    assert replace_quality_response.status_code == 200

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag).where(
                SampleTag.sample_id == sample_id
            )
        ).all()

        assert {
            assignment.tag_id
            for assignment in assignments
        } == {
            tag_data["verse_id"],
            tag_data["great_id"],
        }


def test_sample_tags_can_be_cleared(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    initial_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
                tag_data["chorus_id"],
            ],
        },
    )

    assert initial_response.status_code == 200

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [],
        },
    )

    assert response.status_code == 200
    assert response.json()["tag_ids"] == []

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag).where(
                SampleTag.sample_id == sample_id
            )
        ).all()

        assert assignments == []


def test_update_tags_for_unknown_sample_returns_404(
    client,
    tag_data,
):
    response = client.put(
        "/api/samples/999/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
            ],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Sample not found"
    )


def test_update_tags_for_unknown_category_returns_404(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/999",
        json={
            "tag_ids": [
                tag_data["verse_id"],
            ],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Tag category not found"
    )


def test_update_tags_for_inactive_category_returns_404(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['inactive_category_id']}",
        json={
            "tag_ids": [
                tag_data["inactive_category_tag_id"],
            ],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Tag category not found"
    )


def test_update_tags_rejects_unknown_tag(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [999],
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == {
        "message": "Unknown tag IDs",
        "tag_ids": [999],
    }


def test_update_tags_rejects_tag_from_wrong_category(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["good_id"],
            ],
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == {
        "message": (
            "Tags do not belong to this active category"
        ),
        "tag_ids": [
            tag_data["good_id"],
        ],
    }


def test_update_tags_rejects_inactive_tag(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["inactive_purpose_id"],
            ],
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == {
        "message": (
            "Tags do not belong to this active category"
        ),
        "tag_ids": [
            tag_data["inactive_purpose_id"],
        ],
    }


def test_failed_tag_update_preserves_existing_assignments(
    client,
    audio_sample,
    tag_data,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    initial_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
            ],
        },
    )

    assert initial_response.status_code == 200

    failed_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [999],
        },
    )

    assert failed_response.status_code == 422

    with TestSessionLocal() as db:
        assignments = db.scalars(
            select(SampleTag).where(
                SampleTag.sample_id == sample_id
            )
        ).all()

        assert [
            assignment.tag_id
            for assignment in assignments
        ] == [
            tag_data["verse_id"],
        ]


# Samples list and selected tags


def test_samples_include_empty_tags_list(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample

    response = client.get("/api/samples")

    assert response.status_code == 200

    sample = next(
        item
        for item in response.json()
        if item["id"] == sample_id
    )

    assert sample["tags"] == []


def test_samples_include_selected_tags(
    client,
    audio_sample,
    tag_data,
):
    sample_id, _ = audio_sample

    purpose_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['purpose_id']}",
        json={
            "tag_ids": [
                tag_data["verse_id"],
                tag_data["chorus_id"],
            ],
        },
    )

    assert purpose_response.status_code == 200

    quality_response = client.put(
        f"/api/samples/{sample_id}/tags/"
        f"{tag_data['quality_id']}",
        json={
            "tag_ids": [
                tag_data["great_id"],
            ],
        },
    )

    assert quality_response.status_code == 200

    response = client.get("/api/samples")

    assert response.status_code == 200

    sample = next(
        item
        for item in response.json()
        if item["id"] == sample_id
    )

    assert sample["tags"] == [
        {
            "id": tag_data["verse_id"],
            "name": "Verse",
            "category_id": tag_data["purpose_id"],
            "category": "Purpose",
            "color": "blue",
        },
        {
            "id": tag_data["chorus_id"],
            "name": "Chorus",
            "category_id": tag_data["purpose_id"],
            "category": "Purpose",
            "color": "blue",
        },
        {
            "id": tag_data["great_id"],
            "name": "Great",
            "category_id": tag_data["quality_id"],
            "category": "Quality",
            "color": "blue",
        },
    ]

# Editable sample titles


def test_update_sample_title_does_not_change_filename_or_path(
    client,
    audio_sample,
    test_database,
):
    sample_id, audio_path = audio_sample
    TestSessionLocal, _ = test_database

    response = client.patch(
        f"/api/samples/{sample_id}",
        json={"title": "Quiet chorus idea"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == sample_id
    assert body["title"] == "Quiet chorus idea"
    assert body["filename"] == "sample.mp3"
    assert body["bpm"] is None

    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        assert sample.title == "Quiet chorus idea"
        assert sample.filename == "sample.mp3"
        assert sample.path == audio_path.name


def test_sample_title_can_be_cleared(client, audio_sample):
    sample_id, _ = audio_sample
    client.patch(
        f"/api/samples/{sample_id}",
        json={"title": "Temporary title"},
    )
    response = client.patch(
        f"/api/samples/{sample_id}",
        json={"title": None},
    )
    assert response.status_code == 200
    assert response.json()["title"] is None


def test_update_unknown_sample_returns_404(client):
    response = client.patch(
        "/api/samples/999",
        json={"title": "Missing"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Sample not found"


def test_samples_return_editable_title(client, audio_sample):
    sample_id, _ = audio_sample
    update_response = client.patch(
        f"/api/samples/{sample_id}",
        json={"title": "Verse sketch"},
    )
    assert update_response.status_code == 200

    response = client.get("/api/samples")
    assert response.status_code == 200
    sample = next(
        item for item in response.json()
        if item["id"] == sample_id
    )
    assert sample["title"] == "Verse sketch"
    assert sample["filename"] == "sample.mp3"


# Sample review status


def test_review_sample_sets_review_timestamp(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database

    response = client.post(f"/api/samples/{sample_id}/review")

    assert response.status_code == 200
    assert response.json()["triaged_at"] is not None
    assert response.json()["reviewed"] is True
    with TestSessionLocal() as db:
        reviewed_at = db.get(Sample, sample_id).triaged_at
        assert reviewed_at is not None

    second_response = client.post(f"/api/samples/{sample_id}/review")
    assert second_response.status_code == 200
    assert second_response.json()["triaged_at"] == response.json()["triaged_at"]


def test_assignment_does_not_review_sample(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        song = Song(title="A song")
        db.add(song)
        db.commit()
        db.refresh(song)
        song_id = song.id

    response = client.patch(
        f"/api/samples/{sample_id}/song",
        json={"song_id": song_id},
    )

    assert response.status_code == 200
    assert response.json()["song_id"] == song_id
    assert response.json()["triaged_at"] is None
    assert response.json()["reviewed"] is False
    with TestSessionLocal() as db:
        assert db.get(Sample, sample_id).triaged_at is None


def test_legacy_triage_moves_preserve_review_status(
    client,
    audio_sample,
):
    sample_id, _ = audio_sample
    client.post(f"/api/samples/{sample_id}/review")

    inbox_response = client.post(f"/api/samples/{sample_id}/triage/inbox")
    unassigned_response = client.post(
        f"/api/samples/{sample_id}/triage/unassigned"
    )

    assert inbox_response.json()["reviewed"] is True
    assert unassigned_response.json()["reviewed"] is True
    assert (
        inbox_response.json()["triaged_at"]
        == unassigned_response.json()["triaged_at"]
    )


def test_creating_song_does_not_review_sample(client, audio_sample):
    sample_id, _ = audio_sample

    response = client.post(f"/api/songs/from-sample/{sample_id}")

    assert response.status_code == 200
    samples_response = client.get("/api/samples")
    sample = next(item for item in samples_response.json() if item["id"] == sample_id)
    assert sample["triaged_at"] is None
    assert sample["reviewed"] is False


def test_duplicate_starts_unreviewed(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    client.post(f"/api/samples/{sample_id}/review")

    response = client.post(f"/api/samples/{sample_id}/duplicate")

    assert response.status_code == 200
    assert response.json()["triaged_at"] is None
    assert response.json()["reviewed"] is False
    assert response.json()["id"] != sample_id


# Editable sample BPM


def test_sample_bpm_can_be_overwritten(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        sample.bpm = 123.4
        db.commit()

    response = client.patch(f"/api/samples/{sample_id}", json={"bpm": 120})
    assert response.status_code == 200
    assert response.json()["bpm"] == 120
    with TestSessionLocal() as db:
        assert db.get(Sample, sample_id).bpm == 120


def test_sample_bpm_can_be_cleared(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        sample.bpm = 120
        db.commit()

    response = client.patch(f"/api/samples/{sample_id}", json={"bpm": None})
    assert response.status_code == 200
    assert response.json()["bpm"] is None
    with TestSessionLocal() as db:
        assert db.get(Sample, sample_id).bpm is None


def test_sample_bpm_rejects_value_outside_controlled_set(client, audio_sample):
    sample_id, _ = audio_sample
    response = client.patch(f"/api/samples/{sample_id}", json={"bpm": 123})
    assert response.status_code == 400
    assert response.json()["detail"].startswith("Sample BPM must be one of:")


def test_updating_sample_title_preserves_existing_bpm(
    client,
    audio_sample,
    test_database,
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        sample.bpm = 130
        db.commit()

    response = client.patch(f"/api/samples/{sample_id}", json={"title": "Renamed"})
    assert response.status_code == 200
    assert response.json()["title"] == "Renamed"
    assert response.json()["bpm"] == 130


# Editable sample preview range


def test_sample_preview_range_can_be_saved(client, audio_sample, test_database):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    response = client.patch(
        f"/api/samples/{sample_id}",
        json={
            "preview_start_seconds": 3.25,
            "preview_end_seconds": 14.75,
        },
    )
    assert response.status_code == 200
    assert response.json()["preview_start_seconds"] == 3.25
    assert response.json()["preview_end_seconds"] == 14.75
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        assert sample.preview_start_seconds == 3.25
        assert sample.preview_end_seconds == 14.75


def test_sample_preview_range_can_be_reset(client, audio_sample):
    sample_id, _ = audio_sample
    client.patch(
        f"/api/samples/{sample_id}",
        json={"preview_start_seconds": 3.0, "preview_end_seconds": 10.0},
    )
    response = client.patch(
        f"/api/samples/{sample_id}",
        json={"preview_start_seconds": None, "preview_end_seconds": None},
    )
    assert response.status_code == 200
    assert response.json()["preview_start_seconds"] is None
    assert response.json()["preview_end_seconds"] is None


@pytest.mark.parametrize(
    ("method", "url_suffix", "payload"),
    [
        ("patch", "", {"preview_start_seconds": 3.0}),
        ("put", "/preview", {"start_seconds": 3.0, "end_seconds": None}),
    ],
)
def test_preview_change_does_not_invalidate_loudness(
    client, audio_sample, test_database, method, url_suffix, payload
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        sample.loudness_lufs = -24.1
        db.commit()

    response = getattr(client, method)(
        f"/api/samples/{sample_id}{url_suffix}",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["loudness_lufs"] == -24.1


def test_unchanged_preview_preserves_loudness(
    client, audio_sample, test_database
):
    sample_id, _ = audio_sample
    TestSessionLocal, _ = test_database
    with TestSessionLocal() as db:
        sample = db.get(Sample, sample_id)
        sample.preview_start_seconds = 2.0
        sample.preview_end_seconds = 10.0
        sample.loudness_lufs = -24.1
        db.commit()

    response = client.patch(
        f"/api/samples/{sample_id}",
        json={
            "preview_start_seconds": 2.0,
            "preview_end_seconds": 10.0,
        },
    )

    assert response.status_code == 200
    assert response.json()["loudness_lufs"] == -24.1


@pytest.mark.parametrize(
    ("start", "end", "detail"),
    [
        (-1.0, 5.0, "Preview start must not be negative"),
        (5.0, 5.1, "Preview must be at least 0.25 seconds long"),
        (5.0, 21.0, "Preview end must not exceed sample duration"),
        (10.0, 5.0, "Preview must be at least 0.25 seconds long"),
    ],
)
def test_sample_preview_range_rejects_invalid_values(
    client, audio_sample, start, end, detail
):
    sample_id, _ = audio_sample
    response = client.patch(
        f"/api/samples/{sample_id}",
        json={
            "preview_start_seconds": start,
            "preview_end_seconds": end,
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == detail


def test_samples_return_preview_range(client, audio_sample):
    sample_id, _ = audio_sample
    client.patch(
        f"/api/samples/{sample_id}",
        json={"preview_start_seconds": 2.0, "preview_end_seconds": 8.0},
    )
    response = client.get("/api/samples")
    sample = next(item for item in response.json() if item["id"] == sample_id)
    assert sample["preview_start_seconds"] == 2.0
    assert sample["preview_end_seconds"] == 8.0
