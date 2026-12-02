import pytest

from app.preview import PreviewRangeError, validate_preview_range


def test_accepts_valid_preview_range():
    result = validate_preview_range(
        start_seconds=1.25,
        end_seconds=6.75,
        music_start_seconds=0.5,
        duration_seconds=7.66,
    )
    assert result.start_seconds == 1.25
    assert result.end_seconds == 6.75


def test_reset_uses_music_start_and_duration():
    result = validate_preview_range(
        start_seconds=None,
        end_seconds=None,
        music_start_seconds=1.5,
        duration_seconds=7.66,
    )
    assert result.start_seconds is None
    assert result.end_seconds is None
    assert result.effective_start_seconds == 1.5
    assert result.effective_end_seconds == 7.66


def test_rejects_negative_start():
    with pytest.raises(PreviewRangeError) as error:
        validate_preview_range(
            start_seconds=-0.1,
            end_seconds=2,
            music_start_seconds=0,
            duration_seconds=7.66,
        )
    assert error.value.code == "preview_start_negative"


def test_rejects_end_after_duration():
    with pytest.raises(PreviewRangeError) as error:
        validate_preview_range(
            start_seconds=1,
            end_seconds=7.661,
            music_start_seconds=0,
            duration_seconds=7.66,
        )
    assert error.value.detail() == {
        "code": "preview_end_after_duration",
        "message": "Preview end must not exceed sample duration.",
        "preview_end_seconds": 7.661,
        "duration_seconds": 7.66,
    }


def test_rejects_range_shorter_than_quarter_second():
    with pytest.raises(PreviewRangeError) as error:
        validate_preview_range(
            start_seconds=2,
            end_seconds=2.2,
            music_start_seconds=0,
            duration_seconds=7.66,
        )
    assert error.value.code == "preview_too_short"
