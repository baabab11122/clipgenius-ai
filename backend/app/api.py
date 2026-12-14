"""REST API for ClipGenius AI."""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from . import jobs
from .config import settings
from .db import clip_stats_for_projects, get_app_settings, get_db
from .media import MediaError, ensure_fontconfig, probe, tools_status
from .models import Clip, Project
from .pipeline import delete_clip_files, delete_project_files
from .services.analyze import analyze_moments  # noqa: F401 - keeps import graph warm
from .services.ingest import IngestError, validate_url
from .services.render import thumbnail_for_source
from .services.subtitles import CAPTION_STYLES, prepare_cues

router = APIRouter(prefix="/api")

EDIT_STYLES = {"minimal", "bold", "creator", "dynamic"}
CROP_MODES = {"center", "left", "right"}
MAX_HASHTAGS = 12
STEPS = [
    {"key": "ingest", "label": "Video ophalen"},
    {"key": "audio", "label": "Audio analyseren"},
    {"key": "detect", "label": "Beste momenten zoeken"},
    {"key": "render", "label": "Clips monteren"},
    {"key": "export", "label": "Clip exporteren"},
]


class CreateProjectRequest(BaseModel):
    url: str = Field(min_length=5, max_length=2048)
    target_clips: int = Field(default=10, ge=5, le=20)
    edit_style: str = "creator"
    caption_style: str = "bold"
    language: str = "auto"
    normalize_audio: bool = True
    denoise: bool = False
    smart_crop: bool = True


class RegenerateRequest(BaseModel):
    target_clips: int | None = Field(default=None, ge=5, le=20)
    edit_style: str | None = None
    caption_style: str | None = None
    accent_color: str | None = None
    normalize_audio: bool | None = None
    denoise: bool | None = None
    smart_crop: bool | None = None


class ClipUpdateRequest(BaseModel):
    start: float | None = Field(default=None, ge=0)
    end: float | None = Field(default=None, ge=0)
    title: str | None = Field(default=None, max_length=300)
    hook: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=1200)
    hashtags: list[str] | str | None = None
    caption_style: str | None = None
    crop_mode: str | None = None
    cues: list[dict[str, Any]] | None = None


class SettingsUpdate(BaseModel):
    default_clip_count: int | None = Field(default=None, ge=5, le=20)
    edit_style: str | None = None
    caption_style: str | None = None
    accent_color: str | None = None
    language: str | None = None
    normalize_audio: bool | None = None
    denoise: bool | None = None
    smart_crop: bool | None = None
    retention_hours: int | None = Field(default=None, ge=1, le=720)


def _validate_style(value: str | None, fallback: str) -> str:
    if value in EDIT_STYLES:
        return str(value)
    if value in CAPTION_STYLES:
        return str(value)
    return fallback


def _validate_accent(value: str | None, fallback: str = "#8B5CF6") -> str:
    if value and re.fullmatch(r"#[0-9a-fA-F]{6}", value.strip()):
        return value.strip().upper()
    return fallback


def _full_project(db: Session, project: Project) -> dict[str, Any]:
    stats = clip_stats_for_projects(db, [project.id]).get(project.id, {"total": 0, "ready": 0})
    data = project.to_dict(stats)
    data["has_transcript"] = bool(project.transcript)
    data["steps"] = STEPS
    return data


def _get_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project niet gevonden.")
    return project


def _get_clip(db: Session, clip_id: str) -> Clip:
    clip = db.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip niet gevonden.")
    return clip


def _slug(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", text or "").strip("-").lower()
    return value[:60] or "clip"


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "app": settings.app_name, "time": datetime.now(timezone.utc).isoformat()}


@router.get("/config")
def config() -> dict[str, Any]:
    tools = tools_status()
    return {
        "app": settings.app_name,
        "ai": {
            "ready": settings.ai_ready,
            "transcription": settings.ai_ready,
            "ranking": settings.ai_ready,
            "metadata": settings.ai_ready,
            "provider": "OpenAI",
            "model": settings.llm_model,
            "transcription_model": settings.transcription_model,
            "setup_hint": None
            if settings.ai_ready
            else "Zet OPENAI_API_KEY in .env voor AI-ranking, transcriptie en metadata.",
        },
        "media": tools,
        "captions_supported": ensure_fontconfig(),
        "features": {
            "vision": False,
            "speaker_tracking": False,
            "background_music": False,
            "note": "Geen visionmodel of muziekbibliotheek geconfigureerd; "
            "reframing is middelgericht en muziek is niet ingebouwd.",
        },
        "limits": {
            "max_source_seconds": settings.max_source_seconds,
            "max_upload_mb": settings.max_upload_mb,
            "target_clips": [5, 10, 15, 20],
            "retention_hours": settings.retention_hours,
        },
        "caption_styles": list(CAPTION_STYLES.keys()),
        "edit_styles": sorted(EDIT_STYLES),
    }


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    projects = db.query(Project).order_by(Project.created_at.desc()).limit(60).all()
    stats = clip_stats_for_projects(db, [project.id for project in projects])
    result: list[dict[str, Any]] = []
    for project in projects:
        data = project.to_dict(stats.get(project.id, {"total": 0, "ready": 0}))
        data["has_transcript"] = bool(project.transcript)
        result.append(data)
    return result


@router.post("/projects", status_code=201)
def create_project(payload: CreateProjectRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        url = validate_url(payload.url)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    app_settings = get_app_settings(db)
    edit_style = payload.edit_style if payload.edit_style in EDIT_STYLES else app_settings.edit_style
    caption_style = (
        payload.caption_style if payload.caption_style in CAPTION_STYLES else app_settings.caption_style
    )
    project = Project(
        id=str(uuid.uuid4()),
        source_type="url",
        source_url=url,
        title="",
        status="queued",
        stage="In wachtrij",
        target_clips=max(5, min(20, int(payload.target_clips))),
        edit_style=edit_style,
        caption_style=caption_style,
        accent_color=app_settings.accent_color,
        language=payload.language or app_settings.language,
        normalize_audio=payload.normalize_audio,
        denoise=payload.denoise,
        smart_crop=payload.smart_crop,
        mode="heuristic",
    )
    db.add(project)
    db.commit()
    started = jobs.start_project(project.id)
    data = _full_project(db, project)
    if not started:
        data["warning"] = "Er loopt al een taak voor dit project."
    return data


@router.post("/projects/upload", status_code=201)
async def upload_project(
    file: UploadFile = File(...),
    target_clips: int = Form(10),
    edit_style: str = Form("creator"),
    caption_style: str = Form("bold"),
    language: str = Form("auto"),
    normalize_audio: bool = Form(True),
    denoise: bool = Form(False),
    smart_crop: bool = Form(True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    app_settings = get_app_settings(db)
    project_id = str(uuid.uuid4())
    project_dir = settings.media_root / project_id
    project_dir.mkdir(parents=True, exist_ok=True)

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}:
        suffix = ".mp4"
    target = project_dir / f"upload{suffix}"

    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    try:
        with target.open("wb") as handle:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Dit bestand is groter dan {settings.max_upload_mb} MB.",
                    )
                handle.write(chunk)
    except HTTPException:
        delete_project_files(project_id)
        raise
    finally:
        await file.close()

    if size == 0:
        delete_project_files(project_id)
        raise HTTPException(status_code=400, detail="Het geüploade bestand is leeg.")

    try:
        info = probe(target)
    except MediaError as exc:
        delete_project_files(project_id)
        raise HTTPException(status_code=400, detail=f"Ongeldige video: {exc}") from exc
    if not info["has_video"]:
        delete_project_files(project_id)
        raise HTTPException(status_code=400, detail="Dit bestand bevat geen videospoor.")
    if info["duration"] > settings.max_source_seconds:
        delete_project_files(project_id)
        raise HTTPException(
            status_code=400,
            detail=f"Deze video is langer dan {settings.max_source_seconds // 3600} uur.",
        )

    title = Path(file.filename or "Upload").stem[:300]
    thumbnail = thumbnail_for_source(target, project_dir, info["width"], info["height"])
    project = Project(
        id=project_id,
        source_type="upload",
        source_path=str(target),
        title=title,
        status="queued",
        stage="In wachtrij",
        duration=round(info["duration"], 3),
        width=info["width"],
        height=info["height"],
        has_audio=info["has_audio"],
        thumbnail_path=thumbnail,
        target_clips=max(5, min(20, int(target_clips))),
        edit_style=edit_style if edit_style in EDIT_STYLES else app_settings.edit_style,
        caption_style=caption_style if caption_style in CAPTION_STYLES else app_settings.caption_style,
        accent_color=app_settings.accent_color,
        language=language or app_settings.language,
        normalize_audio=bool(normalize_audio),
        denoise=bool(denoise),
        smart_crop=bool(smart_crop),
        mode="heuristic",
    )
    db.add(project)
    db.commit()
    jobs.start_project(project.id)
    return _full_project(db, project)


@router.get("/projects/{project_id}")
def project_detail(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _get_project(db, project_id)
    return _full_project(db, project)


@router.post("/projects/{project_id}/retry")
def retry_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _get_project(db, project_id)
    if jobs.is_running(f"project:{project_id}"):
        raise HTTPException(status_code=409, detail="Dit project wordt al verwerkt.")
    jobs.reset_project(project_id)
    db.refresh(project)
    if not jobs.start_project(project_id):
        raise HTTPException(status_code=409, detail="Het project kon niet opnieuw starten.")
    return _full_project(db, project)


@router.post("/projects/{project_id}/regenerate")
def regenerate_project(
    project_id: str,
    payload: RegenerateRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    project = _get_project(db, project_id)
    if not project.source_path:
        raise HTTPException(status_code=409, detail="De bronvideo ontbreekt; start het project opnieuw.")
    if jobs.is_running(f"project:{project_id}"):
        raise HTTPException(status_code=409, detail="Dit project wordt al verwerkt.")
    if payload.target_clips is not None:
        project.target_clips = max(5, min(20, int(payload.target_clips)))
    if payload.edit_style is not None:
        project.edit_style = _validate_style(payload.edit_style, project.edit_style)
    if payload.caption_style is not None:
        project.caption_style = _validate_style(payload.caption_style, project.caption_style)
    if payload.accent_color is not None:
        project.accent_color = _validate_accent(payload.accent_color, project.accent_color)
    if payload.normalize_audio is not None:
        project.normalize_audio = payload.normalize_audio
    if payload.denoise is not None:
        project.denoise = payload.denoise
    if payload.smart_crop is not None:
        project.smart_crop = payload.smart_crop
    project.status = "queued"
    project.progress = 0
    project.stage = "Opnieuw klaarzetten"
    project.error = None
    db.commit()
    jobs.reset_project(project_id)
    if not jobs.start_project(project_id):
        raise HTTPException(status_code=409, detail="Het project kon niet opnieuw starten.")
    return _full_project(db, project)


@router.delete("/projects/{project_id}", status_code=204)
def remove_project(project_id: str, db: Session = Depends(get_db)) -> None:
    project = _get_project(db, project_id)
    if jobs.is_running(f"project:{project_id}"):
        raise HTTPException(status_code=409, detail="Dit project is nog bezig. Wacht tot het klaar is.")
    db.delete(project)
    db.commit()
    delete_project_files(project_id)


@router.get("/projects/{project_id}/clips")
def project_clips(project_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    _get_project(db, project_id)
    clips = (
        db.query(Clip)
        .filter(Clip.project_id == project_id)
        .order_by(Clip.rank.asc())
        .all()
    )
    return [clip.to_dict() for clip in clips]


@router.get("/projects/{project_id}/download")
def download_project(project_id: str, db: Session = Depends(get_db)) -> FileResponse:
    project = _get_project(db, project_id)
    clips = (
        db.query(Clip)
        .filter(Clip.project_id == project_id, Clip.status == "ready")
        .order_by(Clip.rank.asc())
        .all()
    )
    if not clips:
        raise HTTPException(status_code=404, detail="Er zijn nog geen klaargezette clips.")
    temp = tempfile.NamedTemporaryFile("wb", suffix=".zip", delete=False, dir="/tmp")
    temp.close()
    with zipfile.ZipFile(temp.name, "w", zipfile.ZIP_DEFLATED) as archive:
        manifest = [f"ClipGenius AI — {project.title}", ""]
        for clip in clips:
            if not clip.file_path or not Path(clip.file_path).exists():
                continue
            base = f"{clip.rank:02d}-{_slug(clip.title)}"
            archive.write(clip.file_path, arcname=f"{base}.mp4")
            if clip.srt_path and Path(clip.srt_path).exists():
                archive.write(clip.srt_path, arcname=f"{base}.srt")
            manifest.append(f"{clip.rank}. {clip.title}")
            manifest.append(f"   Tijd: {clip.start:.1f}s - {clip.end:.1f}s | score {clip.score:.0f}/100")
            if clip.description:
                manifest.append(f"   {clip.description}")
            if clip.hashtag_list():
                manifest.append("   " + " ".join(clip.hashtag_list()))
            manifest.append("")
        archive.writestr("metadata.txt", "\n".join(manifest))
    filename = f"clipgenius-{_slug(project.title)}.zip"
    return FileResponse(
        temp.name,
        media_type="application/zip",
        filename=filename,
        background=BackgroundTask(os.unlink, temp.name),
    )


@router.get("/clips/{clip_id}")
def clip_detail(clip_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return _get_clip(db, clip_id).to_dict()


@router.patch("/clips/{clip_id}")
def update_clip(
    clip_id: str,
    payload: ClipUpdateRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    clip = _get_clip(db, clip_id)
    project = _get_project(db, clip.project_id)
    needs_render = False
    old_start, old_end = clip.start, clip.end

    if payload.start is not None:
        clip.start = float(payload.start)
        needs_render = True
    if payload.end is not None:
        clip.end = float(payload.end)
        needs_render = True
    duration = float(project.duration or 0)
    clip.start = max(0.0, min(clip.start, max(0.0, duration - 1.0)))
    clip.end = max(clip.start + 1.0, min(clip.end, duration if duration else clip.end))
    if clip.end - clip.start > 90:
        raise HTTPException(status_code=400, detail="Een clip mag maximaal 90 seconden duren.")
    if clip.end - clip.start < 1:
        raise HTTPException(status_code=400, detail="Een clip moet minimaal 1 seconde duren.")

    if payload.title is not None:
        clip.title = payload.title.strip()[:300]
    if payload.hook is not None:
        clip.hook = payload.hook.strip()[:300]
    if payload.description is not None:
        clip.description = payload.description.strip()[:1200]
    if payload.hashtags is not None:
        if isinstance(payload.hashtags, str):
            raw = re.split(r"[\s,]+", payload.hashtags)
        else:
            raw = payload.hashtags
        hashtags: list[str] = []
        for item in raw:
            tag = str(item).strip().replace(" ", "")
            if not tag:
                continue
            if not tag.startswith("#"):
                tag = "#" + tag
            if len(tag) > 1:
                hashtags.append(tag[:42])
        clip.hashtags = json.dumps(hashtags[:MAX_HASHTAGS])
    if payload.caption_style is not None:
        if payload.caption_style not in CAPTION_STYLES:
            raise HTTPException(status_code=400, detail="Onbekende ondertitelstijl.")
        clip.caption_style = payload.caption_style
        needs_render = True
    if payload.crop_mode is not None:
        if payload.crop_mode not in CROP_MODES:
            raise HTTPException(status_code=400, detail="Onbekende uitsnede.")
        clip.crop_mode = payload.crop_mode
        needs_render = True
    if payload.cues is not None:
        clip.cues = json.dumps(_validate_cues(payload.cues, clip.end - clip.start))
        clip.subtitle_count = len(json.loads(clip.cues))
        needs_render = True

    if needs_render and (clip.start, clip.end) != (old_start, old_end):
        if project.transcript:
            try:
                transcript = json.loads(project.transcript)
                global_cues = transcript.get("cues") if isinstance(transcript, dict) else None
            except ValueError:
                global_cues = None
            if global_cues:
                clip.cues = json.dumps(
                    prepare_cues(global_cues, clip.start, clip.end), ensure_ascii=False
                )
                clip.subtitle_count = len(json.loads(clip.cues))

    if needs_render:
        clip.status = "pending"
        clip.error = None
    db.commit()
    return clip.to_dict()


def _validate_cues(raw: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for item in raw[:200]:
        if not isinstance(item, dict):
            continue
        try:
            start = max(0.0, float(item.get("start") or 0))
            end = min(duration, float(item.get("end") or 0))
        except (TypeError, ValueError):
            continue
        text = str(item.get("text") or "").strip()
        if not text or end <= start:
            continue
        cleaned.append({"start": round(start, 3), "end": round(end, 3), "text": text[:200]})
    cleaned.sort(key=lambda cue: cue["start"])
    return cleaned


@router.post("/clips/{clip_id}/rerender")
def rerender_clip(clip_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clip = _get_clip(db, clip_id)
    if jobs.is_running(f"clip:{clip_id}"):
        raise HTTPException(status_code=409, detail="Deze clip wordt al opnieuw gerenderd.")
    jobs.reset_clip(clip_id)
    db.refresh(clip)
    if not jobs.start_clip_render(clip_id):
        raise HTTPException(status_code=409, detail="De clip kon niet opnieuw starten.")
    return clip.to_dict()


@router.delete("/clips/{clip_id}", status_code=204)
def delete_clip(clip_id: str, db: Session = Depends(get_db)) -> None:
    clip = _get_clip(db, clip_id)
    if jobs.is_running(f"clip:{clip_id}"):
        raise HTTPException(status_code=409, detail="Deze clip wordt nog verwerkt.")
    delete_clip_files(clip)
    db.delete(clip)
    db.commit()


@router.get("/clips/{clip_id}/download")
def download_clip(clip_id: str, db: Session = Depends(get_db)) -> FileResponse:
    clip = _get_clip(db, clip_id)
    if clip.status != "ready" or not clip.file_path:
        raise HTTPException(status_code=404, detail="Deze clip is nog niet klaar.")
    path = Path(clip.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Het clipbestand ontbreekt.")
    return FileResponse(
        str(path),
        media_type="video/mp4",
        filename=f"{_slug(clip.title)}.mp4",
    )


@router.get("/clips/{clip_id}/subtitles")
def download_subtitles(clip_id: str, db: Session = Depends(get_db)) -> FileResponse:
    clip = _get_clip(db, clip_id)
    if not clip.srt_path or not Path(clip.srt_path).exists():
        raise HTTPException(status_code=404, detail="Deze clip heeft geen ondertitelbestand.")
    return FileResponse(
        clip.srt_path,
        media_type="application/x-subrip",
        filename=f"{_slug(clip.title)}.srt",
    )


@router.get("/settings")
def read_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    return get_app_settings(db).to_dict()


@router.patch("/settings")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = get_app_settings(db)
    if payload.default_clip_count is not None:
        row.default_clip_count = payload.default_clip_count
    if payload.edit_style is not None:
        if payload.edit_style not in EDIT_STYLES:
            raise HTTPException(status_code=400, detail="Onbekende stijl.")
        row.edit_style = payload.edit_style
    if payload.caption_style is not None:
        if payload.caption_style not in CAPTION_STYLES:
            raise HTTPException(status_code=400, detail="Onbekende ondertitelstijl.")
        row.caption_style = payload.caption_style
    if payload.accent_color is not None:
        row.accent_color = _validate_accent(payload.accent_color, row.accent_color)
    if payload.language is not None:
        row.language = payload.language[:12]
    if payload.normalize_audio is not None:
        row.normalize_audio = payload.normalize_audio
    if payload.denoise is not None:
        row.denoise = payload.denoise
    if payload.smart_crop is not None:
        row.smart_crop = payload.smart_crop
    if payload.retention_hours is not None:
        row.retention_hours = payload.retention_hours
        settings.retention_hours = payload.retention_hours
    db.commit()
    return row.to_dict()


@router.get("/usage")
def usage(db: Session = Depends(get_db)) -> dict[str, Any]:
    projects = db.query(Project).all()
    clips = db.query(Clip).all()
    ready_clips = [clip for clip in clips if clip.status == "ready"]
    completed = [project for project in projects if project.status == "completed"]
    processing = [project for project in projects if project.status in {"queued", "downloading", "analyzing", "rendering"}]
    storage_bytes = 0
    if settings.media_root.exists():
        for path in settings.media_root.rglob("*"):
            try:
                if path.is_file():
                    storage_bytes += path.stat().st_size
            except OSError:
                continue
    processed_seconds = sum(float(project.duration or 0) for project in completed)
    return {
        "projects_total": len(projects),
        "projects_completed": len(completed),
        "projects_processing": len(processing),
        "projects_failed": len([project for project in projects if project.status == "failed"]),
        "clips_total": len(clips),
        "clips_ready": len(ready_clips),
        "clips_ai": len([clip for clip in ready_clips if clip.title and clip.description]),
        "processed_seconds": round(processed_seconds, 1),
        "storage_bytes": storage_bytes,
        "modes": {
            "ai": len([project for project in projects if project.mode == "ai"]),
            "heuristic": len([project for project in projects if project.mode != "ai"]),
        },
        "plan": {
            "name": "Development",
            "status": "gratis testfase",
            "credits": None,
            "note": "Geen betaalsysteem actief; credits worden niet afgetrokken.",
        },
    }
