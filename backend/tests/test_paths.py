"""Tests for library-relative audio path handling."""
from pathlib import Path

import pytest

import app.paths as paths


@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "library"
    root.mkdir()
    monkeypatch.setattr(
        paths,
        "load_config",
        lambda: {"storage": {"library": str(root)}},
    )
    return root


def test_absolute_path_converts_to_posix_relative_path(library):
    source = library / "2026" / "12" / "session" / "sample.mp3"
    assert paths.to_relative_library_path(source) == "2026/12/session/sample.mp3"


def test_relative_path_resolves_beneath_library(library):
    assert paths.resolve_library_path("2026/12/sample.mp3") == (
        library / "2026" / "12" / "sample.mp3"
    )


def test_spaces_and_unicode_are_preserved(library):
    source = library / "2026" / "My café sample.mp3"
    relative = paths.to_relative_library_path(source)
    assert relative == "2026/My café sample.mp3"
    assert paths.resolve_library_path(relative) == source


def test_source_outside_library_is_rejected(library, tmp_path):
    with pytest.raises(ValueError, match="outside the configured library"):
        paths.to_relative_library_path(tmp_path / "outside.mp3")


def test_absolute_stored_path_is_rejected(library):
    with pytest.raises(ValueError, match="must be relative"):
        paths.resolve_library_path(library / "sample.mp3")


def test_parent_escape_is_rejected(library):
    with pytest.raises(ValueError, match="escapes the library"):
        paths.resolve_library_path("../outside.mp3")
