"""Database models for music samples."""

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship


from app.database import Base


class RecordingSession(Base):
    """A group of recordings made close together in time."""

    __tablename__ = "recording_sessions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    session_id: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False,
        index=True,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    samples: Mapped[list["Sample"]] = relationship(
        back_populates="recording_session"
    )


class Song(Base):
    """A confirmed or provisional song."""

    __tablename__ = "songs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    title: Mapped[str] = mapped_column(
        String,
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="provisional",
    )

    samples: Mapped[list["Sample"]] = relationship(
        back_populates="song"
    )


class Sample(Base):
    """An individual audio recording."""

    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    filename: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    path: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("recording_sessions.id"),
        nullable=True,
    )

    song_id: Mapped[int | None] = mapped_column(
        ForeignKey("songs.id"),
        nullable=True,
    )

    duration_seconds: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    music_start_seconds: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    bpm: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    beat_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    time_signature: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    time_signature_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    reconciliation_confidence: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    purpose: Mapped[list[str] | None] = mapped_column(
    JSON,
    nullable=True,
    )

    content: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    variant: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    version: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    analysis_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    recording_session: Mapped[RecordingSession | None] = relationship(
        back_populates="samples"
    )

    song: Mapped[Song | None] = relationship(
        back_populates="samples"
    )