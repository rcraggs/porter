"""Safe conversion between stored library-relative paths and filesystem paths."""
from pathlib import Path

from app.config import load_config


def library_root() -> Path:
    """Return the configured audio-library root as an absolute path."""
    return Path(load_config()["storage"]["library"]).expanduser().resolve()


def to_relative_library_path(path: str | Path) -> str:
    """Return an absolute library file path in its database representation."""
    root = library_root()
    absolute = Path(path).expanduser().resolve()
    try:
        relative = absolute.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"Audio path is outside the configured library: {absolute}"
        ) from exc
    if not relative.parts:
        raise ValueError("Audio path must identify a file within the library")
    return relative.as_posix()


def resolve_library_path(path: str | Path) -> Path:
    """Resolve a stored relative path safely beneath the configured library."""
    stored = Path(path)
    if stored.is_absolute():
        raise ValueError(f"Stored audio path must be relative: {path}")
    root = library_root()
    resolved = (root / stored).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Stored audio path escapes the library: {path}") from exc
    if resolved == root:
        raise ValueError("Stored audio path must identify a file within the library")
    return resolved
