from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import AppSetting, Base

engine = create_engine(
    f"sqlite:///{settings.db_file}",
    connect_args={"check_same_thread": False},
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.get(AppSetting, 1) is None:
            db.add(
                AppSetting(
                    id=1,
                    default_clip_count=settings.default_clip_count,
                    edit_style="creator",
                    caption_style="bold",
                    accent_color="#8B5CF6",
                    language="auto",
                    normalize_audio=True,
                    denoise=False,
                    smart_crop=True,
                    retention_hours=settings.retention_hours,
                )
            )
            db.commit()


def get_app_settings(db: Session) -> AppSetting:
    row = db.get(AppSetting, 1)
    if row is None:
        row = AppSetting(id=1, default_clip_count=settings.default_clip_count)
        db.add(row)
        db.commit()
    return row


def clip_stats_for_projects(db: Session, project_ids: list[str]) -> dict[str, dict[str, int]]:
    from .models import Clip

    stats: dict[str, dict[str, int]] = {}
    if not project_ids:
        return stats
    rows = db.execute(
        select(Clip.project_id, Clip.status).where(Clip.project_id.in_(project_ids))
    ).all()
    for project_id, status in rows:
        bucket = stats.setdefault(project_id, {"total": 0, "ready": 0})
        bucket["total"] += 1
        if status == "ready":
            bucket["ready"] += 1
    return stats
