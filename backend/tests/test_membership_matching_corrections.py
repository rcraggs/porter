from datetime import datetime, timezone
from types import SimpleNamespace
from app.membership_matching import score_membership
MATCHING = {"strip_terms": ["verse", "chorus", "take"], "strip_patterns": [r"\b\d+\b"]}
SCORING = {"minimum_word_length": 3, "word_match_per_word": 15, "word_match_max": 60, "same_recording_session": 30, "same_recording_day": 10, "bpm_compatible": 10, "time_signature_compatible": 5, "minimum_score": 15}
def sample(filename, **values):
    defaults = dict(title=None, session_id=None, created_at=datetime(2026, 12, 3, tzinfo=timezone.utc), bpm=None, time_signature=None)
    defaults.update(values)
    return SimpleNamespace(filename=filename, **defaults)
def song(title="Stay Young", **values):
    defaults = dict(bpm=None, time_signature=None)
    defaults.update(values)
    return SimpleNamespace(title=title, **defaults)
def test_same_session_without_name_words_is_not_eligible():
    result = score_membership(song(), [sample("different.mp3", session_id=3)], sample("unrelated.mp3", session_id=3), MATCHING, SCORING)
    assert result == {"eligible": False, "score": 0, "score_reasons": []}
def test_context_ranks_an_existing_name_match():
    result = score_membership(song(), [sample("stay young verse.mp3", session_id=3)], sample("stay young chorus.mp3", session_id=3), MATCHING, SCORING)
    assert result["eligible"] is True
    assert [r["label"] for r in result["score_reasons"]] == ["Name words", "Recording session"]
def test_candidate_filename_is_used_even_when_title_exists():
    result = score_membership(song(), [], sample("stay young chorus.mp3", title="Unrelated title"), MATCHING, SCORING)
    assert result["eligible"] is True
    assert "candidate filename" in result["score_reasons"][0]["detail"]
def test_existing_filename_is_used_even_when_title_exists():
    result = score_membership(song("Completely different"), [sample("stay young verse.mp3", title="Unrelated title")], sample("stay young chorus.mp3"), MATCHING, SCORING)
    assert result["eligible"] is True
    assert "sample filename" in result["score_reasons"][0]["detail"]
