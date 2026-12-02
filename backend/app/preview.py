"""Validation and normalisation for persisted sample preview ranges."""

from dataclasses import dataclass


MIN_PREVIEW_SECONDS = 0.25


class PreviewRangeError(ValueError):
    """A preview range violates the API contract."""

    def __init__(self, code: str, message: str, **values):
        super().__init__(message)
        self.code = code
        self.message = message
        self.values = values

    def detail(self) -> dict:
        return {
            "code": self.code,
            "message": self.message,
            **self.values,
        }


@dataclass(frozen=True)
class PreviewRange:
    start_seconds: float | None
    end_seconds: float | None
    effective_start_seconds: float
    effective_end_seconds: float


def validate_preview_range(
    *,
    start_seconds: float | None,
    end_seconds: float | None,
    music_start_seconds: float | None,
    duration_seconds: float | None,
) -> PreviewRange:
    """Validate requested values and return the canonical persisted range."""

    if duration_seconds is None or duration_seconds <= 0:
        raise PreviewRangeError(
            "preview_duration_unknown",
            "Preview editing requires a known positive sample duration.",
            duration_seconds=duration_seconds,
        )

    effective_start = (
        start_seconds
        if start_seconds is not None
        else music_start_seconds or 0.0
    )
    effective_end = (
        end_seconds
        if end_seconds is not None
        else duration_seconds
    )

    if effective_start < 0:
        raise PreviewRangeError(
            "preview_start_negative",
            "Preview start must not be negative.",
            preview_start_seconds=effective_start,
        )

    if effective_start > duration_seconds:
        raise PreviewRangeError(
            "preview_start_after_duration",
            "Preview start must not exceed sample duration.",
            preview_start_seconds=effective_start,
            duration_seconds=duration_seconds,
        )

    if effective_end > duration_seconds:
        raise PreviewRangeError(
            "preview_end_after_duration",
            "Preview end must not exceed sample duration.",
            preview_end_seconds=effective_end,
            duration_seconds=duration_seconds,
        )

    if effective_end - effective_start < MIN_PREVIEW_SECONDS:
        raise PreviewRangeError(
            "preview_too_short",
            f"Preview must be at least {MIN_PREVIEW_SECONDS} seconds long.",
            preview_start_seconds=effective_start,
            preview_end_seconds=effective_end,
            minimum_seconds=MIN_PREVIEW_SECONDS,
        )

    return PreviewRange(
        start_seconds=(round(start_seconds, 3) if start_seconds is not None else None),
        end_seconds=(round(end_seconds, 3) if end_seconds is not None else None),
        effective_start_seconds=round(effective_start, 3),
        effective_end_seconds=round(effective_end, 3),
    )
