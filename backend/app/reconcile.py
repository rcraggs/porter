"""Prepare and validate asynchronous reconciliation jobs."""

from typing import Any


PROTOCOL_VERSION = "1"

VALID_SONG_STATUSES = {
    "confirmed",
    "provisional",
}

VALID_CONFIDENCE_VALUES = {
    "high",
    "medium",
    "low",
}


def build_reconciliation_payload(
    samples: list[dict],
    existing_songs: list[dict],
) -> dict[str, Any]:
    """Build the compact payload sent to the M5 worker.

    Each sample must contain:

        id
        filename
        session_id

    Each existing song must contain:

        id
        title

    Database sample IDs are used as file IDs so returned results can
    be linked directly to persistent Sample records.
    """

    files_payload = []

    for sample in samples:
        sample_id = sample.get("id")
        filename = sample.get("filename")
        session_id = sample.get("session_id")

        if (
            not isinstance(sample_id, int)
            or isinstance(sample_id, bool)
        ):
            raise ValueError(
                "Each sample requires an integer id"
            )

        if (
            not isinstance(filename, str)
            or not filename.strip()
        ):
            raise ValueError(
                "Each sample requires a filename"
            )

        if (
            not isinstance(session_id, str)
            or not session_id.strip()
        ):
            raise ValueError(
                "Each sample requires a session_id"
            )

        files_payload.append(
            {
                "file_id": sample_id,
                "session_id": session_id,
                "filename": filename,
            }
        )

    songs_payload = []

    for song in existing_songs:
        song_id = song.get("id")
        title = song.get("title")

        if (
            not isinstance(song_id, int)
            or isinstance(song_id, bool)
        ):
            raise ValueError(
                "Each existing song requires an integer id"
            )

        if (
            not isinstance(title, str)
            or not title.strip()
        ):
            raise ValueError(
                "Each existing song requires a title"
            )

        songs_payload.append(
            {
                "song_id": song_id,
                "title": title,
            }
        )

    return {
        "protocol_version": PROTOCOL_VERSION,
        "files": files_payload,
        "existing_songs": songs_payload,
    }


def format_batch_for_reconciliation(
    files: list[dict],
) -> str:
    """Format job files for insertion into the M5 prompt."""

    lines = []

    for item in files:
        lines.append(
            f"{item['file_id']} | "
            f"{item['session_id']} | "
            f"{item['filename']}"
        )

    return "\n".join(lines)


def format_existing_songs(
    songs: list[dict],
) -> str:
    """Format existing songs for insertion into the M5 prompt."""

    if not songs:
        return "None supplied."

    return "\n".join(
        f"{song['song_id']} | {song['title']}"
        for song in songs
    )


def _validate_metadata_list(
    sample: dict,
    field: str,
) -> None:
    """Validate one list-valued metadata field."""

    value = sample.get(field)

    if not isinstance(value, list):
        raise ValueError(
            f"Sample {field} must be a list"
        )

    if not all(
        isinstance(item, str)
        for item in value
    ):
        raise ValueError(
            f"Sample {field} must contain strings"
        )


def _validate_result_sample(
    sample: dict,
    expected_files: dict[int, str],
    seen_file_ids: set[int],
) -> None:
    """Validate one assigned sample result."""

    if not isinstance(sample, dict):
        raise ValueError(
            "Each sample must be an object"
        )

    file_id = sample.get("file_id")

    if (
        not isinstance(file_id, int)
        or isinstance(file_id, bool)
    ):
        raise ValueError(
            "Each sample requires an integer file_id"
        )

    if file_id not in expected_files:
        raise ValueError(
            f"Unknown file_id returned: {file_id}"
        )

    if file_id in seen_file_ids:
        raise ValueError(
            f"file_id appears more than once: {file_id}"
        )

    filename = sample.get("filename")

    if (
        not isinstance(filename, str)
        or not filename.strip()
    ):
        raise ValueError(
            "Each sample requires a filename"
        )

    if filename != expected_files[file_id]:
        raise ValueError(
            f"Filename does not match file_id {file_id}"
        )

    confidence = sample.get("confidence")

    if confidence not in VALID_CONFIDENCE_VALUES:
        raise ValueError(
            "Sample confidence must be high, medium or low"
        )

    for field in (
        "purpose",
        "content",
        "variant",
    ):
        _validate_metadata_list(
            sample,
            field,
        )

    version = sample.get("version")

    if (
        version is not None
        and not isinstance(version, str)
    ):
        raise ValueError(
            "Sample version must be a string or null"
        )

    seen_file_ids.add(file_id)


def _validate_unassigned_item(
    item: dict,
    expected_files: dict[int, str],
    seen_file_ids: set[int],
) -> None:
    """Validate one unassigned result."""

    if not isinstance(item, dict):
        raise ValueError(
            "Each unassigned item must be an object"
        )

    file_id = item.get("file_id")

    if (
        not isinstance(file_id, int)
        or isinstance(file_id, bool)
    ):
        raise ValueError(
            "Each unassigned item requires an integer file_id"
        )

    if file_id not in expected_files:
        raise ValueError(
            f"Unknown file_id returned: {file_id}"
        )

    if file_id in seen_file_ids:
        raise ValueError(
            f"file_id appears more than once: {file_id}"
        )

    filename = item.get("filename")

    if (
        not isinstance(filename, str)
        or not filename.strip()
    ):
        raise ValueError(
            "Each unassigned item requires a filename"
        )

    if filename != expected_files[file_id]:
        raise ValueError(
            f"Filename does not match file_id {file_id}"
        )

    reason = item.get("reason")

    if (
        not isinstance(reason, str)
        or not reason.strip()
    ):
        raise ValueError(
            "Each unassigned item requires a reason"
        )

    seen_file_ids.add(file_id)


def validate_reconciliation_result(
    result: dict,
    job_payload: dict,
) -> dict:
    """Validate a reconciliation result returned by M5.

    Returns the same result after successful validation.
    """

    if not isinstance(result, dict):
        raise ValueError(
            "Reconciliation result must be an object"
        )

    songs = result.get("songs")
    unassigned = result.get("unassigned")

    if not isinstance(songs, list):
        raise ValueError(
            "Reconciliation result must contain a songs list"
        )

    if not isinstance(unassigned, list):
        raise ValueError(
            "Reconciliation result must contain an unassigned list"
        )

    payload_files = job_payload.get("files")

    if not isinstance(payload_files, list):
        raise ValueError(
            "Job payload must contain a files list"
        )

    expected_files = {
        item["file_id"]: item["filename"]
        for item in payload_files
    }

    existing_song_ids = {
        item["song_id"]
        for item in job_payload.get(
            "existing_songs",
            [],
        )
    }

    seen_file_ids: set[int] = set()

    for song in songs:
        if not isinstance(song, dict):
            raise ValueError(
                "Each song must be an object"
            )

        title = song.get("song_title")
        status = song.get("status")
        samples = song.get("samples")
        existing_song_id = song.get(
            "existing_song_id"
        )

        if (
            not isinstance(title, str)
            or not title.strip()
        ):
            raise ValueError(
                "Each song requires a song_title"
            )

        if status not in VALID_SONG_STATUSES:
            raise ValueError(
                "Song status must be confirmed or provisional"
            )

        if not isinstance(samples, list):
            raise ValueError(
                "Each song requires a samples list"
            )

        if existing_song_id is not None:
            if (
                not isinstance(existing_song_id, int)
                or isinstance(existing_song_id, bool)
            ):
                raise ValueError(
                    "existing_song_id must be an integer or null"
                )

            if existing_song_id not in existing_song_ids:
                raise ValueError(
                    "Result refers to an unknown existing song"
                )

            if status != "confirmed":
                raise ValueError(
                    "Existing-song matches must have confirmed status"
                )

        elif status == "confirmed":
            raise ValueError(
                "Confirmed songs require an existing_song_id"
            )

        for sample in samples:
            _validate_result_sample(
                sample,
                expected_files,
                seen_file_ids,
            )

    for item in unassigned:
        _validate_unassigned_item(
            item,
            expected_files,
            seen_file_ids,
        )

    if seen_file_ids != set(expected_files):
        raise ValueError(
            "Each input file ID must appear exactly once"
        )

    return result


def reconciliation_result_to_proposals(
    result: dict,
) -> list:
    """Convert a validated result into proposal records.

    These dictionaries are suitable for later persistence as
    ReconciliationProposal records.
    """

    proposals = []
    new_group_number = 0

    for song in result["songs"]:
        existing_song_id = song.get(
            "existing_song_id"
        )

        if existing_song_id is None:
            new_group_number += 1
            proposal_type = "new_song"
            group_key = (
                f"new-group-{new_group_number}"
            )
        else:
            proposal_type = "existing_song"
            group_key = None

        for sample in song["samples"]:
            proposals.append(
                {
                    "sample_id": sample["file_id"],
                    "proposal_type": proposal_type,
                    "proposed_song_id": existing_song_id,
                    "proposed_title": song["song_title"],
                    "proposed_group_key": group_key,
                    "confidence": sample["confidence"],
                    "purpose": sample["purpose"],
                    "content": sample["content"],
                    "variant": sample["variant"],
                    "version": sample["version"],
                    "reason": None,
                }
            )

    for item in result["unassigned"]:
        proposals.append(
            {
                "sample_id": item["file_id"],
                "proposal_type": "unassigned",
                "proposed_song_id": None,
                "proposed_title": None,
                "proposed_group_key": None,
                "confidence": None,
                "purpose": [],
                "content": [],
                "variant": [],
                "version": None,
                "reason": item["reason"],
            }
        )

    return proposals