"""Regression tests for BPM provenance and safe re-analysis."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.paths as paths
import app.web as web
from app.analyse import BPMWorkerError
from app.database import Base
from app.models import Sample, Song
from app.web import _effective_range


@pytest.fixture
def database(tmp_path, monkeypatch):
    library = tmp_path / "library"
    library.mkdir()
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(paths, "load_config", lambda: {"storage": {"library": str(library)}})
    monkeypatch.setattr(web, "SessionLocal", Session)
    yield Session, library
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(database):
    return TestClient(web.app)


def add_sample(
    Session,
    library,
    filename,
    *,
    bpm=100.0,
    confidence=0.5,
    source="analysis",
    time_signature="4/4",
    song_id=None,
):
    path = library / filename
    path.write_bytes(filename.encode())
    with Session() as db:
        sample = Sample(
            filename=filename,
            path=filename,
            created_at=datetime.now(timezone.utc),
            bpm=bpm,
            beat_confidence=confidence,
            bpm_source=source,
            time_signature=time_signature,
            song_id=song_id,
        )
        db.add(sample)
        db.commit()
        db.refresh(sample)
        return sample.id


def test_allocation_state_does_not_change_review_state(client, database):
    Session, library = database
    sample_id = add_sample(Session, library, "allocation.wav")

    unallocated = client.post(
        f"/api/samples/{sample_id}/triage/unassigned"
    )
    assert unallocated.json()["allocation_status"] == "unallocated"
    assert unallocated.json()["triaged_at"] is None

    inbox = client.post(f"/api/samples/{sample_id}/triage/inbox")
    assert inbox.json()["allocation_status"] is None
    assert inbox.json()["triaged_at"] is None

    with Session() as db:
        assert db.get(Sample, sample_id).allocation_status is None


def test_manual_bpm_edit_and_clear_set_provenance(client, database):
    Session, library = database
    sample_id = add_sample(Session, library, "edit.wav")

    edited = client.patch(
        f"/api/samples/{sample_id}",
        json={"bpm": 120},
    )
    assert edited.status_code == 200
    assert edited.json()["bpm_source"] == "manual"
    assert edited.json()["beat_confidence"] is None

    cleared = client.patch(
        f"/api/samples/{sample_id}",
        json={"bpm": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["bpm"] is None
    assert cleared.json()["bpm_source"] is None
    assert cleared.json()["beat_confidence"] is None


def test_confirm_bpm_preserves_value_and_makes_it_manual(client, database):
    Session, library = database
    sample_id = add_sample(
        Session,
        library,
        "confirm.wav",
        bpm=41.2,
        confidence=0.87,
    )

    response = client.post(f"/api/samples/{sample_id}/confirm-bpm")

    assert response.status_code == 200
    assert response.json()["bpm"] == 41.2
    assert response.json()["bpm_source"] == "manual"
    assert response.json()["beat_confidence"] is None


def test_patch_with_same_unrounded_bpm_confirms_it(client, database):
    Session, library = database
    sample_id = add_sample(
        Session,
        library,
        "confirm-patch.wav",
        bpm=41.2,
        confidence=0.87,
    )

    response = client.patch(
        f"/api/samples/{sample_id}",
        json={"bpm": 41.2},
    )

    assert response.status_code == 200
    assert response.json()["bpm"] == 41.2
    assert response.json()["bpm_source"] == "manual"


def test_individual_and_bulk_song_inheritance_set_song_source(client, database):
    Session, library = database
    with Session() as db:
        song = Song(title="Song", bpm=120, time_signature="3/4")
        db.add(song)
        db.commit()
        song_id = song.id
    first_id = add_sample(
        Session, library, "first.wav", song_id=song_id, confidence=0.8
    )
    second_id = add_sample(
        Session, library, "second.wav", song_id=song_id, confidence=0.7
    )

    individual = client.post(
        f"/api/samples/{first_id}/inherit-song-metadata",
        json={"bpm": True, "time_signature": False},
    )
    assert individual.status_code == 200
    assert individual.json()["bpm"] == 120
    assert individual.json()["bpm_source"] == "song"
    assert individual.json()["beat_confidence"] is None

    bulk = client.post(
        f"/api/songs/{song_id}/apply-metadata-to-samples",
        json={"bpm": True, "time_signature": False},
    )
    assert bulk.status_code == 200
    assert bulk.json()["bpm_updated"] == 1
    with Session() as db:
        for sample_id in (first_id, second_id):
            sample = db.get(Sample, sample_id)
            assert sample.bpm_source == "song"
            assert sample.beat_confidence is None


@pytest.mark.parametrize(
    ("source", "initial_bpm", "expected_bpm", "updated"),
    [
        ("analysis", 90.0, 41.2, True),
        (None, 80.0, 41.2, True),
        ("manual", 120.0, 120.0, False),
        ("song", 130.0, 130.0, False),
    ],
)
def test_single_reanalysis_obeys_bpm_provenance(
    client,
    database,
    monkeypatch,
    source,
    initial_bpm,
    expected_bpm,
    updated,
):
    Session, library = database
    sample_id = add_sample(
        Session,
        library,
        f"{source or 'none'}.wav",
        bpm=initial_bpm,
        confidence=0.4,
        source=source,
        time_signature="6/8",
    )

    def analyse(files):
        assert len(files) == 1
        return [
            {
                **files[0],
                "duration_seconds": 2.0,
                "bpm": 41.2,
                "beat_confidence": 0.92,
                "analysis_error": None,
            }
        ]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    body = response.json()
    assert body["analysis"]["bpm_detected"] == 41.2
    assert body["analysis"]["bpm_updated"] is updated
    assert body["analysis"]["bpm_preserved_because"] == (
        None if updated else source
    )
    assert body["sample"]["bpm"] == expected_bpm
    assert body["sample"]["time_signature"] == "6/8"
    assert body["sample"]["bpm_source"] == ("analysis" if updated else source)


def test_single_per_file_failure_preserves_all_metadata(
    client, database, monkeypatch
):
    Session, library = database
    sample_id = add_sample(
        Session, library, "failed.wav", bpm=110, confidence=0.6
    )

    def analyse(files):
        return [
            {
                **files[0],
                "duration_seconds": None,
                "bpm": None,
                "beat_confidence": None,
                "analysis_error": "ValueError: no beats",
            }
        ]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    assert response.json()["analysis"]["analysis_error"] == "ValueError: no beats"
    assert response.json()["sample"]["bpm"] == 110
    assert response.json()["sample"]["bpm_source"] == "analysis"
    assert response.json()["sample"]["beat_confidence"] == 0.6
    assert response.json()["sample"]["time_signature"] == "4/4"


def test_worker_failure_returns_clear_error_without_changes(
    client, database, monkeypatch
):
    Session, library = database
    sample_id = add_sample(
        Session, library, "worker.wav", bpm=110, confidence=0.6
    )

    def fail(_files):
        raise BPMWorkerError("BPM worker not installed")

    monkeypatch.setattr(web, "analyse_bpm_batch", fail)
    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]
    with Session() as db:
        sample = db.get(Sample, sample_id)
        assert sample.bpm == 110
        assert sample.beat_confidence == 0.6
        assert sample.bpm_source == "analysis"


def test_single_reanalysis_refreshes_loudness_from_current_range(
    client, database, monkeypatch
):
    Session, library = database
    sample_id = add_sample(
        Session, library, "range.wav", time_signature="6/8", source="analysis"
    )
    with Session() as db:
        sample = db.get(Sample, sample_id)
        sample.duration_seconds = 20
        sample.preview_start_seconds = 4
        sample.preview_end_seconds = 13
        sample.loudness_lufs = -30
        db.commit()

    def analyse(files):
        assert files[0]["start_seconds"] == 4
        assert files[0]["end_seconds"] == 13
        return [{
            **files[0],
            "duration_seconds": 20,
            "bpm": None,
            "beat_confidence": None,
            "bpm_analysis_error": "ValueError: no beats",
            "loudness_lufs": -22.8,
            "loudness_analysis_error": None,
        }]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    body = response.json()
    assert body["sample"]["loudness_lufs"] == -22.8
    assert body["sample"]["time_signature"] == "6/8"
    assert body["analysis"]["bpm_analysis_error"] == "ValueError: no beats"
    assert body["analysis"]["loudness_updated"] is True


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (None, None, (0.0, None)),
        (2.5, None, (2.5, None)),
        (None, 8.0, (0.0, 8.0)),
        (2.5, 8.0, (2.5, 8.0)),
    ],
)
def test_effective_reanalysis_range_preserves_explicit_boundaries(
    start,
    end,
    expected,
):
    sample = Sample(
        filename="range.wav",
        path="range.wav",
        created_at=datetime.now(timezone.utc),
        duration_seconds=20.0,
        preview_start_seconds=start,
        preview_end_seconds=end,
    )

    assert _effective_range(sample) == expected


def test_missing_preview_end_uses_worker_decoded_duration(
    client,
    database,
    monkeypatch,
):
    Session, library = database
    sample_id = add_sample(
        Session,
        library,
        "stored-duration-long.wav",
        source="analysis",
    )
    with Session() as db:
        sample = db.get(Sample, sample_id)
        sample.duration_seconds = 20.0
        sample.preview_end_seconds = None
        db.commit()

    def analyse(files):
        assert files[0]["end_seconds"] is None
        return [{
            **files[0],
            "duration_seconds": 15.0,
            "bpm": 120.0,
            "beat_confidence": 0.9,
            "bpm_analysis_error": None,
            "loudness_lufs": -20.5,
            "loudness_analysis_error": None,
        }]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)

    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    assert response.json()["sample"]["bpm"] == 120.0
    assert response.json()["sample"]["loudness_lufs"] == -20.5


def test_reanalysis_failure_preserves_applicable_loudness(
    client, database, monkeypatch
):
    Session, library = database
    sample_id = add_sample(Session, library, "keep.wav")
    with Session() as db:
        sample = db.get(Sample, sample_id)
        sample.duration_seconds = 20
        sample.loudness_lufs = -23.5
        db.commit()

    monkeypatch.setattr(
        web,
        "analyse_bpm_batch",
        lambda files: [{
            **files[0],
            "duration_seconds": 20,
            "bpm": 90,
            "beat_confidence": 0.8,
            "bpm_analysis_error": None,
            "loudness_lufs": None,
            "loudness_analysis_error": "ValueError: silence",
        }],
    )

    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    assert response.json()["sample"]["loudness_lufs"] == -23.5


def test_stale_reanalysis_result_is_discarded(
    client, database, monkeypatch
):
    Session, library = database
    sample_id = add_sample(Session, library, "concurrent.wav")
    with Session() as db:
        sample = db.get(Sample, sample_id)
        sample.duration_seconds = 20
        sample.preview_start_seconds = 4
        sample.preview_end_seconds = 13
        sample.loudness_lufs = -20
        db.commit()

    def analyse(files):
        with Session() as db:
            sample = db.get(Sample, sample_id)
            sample.preview_start_seconds = 5
            sample.preview_end_seconds = 12
            sample.loudness_lufs = None
            db.commit()
        return [{
            **files[0],
            "duration_seconds": 20,
            "bpm": 90,
            "beat_confidence": 0.8,
            "bpm_analysis_error": None,
            "loudness_lufs": -24,
            "loudness_analysis_error": None,
        }]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post(f"/api/samples/{sample_id}/reanalyse")

    assert response.status_code == 200
    assert response.json()["analysis"]["stale"] is True
    with Session() as db:
        sample = db.get(Sample, sample_id)
        assert sample.preview_start_seconds == 5
        assert sample.preview_end_seconds == 12
        assert sample.loudness_lufs is None


def test_bulk_reanalysis_batches_and_isolates_file_failures(
    client, database, monkeypatch
):
    Session, library = database
    ids = {
        "analysis": add_sample(Session, library, "analysis.wav", source="analysis"),
        "unset": add_sample(
            Session,
            library,
            "unset.wav",
            bpm=80,
            confidence=None,
            source=None,
        ),
        "manual": add_sample(Session, library, "manual.wav", source="manual"),
        "song": add_sample(Session, library, "song.wav", source="song"),
        "failed": add_sample(Session, library, "failed.wav", source="analysis"),
    }
    calls = []

    def analyse(files):
        calls.append(files)
        results = []
        for item in files:
            if item["path"].endswith("failed.wav"):
                results.append(
                    {
                        **item,
                        "duration_seconds": None,
                        "bpm": None,
                        "beat_confidence": None,
                        "analysis_error": "decode failed",
                    }
                )
            else:
                results.append(
                    {
                        **item,
                        "duration_seconds": 3.0,
                        "bpm": 88.8,
                        "beat_confidence": 0.9,
                        "analysis_error": None,
                    }
                )
        return results

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post("/api/samples/reanalyse")

    assert response.status_code == 200
    assert len(calls) == 1
    assert len(calls[0]) == 5
    assert response.json() == {
        "total": 5,
        "analysed": 4,
        "failed": 1,
        "bpm_updated": 2,
        "loudness_updated": 0,
        "manual_bpm_preserved": 1,
        "song_bpm_preserved": 1,
        "failures": [{"sample_id": ids["failed"], "error": "decode failed"}],
    }
    with Session() as db:
        assert db.get(Sample, ids["analysis"]).bpm == 88.8
        assert db.get(Sample, ids["unset"]).bpm == 88.8
        assert db.get(Sample, ids["manual"]).bpm == 100
        assert db.get(Sample, ids["song"]).bpm == 100
        failed = db.get(Sample, ids["failed"])
        assert (failed.bpm, failed.bpm_source, failed.beat_confidence) == (
            100,
            "analysis",
            0.5,
        )
        assert all(
            db.get(Sample, sample_id).time_signature == "4/4"
            for sample_id in ids.values()
        )


def test_catch_up_selects_only_samples_with_null_loudness(
    client, database, monkeypatch
):
    Session, library = database
    missing_id = add_sample(Session, library, "missing.wav")
    current_id = add_sample(Session, library, "current.wav")
    with Session() as db:
        db.get(Sample, missing_id).duration_seconds = 3
        current = db.get(Sample, current_id)
        current.duration_seconds = 3
        current.loudness_lufs = -19
        db.commit()
    calls = []

    def analyse(files):
        calls.append(files)
        return [{
            **item,
            "duration_seconds": 3,
            "bpm": 100,
            "beat_confidence": 0.7,
            "bpm_analysis_error": None,
            "loudness_lufs": -20.5,
            "loudness_analysis_error": None,
        } for item in files]

    monkeypatch.setattr(web, "analyse_bpm_batch", analyse)
    response = client.post("/api/samples/reanalyse-missing-loudness")

    assert response.status_code == 200
    assert [item["sample_id"] for item in calls[0]] == [missing_id]
    assert response.json()["loudness_updated"] == 1
    with Session() as db:
        assert db.get(Sample, missing_id).loudness_lufs == -20.5
        assert db.get(Sample, current_id).loudness_lufs == -19
