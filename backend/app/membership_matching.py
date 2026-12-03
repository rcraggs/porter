"""Deterministic matching of unassigned samples to songs they may belong to."""
from pathlib import Path
import re


def normalise_words(
    text: str | None,
    config: dict,
    minimum_word_length: int = 3,
) -> set[str]:
    if not text:
        return set()
    value = Path(text).stem.casefold()
    value = re.sub(r"[_\-.]+", " ", value)
    for pattern in config.get("strip_patterns", []):
        value = re.sub(pattern, " ", value, flags=re.IGNORECASE)
    for term in sorted(config.get("strip_terms", []), key=len, reverse=True):
        clean_term = term.casefold().strip()
        if clean_term:
            value = re.sub(rf"(?<!\w){re.escape(clean_term)}(?!\w)", " ", value)
    return {
        word
        for word in re.findall(r"[\w']+", value)
        if len(word) >= minimum_word_length
    }


def sample_names(sample) -> list[tuple[str, str]]:
    values = []
    if sample.title and sample.title.strip():
        values.append(("title", sample.title.strip()))
    if sample.filename:
        values.append(("filename", sample.filename))
    return values


def score_membership(song, included_samples, candidate, matching_config, scoring):

    minimum_word_length = scoring["minimum_word_length"]
    
    candidate_values = [
        (kind, original, normalise_words(original, matching_config, minimum_word_length))
        for kind, original in sample_names(candidate)
    ]
    comparison_values = [
        ("song title", song.title, normalise_words(song.title, matching_config, minimum_word_length))
    ]
    comparison_values.extend(
        (f"sample {kind}", original, normalise_words(original, matching_config, minimum_word_length))
        for sample in included_samples
        for kind, original in sample_names(sample)
    )

    
    best_count = 0
    best_candidate_kind = None
    best_comparison_kind = None
    best_comparison_value = None
    for candidate_kind, _, candidate_words in candidate_values:
        for comparison_kind, comparison_value, comparison_words in comparison_values:
            count = len(candidate_words & comparison_words)
            if count > best_count:
                best_count = count
                best_candidate_kind = candidate_kind
                best_comparison_kind = comparison_kind
                best_comparison_value = comparison_value

    # Context can rank a plausible name match, but cannot create membership.
    if best_count == 0:
        return {"eligible": False, "score": 0, "score_reasons": []}

    word_points = min(
        scoring["word_match_max"],
        best_count * scoring["word_match_per_word"],
    )
    score = word_points
    reasons = [{
        "label": "Name words",
        "points": word_points,
        "detail": (
            f"{best_count} word(s) from candidate {best_candidate_kind} "
            f"match {best_comparison_kind}: {best_comparison_value}"
        ),
    }]

    if candidate.session_id is not None and any(
        sample.session_id == candidate.session_id for sample in included_samples
    ):
        points = scoring["same_recording_session"]
        score += points
        reasons.append({"label": "Recording session", "points": points, "detail": "Same recording session"})
    elif candidate.created_at and any(
        sample.created_at and sample.created_at.date() == candidate.created_at.date()
        for sample in included_samples
    ):
        points = scoring["same_recording_day"]
        score += points
        reasons.append({"label": "Recording day", "points": points, "detail": "Same recording day"})

    if song.bpm is not None and candidate.bpm is not None:
        song_bpm = round(song.bpm / 10) * 10
        candidate_bpm = round(candidate.bpm / 10) * 10
        compatible = min(
            abs(candidate_bpm - song_bpm),
            abs(candidate_bpm * 2 - song_bpm),
            abs(candidate_bpm / 2 - song_bpm),
        ) <= 10
        if compatible:
            points = scoring["bpm_compatible"]
            score += points
            reasons.append({"label": "BPM", "points": points, "detail": "Compatible BPM"})

    known_song_time = song.time_signature not in (None, "", "Unknown")
    known_sample_time = candidate.time_signature not in (None, "", "Unknown")
    if known_song_time and known_sample_time and song.time_signature == candidate.time_signature:
        points = scoring["time_signature_compatible"]
        score += points
        reasons.append({"label": "Time signature", "points": points, "detail": song.time_signature})

    return {"eligible": True, "score": score, "score_reasons": reasons}
