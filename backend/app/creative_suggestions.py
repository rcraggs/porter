"""Eligibility rules for creative song sample suggestions."""

def known_time_signature(value: str | None) -> str | None:
    return None if value in (None, "", "Unknown") else value


def time_signature_matches(song_value: str | None, sample_value: str | None) -> bool:
    song = known_time_signature(song_value)
    sample = known_time_signature(sample_value)
    return song is None or sample is None or song == sample
