"""Backfill SHA-256 content hashes for existing samples."""

from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal
from app.ingest import calculate_content_hash
from app.models import Sample


def backfill_content_hashes() -> dict:
    """Hash existing audio files and save non-conflicting hashes.

    If duplicate historical rows contain identical audio, the first row is
    populated and subsequent rows are reported as collisions and left null.
    Missing audio files are reported and left unchanged.
    """

    updated = 0
    already_hashed = 0
    missing_files: list[dict] = []
    collisions: list[dict] = []

    with SessionLocal() as db:
        samples = db.scalars(
            select(Sample).order_by(Sample.id)
        ).all()
        known_hashes = {
            sample.content_hash: sample.id
            for sample in samples
            if sample.content_hash
        }

        for sample in samples:
            if sample.content_hash:
                already_hashed += 1
                continue

            path = Path(sample.path).expanduser()
            if not path.is_file():
                missing_files.append({
                    "sample_id": sample.id,
                    "path": str(path),
                })
                continue

            content_hash = calculate_content_hash(path)
            existing_sample_id = known_hashes.get(content_hash)
            if existing_sample_id is not None:
                collisions.append({
                    "sample_id": sample.id,
                    "duplicate_of_sample_id": existing_sample_id,
                    "path": str(path),
                    "content_hash": content_hash,
                })
                continue

            sample.content_hash = content_hash
            known_hashes[content_hash] = sample.id
            updated += 1

        db.commit()

    return {
        "updated": updated,
        "already_hashed": already_hashed,
        "missing_files": missing_files,
        "collisions": collisions,
    }


def main() -> None:
    result = backfill_content_hashes()
    print(f"Updated: {result['updated']}")
    print(f"Already hashed: {result['already_hashed']}")
    print(f"Missing files: {len(result['missing_files'])}")
    print(f"Duplicate collisions: {len(result['collisions'])}")

    for item in result["missing_files"]:
        print(
            "MISSING "
            f"sample={item['sample_id']} path={item['path']}"
        )

    for item in result["collisions"]:
        print(
            "DUPLICATE "
            f"sample={item['sample_id']} "
            f"duplicate_of={item['duplicate_of_sample_id']} "
            f"path={item['path']}"
        )


if __name__ == "__main__":
    main()
