"""End-to-end pipeline: ingest, transcribe, analyze, render and store."""

from __future__ import annotations

import json
import shutil
import traceback
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import settings
from .db import SessionLocal
from .media import MediaError, probe
from .models import Clip, Project
from .services.ai import AIError, generate_metadata
from .services.analyze import analyze_moments
from .services.ingest import IngestError, download_source, validate_url
from .services.render import render_clip, thumbnail_for_source
from .services.subtitles import prepare_cues
from .services.transcribe import TranscriptionError, transcribe

DEFAULT_HASHTAGS: dict[str, list[str]] = {
    "minimal": ["#shorts", "#clip"],
    "bold": ["#viral", "#fyp", "#shorts"],
    "creator": ["#creator", "#reels", "#shorts"],
    "dynamic": ["#viral", "#fyp", "#trending"],
}


class PipelineError(RuntimeError):
    pass


def _update(project_id: str, **fields: Any) -> None:
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project is None:
            return
        for key, value in fields.items():
            if hasattr(project, key):
                setattr(project, key, value)
        db.commit()


def _warn(project_id: str, message: str) -> None:
    text = (message or "").strip()
    if not text:
        return
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project is None:
            return
        existing = (project.warning or "").strip()
        if text in existing:
            return
        combined = (existing + " " + text).strip() if existing else text
        project.warning = combined[:1800]
        db.commit()


def _format_seconds(value: float) -> str:
    value = max(0, int(value))
    return f"{value // 60}:{value % 60:02d}"


def _heuristic_title(project_title: str, moment: dict[str, Any]) -> str:
    text = (moment.get("text") or "").strip()
    if text:
        sentence = text.split(". ")[0].strip()
        title = sentence[:70].rstrip()
        if title:
            return title
    return f"{project_title[:60]} — {_format_seconds(float(moment['start']))}"


def _heuristic_hashtags(edit_style: str) -> list[str]:
    return DEFAULT_HASHTAGS.get(edit_style, DEFAULT_HASHTAGS["creator"])


def run_project(project_id: str) -> None:
    """Process one project. Safe to call from a worker thread."""
    try:
        with SessionLocal() as db:
            project = db.get(Project, project_id)
            if project is None:
                return
            source_type = project.source_type
            source_url = project.source_url
            source_path = project.source_path
            project_title = project.title
            target = project.target_clips
            edit_style = project.edit_style
            caption_style = project.caption_style
            language = project.language
            stored_transcript = project.transcript
            mode = project.mode

        project_dir = settings.media_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        source = Path(source_path) if source_path else None
        if source is None or not source.exists():
            if source_type != "url" or not source_url:
                raise PipelineError(
                    "Geen bronbestand gevonden. Upload de video opnieuw of plak een geldige link."
                )
            _update(project_id, status="downloading", progress=3, stage="Video ophalen", error=None)
            url = validate_url(source_url)

            def ingest_progress(value: float) -> None:
                _update(project_id, progress=int(3 + max(0.0, min(1.0, value)) * 32))

            source, downloaded_title = download_source(url, project_dir, ingest_progress)
            project_title = (downloaded_title or project_title or "Video")[:300]
            _update(project_id, source_path=str(source), title=project_title)

        _update(project_id, status="analyzing", progress=37, stage="Video controleren", error=None)
        info = probe(source)
        if not info["has_video"]:
            raise PipelineError("Dit bestand bevat geen videospoor.")
        duration = float(info["duration"])
        if duration < 1.0:
            raise PipelineError("De video is te kort om clips van te maken.")
        if duration > settings.max_source_seconds:
            raise PipelineError(
                f"Deze video duurt {_format_seconds(duration)} en is langer dan het maximum van "
                f"{_format_seconds(settings.max_source_seconds)}."
            )

        project_title = (project_title or source.stem)[:300]
        thumb_path = thumbnail_for_source(source, project_dir, info["width"], info["height"])
        _update(
            project_id,
            duration=round(duration, 3),
            width=info["width"],
            height=info["height"],
            has_audio=info["has_audio"],
            title=project_title,
            thumbnail_path=thumb_path,
            progress=40,
        )

        cues: list[dict[str, Any]] = []
        transcript_text = ""
        detected_language: str | None = None
        if stored_transcript:
            try:
                payload = json.loads(stored_transcript)
                if isinstance(payload, dict):
                    cues = payload.get("cues") or []
                    transcript_text = str(payload.get("text") or "")
                    detected_language = payload.get("language") or None
            except ValueError:
                cues = []

        if not cues and info["has_audio"] and settings.ai_ready:
            _update(project_id, stage="Audio transcriberen", progress=43)
            try:
                def transcribe_progress(value: float) -> None:
                    _update(project_id, progress=int(43 + max(0.0, min(1.0, value)) * 16))

                cues, detected_language = transcribe(
                    source,
                    duration,
                    language=language,
                    on_progress=transcribe_progress,
                )
                transcript_text = " ".join(
                    str(item.get("text") or "") for item in cues
                ).strip()
                _update(
                    project_id,
                    transcript=json.dumps(
                        {"cues": cues, "text": transcript_text, "language": detected_language},
                        ensure_ascii=False,
                    ),
                    detected_language=detected_language,
                )
            except TranscriptionError as exc:
                cues = []
                transcript_text = ""
                _warn(project_id, f"Transcriptie overgeslagen: {exc}")
        elif not info["has_audio"]:
            _warn(project_id, "De bron heeft geen audiospoor; momenten zijn op beeld gebaseerd.")

        _update(project_id, status="analyzing", progress=60, stage="Beste momenten zoeken")
        moments, ai_mode, analysis_warning = analyze_moments(
            str(source),
            duration,
            cues,
            int(target or 10),
            has_audio=bool(info["has_audio"]),
            on_stage=lambda label: _update(project_id, stage=label),
        )
        if analysis_warning:
            _warn(project_id, analysis_warning)

        # Replace previous clips and files.
        _clear_clips(project_id)
        clip_ids: list[str] = []
        with SessionLocal() as db:
            for rank, moment in enumerate(moments, start=1):
                clip_start = float(moment["start"])
                clip_end = float(moment["end"])
                clip_cues = prepare_cues(cues, clip_start, clip_end) if cues else []
                clip = Clip(
                    id=str(uuid.uuid4()),
                    project_id=project_id,
                    rank=rank,
                    start=clip_start,
                    end=clip_end,
                    score=float(moment.get("score") or 0.0),
                    reason=str(moment.get("reason") or "")[:500],
                    title=_heuristic_title(project_title, moment),
                    hook="",
                    description="",
                    hashtags=json.dumps(_heuristic_hashtags(edit_style)),
                    caption_style=caption_style,
                    crop_mode="center",
                    cues=json.dumps(clip_cues, ensure_ascii=False),
                    subtitle_count=len(clip_cues),
                    status="pending",
                )
                db.add(clip)
                clip_ids.append(clip.id)
            db.commit()

        _update(project_id, mode=ai_mode, progress=66, stage="Titels en metadata maken")
        _apply_metadata(project_id, project_title, cues, edit_style, language)

        _update(project_id, status="rendering", progress=71, stage="Clips monteren")
        total = len(clip_ids)
        failures = 0
        rendered = 0
        for index, clip_id in enumerate(clip_ids, start=1):
            with SessionLocal() as db:
                clip = db.get(Clip, clip_id)
                project = db.get(Project, project_id)
                if clip is None or project is None:
                    continue
                clip.status = "rendering"
                db.commit()
                try:
                    result = render_clip(project, clip, source, project_dir)
                    clip.file_path = result["file_path"]
                    clip.thumb_path = result["thumb_path"]
                    clip.srt_path = result["srt_path"]
                    clip.captions_burned = bool(result["captions_burned"])
                    clip.subtitle_count = int(result["subtitle_count"])
                    if result["cues"]:
                        clip.cues = json.dumps(result["cues"], ensure_ascii=False)
                    clip.status = "ready"
                    clip.error = None
                    if result.get("warning"):
                        _warn(project_id, str(result["warning"]))
                    rendered += 1
                except (MediaError, Exception) as exc:  # noqa: BLE001 - one clip must not kill the project
                    failures += 1
                    clip.status = "failed"
                    clip.error = str(exc)[:600]
                    _warn(project_id, f"Clip {index} mislukt: {str(exc)[:300]}")
                project.progress = 71 + int(index / max(1, total) * 27)
                project.stage = f"Clip {index}/{total} exporteren"
                db.commit()

        if rendered == 0:
            raise PipelineError(
                "Geen enkele clip kon worden gerenderd. Controleer de FFmpeg-log en de bronvideo."
            )

        final_stage = f"Klaar — {rendered} clips gegenereerd"
        if failures:
            final_stage += f", {failures} mislukt"
        _update(
            project_id,
            status="completed",
            progress=100,
            stage=final_stage,
        )
    except Exception as exc:  # noqa: BLE001 - surfaced to the client
        traceback.print_exc()
        message = str(exc) if str(exc) else exc.__class__.__name__
        with SessionLocal() as db:
            project = db.get(Project, project_id)
            if project is not None:
                project.status = "failed"
                project.error = message[:1200]
                project.stage = "Verwerking mislukt"
                for clip in project.clips:
                    if clip.status in {"pending", "rendering"}:
                        clip.status = "failed"
                        clip.error = message[:600]
                db.commit()


def _apply_metadata(
    project_id: str,
    project_title: str,
    cues: list[dict[str, Any]],
    edit_style: str,
    language: str,
) -> None:
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project is None:
            return
        clips = sorted(project.clips, key=lambda item: item.rank)
        if not clips:
            return
        metadata: dict[int, dict[str, Any]] = {}
        if cues and settings.ai_ready:
            payload = [
                {
                    "index": index,
                    "start": clip.start,
                    "end": clip.end,
                    "text": _text_for(cues, clip.start, clip.end),
                    "reason": clip.reason,
                }
                for index, clip in enumerate(clips)
            ]
            for batch_start in range(0, len(payload), 8):
                batch = payload[batch_start:batch_start + 8]
                try:
                    generated = generate_metadata(
                        project_title,
                        batch,
                        language if language != "auto" else "Nederlands",
                        edit_style,
                    )
                except AIError as exc:
                    _warn(project_id, f"AI-metadata niet beschikbaar: {exc}")
                    break
                for item in generated:
                    metadata[item["index"]] = item

        for index, clip in enumerate(clips):
            generated = metadata.get(index)
            if generated:
                if generated.get("title"):
                    clip.title = generated["title"][:300]
                if generated.get("hook"):
                    clip.hook = generated["hook"][:300]
                if generated.get("description"):
                    clip.description = generated["description"][:1000]
                if generated.get("hashtags"):
                    clip.hashtags = json.dumps(generated["hashtags"])
            else:
                text = _text_for(cues, clip.start, clip.end).strip()
                if text:
                    if not clip.title:
                        clip.title = text[:70]
                    clip.description = text[:220]
                    clip.hook = text[:90]
                else:
                    if not clip.title:
                        clip.title = f"Hoogtepunt {_format_seconds(clip.start)}"
                    clip.description = f"Fragment uit {project_title}."
                    clip.hook = clip.reason or "Sterk moment uit de video."
                if not clip.hashtags or clip.hashtags == "[]":
                    clip.hashtags = json.dumps(_heuristic_hashtags(edit_style))
        db.commit()


def _text_for(cues: list[dict[str, Any]], start: float, end: float) -> str:
    parts: list[str] = []
    for cue in cues:
        try:
            cue_start = float(cue.get("start") or 0)
            cue_end = float(cue.get("end") or 0)
        except (TypeError, ValueError):
            continue
        if cue_end <= start + 0.05 or cue_start >= end - 0.05:
            continue
        text = str(cue.get("text") or "").strip()
        if text:
            parts.append(text)
    return " ".join(parts).strip()


def _clear_clips(project_id: str) -> None:
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project is None:
            return
        for clip in list(project.clips):
            db.delete(clip)
        db.commit()
    clips_dir = settings.media_root / project_id / "clips"
    if clips_dir.exists():
        shutil.rmtree(clips_dir, ignore_errors=True)


def rerender_clip(clip_id: str) -> None:
    """Re-render a single clip after edits."""
    try:
        with SessionLocal() as db:
            clip = db.get(Clip, clip_id)
            if clip is None:
                return
            project = db.get(Project, clip.project_id)
            if project is None or not project.source_path:
                clip.status = "failed"
                clip.error = "Bronvideo ontbreekt."
                db.commit()
                return
            source = Path(project.source_path)
            project_dir = settings.media_root / project.id
            clip.status = "rendering"
            clip.error = None
            db.commit()
            try:
                result = render_clip(project, clip, source, project_dir)
                clip.file_path = result["file_path"]
                clip.thumb_path = result["thumb_path"]
                clip.srt_path = result["srt_path"]
                clip.captions_burned = bool(result["captions_burned"])
                clip.subtitle_count = int(result["subtitle_count"])
                if result["cues"]:
                    clip.cues = json.dumps(result["cues"], ensure_ascii=False)
                clip.status = "ready"
                clip.error = None
                db.commit()
                if result.get("warning"):
                    _warn(project.id, str(result["warning"]))
            except Exception as exc:  # noqa: BLE001 - shown per clip
                clip.status = "failed"
                clip.error = str(exc)[:600]
                db.commit()
    except Exception:  # noqa: BLE001 - never crash a worker
        traceback.print_exc()


def delete_clip_files(clip: Clip) -> None:
    for path in (clip.file_path, clip.thumb_path, clip.srt_path):
        if path:
            try:
                Path(path).unlink(missing_ok=True)
            except OSError:
                pass


def delete_project_files(project_id: str) -> None:
    shutil.rmtree(settings.media_root / project_id, ignore_errors=True)


def cleanup_expired() -> int:
    """Delete completed/failed projects older than the retention window."""
    hours = settings.retention_hours
    if hours <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    removed = 0
    with SessionLocal() as db:
        projects = db.query(Project).all()
        for project in projects:
            if project.status not in {"completed", "failed"}:
                continue
            updated = project.updated_at or project.created_at
            if updated is None:
                continue
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            if updated >= cutoff:
                continue
            project_id = project.id
            db.delete(project)
            db.commit()
            delete_project_files(project_id)
            removed += 1
    return removed
