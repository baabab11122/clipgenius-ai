from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(16), default="url")
    source_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(24), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(160), default="In wachtrij")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    warning: Mapped[str | None] = mapped_column(Text, nullable=True)

    duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_audio: Mapped[bool] = mapped_column(Boolean, default=True)
    language: Mapped[str] = mapped_column(String(12), default="auto")
    detected_language: Mapped[str | None] = mapped_column(String(12), nullable=True)

    mode: Mapped[str] = mapped_column(String(16), default="heuristic")
    target_clips: Mapped[int] = mapped_column(Integer, default=10)
    edit_style: Mapped[str] = mapped_column(String(24), default="creator")
    caption_style: Mapped[str] = mapped_column(String(24), default="bold")
    accent_color: Mapped[str] = mapped_column(String(9), default="#8B5CF6")
    normalize_audio: Mapped[bool] = mapped_column(Boolean, default=True)
    denoise: Mapped[bool] = mapped_column(Boolean, default=False)
    smart_crop: Mapped[bool] = mapped_column(Boolean, default=True)

    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    clips: Mapped[list["Clip"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Clip.rank",
        lazy="selectin",
    )

    def to_dict(self, clip_stats: dict[str, int] | None = None) -> dict[str, Any]:
        stats = clip_stats or {}
        return {
            "id": self.id,
            "title": self.title,
            "source_url": self.source_url,
            "source_type": self.source_type,
            "status": self.status,
            "progress": self.progress,
            "stage": self.stage,
            "error": self.error,
            "warning": self.warning,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "has_audio": self.has_audio,
            "language": self.language,
            "detected_language": self.detected_language,
            "mode": self.mode,
            "target_clips": self.target_clips,
            "edit_style": self.edit_style,
            "caption_style": self.caption_style,
            "accent_color": self.accent_color,
            "normalize_audio": self.normalize_audio,
            "denoise": self.denoise,
            "smart_crop": self.smart_crop,
            "thumbnail_url": media_url(self.thumbnail_path),
            "clip_count": stats.get("total", 0),
            "ready_count": stats.get("ready", 0),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Clip(Base):
    __tablename__ = "clips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int] = mapped_column(Integer, default=0)

    start: Mapped[float] = mapped_column(Float, default=0.0)
    end: Mapped[float] = mapped_column(Float, default=0.0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    reason: Mapped[str] = mapped_column(Text, default="")

    title: Mapped[str] = mapped_column(String(300), default="")
    hook: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    hashtags: Mapped[str] = mapped_column(Text, default="[]")

    status: Mapped[str] = mapped_column(String(24), default="pending")
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumb_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    srt_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    caption_style: Mapped[str] = mapped_column(String(24), default="bold")
    crop_mode: Mapped[str] = mapped_column(String(16), default="center")
    captions_burned: Mapped[bool] = mapped_column(Boolean, default=False)
    subtitle_count: Mapped[int] = mapped_column(Integer, default=0)
    cues: Mapped[str] = mapped_column(Text, default="[]")

    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    project: Mapped[Project] = relationship(back_populates="clips")

    def hashtag_list(self) -> list[str]:
        try:
            value = json.loads(self.hashtags or "[]")
            return [str(item) for item in value] if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []

    def cue_list(self) -> list[dict[str, Any]]:
        try:
            value = json.loads(self.cues or "[]")
            return value if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "rank": self.rank,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "duration": round(max(0.0, self.end - self.start), 3),
            "score": round(self.score, 1),
            "reason": self.reason,
            "title": self.title,
            "hook": self.hook,
            "description": self.description,
            "hashtags": self.hashtag_list(),
            "status": self.status,
            "video_url": media_url(self.file_path),
            "thumbnail_url": media_url(self.thumb_path),
            "srt_url": media_url(self.srt_path),
            "error": self.error,
            "caption_style": self.caption_style,
            "crop_mode": self.crop_mode,
            "captions_burned": self.captions_burned,
            "subtitle_count": self.subtitle_count,
            "cues": self.cue_list(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    default_clip_count: Mapped[int] = mapped_column(Integer, default=10)
    edit_style: Mapped[str] = mapped_column(String(24), default="creator")
    caption_style: Mapped[str] = mapped_column(String(24), default="bold")
    accent_color: Mapped[str] = mapped_column(String(9), default="#8B5CF6")
    language: Mapped[str] = mapped_column(String(12), default="auto")
    normalize_audio: Mapped[bool] = mapped_column(Boolean, default=True)
    denoise: Mapped[bool] = mapped_column(Boolean, default=False)
    smart_crop: Mapped[bool] = mapped_column(Boolean, default=True)
    retention_hours: Mapped[int] = mapped_column(Integer, default=72)

    def to_dict(self) -> dict[str, Any]:
        return {
            "default_clip_count": self.default_clip_count,
            "edit_style": self.edit_style,
            "caption_style": self.caption_style,
            "accent_color": self.accent_color,
            "language": self.language,
            "normalize_audio": self.normalize_audio,
            "denoise": self.denoise,
            "smart_crop": self.smart_crop,
            "retention_hours": self.retention_hours,
        }


def media_url(path: str | None) -> str | None:
    """Convert an absolute storage path into a public /media URL."""
    if not path:
        return None
    from pathlib import Path

    from .config import settings

    try:
        relative = Path(path).resolve().relative_to(settings.media_root.resolve())
    except (ValueError, OSError):
        return None
    return "/media/" + relative.as_posix()
