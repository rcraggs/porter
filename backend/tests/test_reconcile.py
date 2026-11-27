import pytest

from app.reconcile import (
    PROTOCOL_VERSION,
    build_reconciliation_payload,
    format_batch_for_reconciliation,
    format_existing_songs,
    reconciliation_result_to_proposals,
    validate_reconciliation_result,
)


def sample_records():
    return [
        {
            "id": 17,
            "filename": "Poster Child Piano.mp3",
            "session_id": "session-a",
        },
        {
            "id": 18,
            "filename": "Poster Child Melody.mp3",
            "session_id": "session-a",
        },
        {
            "id": 35,
            "filename": "Unknown Idea.mp3",
            "session_id": "session-b",
        },
    ]


def existing_songs():
    return [
        {
            "id": 4,
            "title": "Existing Song",
        }
    ]


def job_payload():
    return build_reconciliation_payload(
        sample_records(),
        existing_songs(),
    )


def valid_result():
    return {
        "songs": [
            {
                "song_title": "Poster Child",
                "status": "provisional",
                "existing_song_id": None,
                "samples": [
                    {
                        "file_id": 17,
                        "filename": "Poster Child Piano.mp3",
                        "confidence": "high",
                        "purpose": [],
                        "content": ["piano"],
                        "variant": [],
                        "version": None,
                    },
                    {
                        "file_id": 18,
                        "filename": "Poster Child Melody.mp3",
                        "confidence": "high",
                        "purpose": [],
                        "content": ["melody"],
                        "variant": [],
                        "version": None,
                    },
                ],
            }
        ],
        "unassigned": [
            {
                "file_id": 35,
                "filename": "Unknown Idea.mp3",
                "reason": "Insufficient filename evidence",
            }
        ],
    }


def test_build_reconciliation_payload():
    result = job_payload()

    assert result == {
        "protocol_version": PROTOCOL_VERSION,
        "files": [
            {
                "file_id": 17,
                "session_id": "session-a",
                "filename": "Poster Child Piano.mp3",
            },
            {
                "file_id": 18,
                "session_id": "session-a",
                "filename": "Poster Child Melody.mp3",
            },
            {
                "file_id": 35,
                "session_id": "session-b",
                "filename": "Unknown Idea.mp3",
            },
        ],
        "existing_songs": [
            {
                "song_id": 4,
                "title": "Existing Song",
            }
        ],
    }


def test_build_payload_requires_sample_id():
    samples = sample_records()
    del samples[0]["id"]

    with pytest.raises(
        ValueError,
        match="integer id",
    ):
        build_reconciliation_payload(
            samples,
            [],
        )


def test_build_payload_requires_filename():
    samples = sample_records()
    samples[0]["filename"] = ""

    with pytest.raises(
        ValueError,
        match="requires a filename",
    ):
        build_reconciliation_payload(
            samples,
            [],
        )


def test_formats_batch_for_worker_prompt():
    payload = job_payload()

    result = format_batch_for_reconciliation(
        payload["files"]
    )

    assert result == (
        "17 | session-a | Poster Child Piano.mp3\n"
        "18 | session-a | Poster Child Melody.mp3\n"
        "35 | session-b | Unknown Idea.mp3"
    )


def test_formats_existing_songs():
    payload = job_payload()

    result = format_existing_songs(
        payload["existing_songs"]
    )

    assert result == "4 | Existing Song"


def test_formats_no_existing_songs():
    assert format_existing_songs([]) == (
        "None supplied."
    )


def test_valid_result_is_accepted():
    result = valid_result()

    validated = validate_reconciliation_result(
        result,
        job_payload(),
    )

    assert validated is result


def test_existing_song_match_is_accepted():
    payload = job_payload()

    result = {
        "songs": [
            {
                "song_title": "Existing Song",
                "status": "confirmed",
                "existing_song_id": 4,
                "samples": [
                    {
                        "file_id": 17,
                        "filename": "Poster Child Piano.mp3",
                        "confidence": "medium",
                        "purpose": [],
                        "content": ["piano"],
                        "variant": [],
                        "version": None,
                    }
                ],
            }
        ],
        "unassigned": [
            {
                "file_id": 18,
                "filename": "Poster Child Melody.mp3",
                "reason": "Insufficient evidence",
            },
            {
                "file_id": 35,
                "filename": "Unknown Idea.mp3",
                "reason": "Insufficient evidence",
            },
        ],
    }

    validate_reconciliation_result(
        result,
        payload,
    )


def test_rejects_unknown_existing_song():
    result = valid_result()

    result["songs"][0]["status"] = "confirmed"
    result["songs"][0][
        "existing_song_id"
    ] = 999

    with pytest.raises(
        ValueError,
        match="unknown existing song",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_confirmed_song_requires_existing_song_id():
    result = valid_result()

    result["songs"][0]["status"] = "confirmed"

    with pytest.raises(
        ValueError,
        match="Confirmed songs require",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_unknown_file_id():
    result = valid_result()

    result["songs"][0]["samples"][0][
        "file_id"
    ] = 999

    with pytest.raises(
        ValueError,
        match="Unknown file_id",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_filename_mismatch():
    result = valid_result()

    result["songs"][0]["samples"][0][
        "filename"
    ] = "Wrong filename.mp3"

    with pytest.raises(
        ValueError,
        match="Filename does not match",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_duplicate_file_id():
    result = valid_result()

    result["songs"][0]["samples"][1][
        "file_id"
    ] = 17
    result["songs"][0]["samples"][1][
        "filename"
    ] = "Poster Child Piano.mp3"

    with pytest.raises(
        ValueError,
        match="appears more than once",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_missing_file():
    result = valid_result()

    result["unassigned"] = []

    with pytest.raises(
        ValueError,
        match="exactly once",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_invalid_confidence():
    result = valid_result()

    result["songs"][0]["samples"][0][
        "confidence"
    ] = "certain"

    with pytest.raises(
        ValueError,
        match="high, medium or low",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_rejects_non_string_version():
    result = valid_result()

    result["songs"][0]["samples"][0][
        "version"
    ] = ["V1"]

    with pytest.raises(
        ValueError,
        match="string or null",
    ):
        validate_reconciliation_result(
            result,
            job_payload(),
        )


def test_result_converts_to_proposals():
    proposals = reconciliation_result_to_proposals(
        valid_result()
    )

    assert len(proposals) == 3

    piano = proposals[0]

    assert piano["sample_id"] == 17
    assert piano["proposal_type"] == "new_song"
    assert piano["proposed_song_id"] is None
    assert piano["proposed_title"] == "Poster Child"
    assert piano["proposed_group_key"] == "new-group-1"
    assert piano["confidence"] == "high"
    assert piano["content"] == ["piano"]

    unknown = proposals[2]

    assert unknown["sample_id"] == 35
    assert unknown["proposal_type"] == "unassigned"
    assert unknown["proposed_song_id"] is None
    assert unknown["proposed_title"] is None
    assert unknown["reason"] == (
        "Insufficient filename evidence"
    )


def test_existing_song_converts_to_existing_song_proposal():
    result = {
        "songs": [
            {
                "song_title": "Existing Song",
                "status": "confirmed",
                "existing_song_id": 4,
                "samples": [
                    {
                        "file_id": 17,
                        "filename": "Poster Child Piano.mp3",
                        "confidence": "medium",
                        "purpose": [],
                        "content": ["piano"],
                        "variant": [],
                        "version": None,
                    }
                ],
            }
        ],
        "unassigned": [],
    }

    proposals = reconciliation_result_to_proposals(
        result
    )

    assert proposals[0]["proposal_type"] == (
        "existing_song"
    )
    assert proposals[0]["proposed_song_id"] == 4
    assert proposals[0]["proposed_group_key"] is None