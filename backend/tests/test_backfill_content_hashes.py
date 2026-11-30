"""Tests for the one-off content-hash backfill command."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.database as database
from app.database import Base
from app.models import Sample
import backfill_content_hashes as backfill


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(database, "SessionLocal", Session)
    monkeypatch.setattr(backfill, "SessionLocal", Session)
    yield Session, tmp_path
    Base.metadata.drop_all(engine)
    engine.dispose()


def add_sample(db, path):
    sample = Sample(
        filename=path.name,
        path=str(path),
        created_at=datetime.now(timezone.utc),
    )
    db.add(sample)
    db.flush()
    return sample


def test_backfill_hashes_existing_file(test_database):
    Session, tmp_path = test_database
    path = tmp_path / "sample.mp3"
    path.write_bytes(b"audio")
    with Session() as db:
        sample = add_sample(db, path)
        sample_id = sample.id
        db.commit()

    result = backfill.backfill_content_hashes()

    assert result["updated"] == 1
    assert result["missing_files"] == []
    assert result["collisions"] == []
    with Session() as db:
        assert db.get(Sample, sample_id).content_hash is not None


def test_backfill_reports_missing_file(test_database):
    Session, tmp_path = test_database
    path = tmp_path / "missing.mp3"
    with Session() as db:
        sample = add_sample(db, path)
        sample_id = sample.id
        db.commit()

    result = backfill.backfill_content_hashes()

    assert result["updated"] == 0
    assert result["missing_files"] == [
        {"sample_id": sample_id, "path": str(path)}
    ]


def test_backfill_reports_historical_duplicate(test_database):
    Session, tmp_path = test_database
    first_path = tmp_path / "first.mp3"
    second_path = tmp_path / "renamed.mp3"
    first_path.write_bytes(b"same audio")
    second_path.write_bytes(b"same audio")
    with Session() as db:
        first = add_sample(db, first_path)
        second = add_sample(db, second_path)
        first_id = first.id
        second_id = second.id
        db.commit()

    result = backfill.backfill_content_hashes()

    assert result["updated"] == 1
    assert result["collisions"][0]["sample_id"] == second_id
    assert result["collisions"][0]["duplicate_of_sample_id"] == first_id
    with Session() as db:
        samples = db.scalars(select(Sample).order_by(Sample.id)).all()
        assert samples[0].content_hash is not None
        assert samples[1].content_hash is None
