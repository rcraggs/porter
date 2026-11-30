"""Discover, group and analyse audio files."""

from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Callable

from app.analyse import analyse_bpm_batch


AUDIO_EXTENSIONS = {
    ".aac",
    ".flac",
    ".m4a",
    ".mp3",
    ".ogg",
    ".opus",
    ".wav",
}

DEFAULT_SESSION_GAP_MINUTES = 90
HASH_CHUNK_SIZE = 1024 * 1024


def calculate_content_hash(path: str | Path) -> str:
    """Return the SHA-256 hash of a file's bytes."""

    digest = sha256()
    with Path(path).open("rb") as file:
        while chunk := file.read(HASH_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _created_at(path: Path) -> datetime:
    """Return filesystem birth time on macOS, falling back to modification time."""

    stat = path.stat()

    timestamp = getattr(
        stat,
        "st_birthtime",
        stat.st_mtime,
    )

    return datetime.fromtimestamp(
        timestamp
    ).astimezone()


def scan_directory(
    directory: str | Path,
) -> list[dict]:
    """Return basic metadata for audio files directly inside directory.

    Results are sorted by filename to make output and tests deterministic.
    """

    directory = (
        Path(directory)
        .expanduser()
        .resolve()
    )

    if not directory.exists():
        raise FileNotFoundError(
            f"Directory does not exist: {directory}"
        )

    if not directory.is_dir():
        raise NotADirectoryError(
            f"Not a directory: {directory}"
        )

    results = []

    for path in sorted(
        directory.iterdir(),
        key=lambda p: p.name.lower(),
    ):
        if (
            not path.is_file()
            or path.suffix.lower()
            not in AUDIO_EXTENSIONS
        ):
            continue

        results.append(
            {
                "filename": path.name,
                "path": str(path.resolve()),
                "created_at": _created_at(path),
                "content_hash": calculate_content_hash(path),
            }
        )

    return results


def assign_sessions(
    files: list[dict],
    gap_minutes: int = DEFAULT_SESSION_GAP_MINUTES,
) -> list[dict]:
    """Return copies of files with recording session IDs added.

    Files belong to the same session when they are on the same calendar
    day and each consecutive file is no more than gap_minutes after the
    previous file.

    Input order does not matter. Results are returned in creation order.
    """

    if gap_minutes < 0:
        raise ValueError(
            "gap_minutes must be zero or greater"
        )

    if not files:
        return []

    ordered = sorted(
        files,
        key=lambda item: item["created_at"],
    )

    result = []
    session_number = 1
    previous_created = None

    for item in ordered:
        created = item["created_at"]

        if previous_created is not None:
            gap_seconds = (
                created - previous_created
            ).total_seconds()

            different_day = (
                created.date()
                != previous_created.date()
            )

            if (
                different_day
                or gap_seconds > gap_minutes * 60
            ):
                session_number += 1

        enriched = dict(item)

        enriched["session_id"] = (
            f"S{session_number:03d}"
        )

        result.append(enriched)

        previous_created = created

    return result


def process_directory(
    directory: str | Path,
    gap_minutes: int = DEFAULT_SESSION_GAP_MINUTES,
    analyser: Callable[[list[dict]], list[dict]] = analyse_bpm_batch,
) -> list[dict]:

    """Run the complete ingest and audio-analysis pipeline.
    The pipeline:

    1. Discovers supported audio files.
    2. Assigns recording sessions.
    3. Runs audio analysis across the batch.

    Returns one enriched record for each audio file.
    """

    files = scan_directory(
        directory
    )

    files = assign_sessions(
        files,
        gap_minutes=gap_minutes,
    )

    files = analyser(
        files
    )

    return files