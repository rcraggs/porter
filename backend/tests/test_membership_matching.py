from datetime import datetime, timezone
from types import SimpleNamespace
from app.membership_matching import normalise_words, score_membership

MATCHING = {"strip_terms": ["verse", "chorus", "take"], "strip_patterns": [r"\b\d+\b"]}
SCORING = {"word_match_per_word": 15, "word_match_max": 60, "same_recording_session": 30, "same_recording_day": 10, "bpm_compatible": 10, "time_signature_compatible": 5, "minimum_score": 20, "minimum_word_length": 3,}

def item(filename, **values):
    defaults = dict(title=None, session_id=None, created_at=datetime(2026, 12, 3, tzinfo=timezone.utc), bpm=None, time_signature=None)
    defaults.update(values)
    return SimpleNamespace(filename=filename, **defaults)

def test_strips_terms_and_counts_words():
    assert normalise_words("Stay Young chorus take 2.mp3", MATCHING) == {"stay", "young"}

def test_uses_best_of_song_title_and_existing_sample():
    song = SimpleNamespace(title="Stay Young", bpm=90, time_signature="4/4")
    included = [item("SY verse.mp3", title="Stay Young working verse")]
    candidate = item("unrelated.mp3", title="Stay Young chorus")
    result = score_membership(song, included, candidate, MATCHING, SCORING)
    assert result["score"] >= 30
    assert result["score_reasons"][0]["label"] == "Name words"

def test_same_session_without_name_match_is_not_eligible():
    song = SimpleNamespace(
        title="Different",
        bpm=None,
        time_signature=None,
    )

    included = [
        item("one.mp3", session_id=3),
    ]

    candidate = item(
        "two.mp3",
        session_id=3,
    )

    result = score_membership(
        song,
        included,
        candidate,
        MATCHING,
        SCORING,
    )

    assert result["eligible"] is False
    assert result["score"] == 0
    assert result["score_reasons"] == []


def test_same_session_adds_context_to_name_match():
    song = SimpleNamespace(
        title="Stay Young",
        bpm=None,
        time_signature=None,
    )

    included = [
        item(
            "Stay Young verse.mp3",
            session_id=3,
        ),
    ]

    candidate = item(
        "Stay Young chorus.mp3",
        session_id=3,
    )

    result = score_membership(
        song,
        included,
        candidate,
        MATCHING,
        SCORING,
    )

    assert result["eligible"] is True
    assert any(
        reason["label"] == "Recording session"
        for reason in result["score_reasons"]
    )

def test_two_letter_words_do_not_establish_membership():
    song = SimpleNamespace(
        title="Be My AI",
        bpm=None,
        time_signature=None,
    )

    candidate = item("AI chorus.mp3")

    result = score_membership(
        song,
        [],
        candidate,
        MATCHING,
        SCORING,
    )

    assert result["eligible"] is False
    assert result["score"] == 0


def test_three_letter_words_can_establish_membership():
    song = SimpleNamespace(
        title="You Know Me",
        bpm=None,
        time_signature=None,
    )

    candidate = item("You chorus.mp3")

    result = score_membership(
        song,
        [],
        candidate,
        MATCHING,
        SCORING,
    )

    assert result["eligible"] is True

def test_minimum_word_length_is_configurable():
    scoring = {
        **SCORING,
        "minimum_word_length": 4,
    }

    song = SimpleNamespace(
        title="You Know Me",
        bpm=None,
        time_signature=None,
    )

    candidate = item("You chorus.mp3")

    result = score_membership(
        song,
        [],
        candidate,
        MATCHING,
        scoring,
    )

    assert result["eligible"] is False