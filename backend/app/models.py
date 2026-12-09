"""Database models for music samples."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RecordingSession(Base):
    """A group of recordings made close together in time."""

    __tablename__ = "recording_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String, unique=True, nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    samples: Mapped[list["Sample"]] = relationship(
        back_populates="recording_session"
    )


class Song(Base):
    """A song in the music library."""

    __tablename__ = "songs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False, index=True)
    status: Mapped[str | None] = mapped_column(String, nullable=True)
    samples: Mapped[list["Sample"]] = relationship(back_populates="song")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    shorthand_name: Mapped[str | None] = mapped_column(String, nullable=True)
    bpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_signature: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TagCategory(Base):
    """A category used to group tags."""

    __tablename__ = "tag_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    selection_mode: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    applies_to_samples: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    applies_to_songs: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    color: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="blue",
        server_default="blue",
    )


class Tag(Base):
    """A selectable tag belonging to a category."""

    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("category_id", "name", name="uq_tag_category_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("tag_categories.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SampleTag(Base):
    """Association between a sample and a tag."""

    __tablename__ = "sample_tags"

    sample_id: Mapped[int] = mapped_column(
        ForeignKey("samples.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class SongTag(Base):
    """Association between a song and a tag."""

    __tablename__ = "song_tags"

    song_id: Mapped[int] = mapped_column(
        ForeignKey("songs.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class SampleSongMatchRejection(Base):
    """A persistent decision that a sample does not belong to a song."""

    __tablename__ = "sample_song_match_rejections"
    __table_args__ = (
        UniqueConstraint(
            "sample_id",
            "song_id",
            name="uq_sample_song_match_rejection",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sample_id: Mapped[int] = mapped_column(
        ForeignKey("samples.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    song_id: Mapped[int] = mapped_column(
        ForeignKey("songs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class ProcessedAudioHash(Base):
    """Permanent ledger of audio content already processed by ingest."""

    __tablename__ = "processed_audio_hashes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    # Path relative to the configured storage.library root.
    first_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Sample(Base):
    """An individual audio recording."""

    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    # Path relative to the configured storage.library root.
    path: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("recording_sessions.id"), nullable=True
    )
    song_id: Mapped[int | None] = mapped_column(
        ForeignKey("songs.id"), nullable=True
    )
    song_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    triaged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    allocation_status: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    loudness_lufs: Mapped[float | None] = mapped_column(Float, nullable=True)
    preview_start_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    preview_end_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    bpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    beat_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    bpm_source: Mapped[str | None] = mapped_column(String, nullable=True)
    time_signature: Mapped[str | None] = mapped_column(String, nullable=True)
    version: Mapped[str | None] = mapped_column(String, nullable=True)
    analysis_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    recording_session: Mapped[RecordingSession | None] = relationship(
        back_populates="samples"
    )
    song: Mapped[Song | None] = relationship(back_populates="samples")

    @property
    def reviewed(self) -> bool:
        return self.triaged_at is not None
