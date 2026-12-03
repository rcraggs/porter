from app.creative_suggestions import time_signature_matches

def test_known_matching_time_signatures_match():
    assert time_signature_matches("4/4", "4/4")

def test_unknown_on_either_side_matches():
    assert time_signature_matches(None, "3/4")
    assert time_signature_matches("4/4", "Unknown")

def test_different_known_signatures_do_not_match():
    assert not time_signature_matches("4/4", "3/4")
