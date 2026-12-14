"""FFmpeg clip rendering: crop to 9:16, captions, audio cleanup and thumbnails."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from ..config import settings
from ..media import MediaError, ensure_fontconfig, ffmpeg, media_env, probe, run
from .subtitles import build_ass, build_srt

OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920


def render_clip(
    project: Any,
    clip: Any,
    source_path: Path,
    project_dir: Path,
) -> dict[str, Any]:
    """Cut, reframe, caption and encode one clip. Returns the persisted paths."""
    start = max(0.0, float(clip.start))
    end = float(clip.end)
    if end <= start + 0.4:
        raise MediaError("De eindtijd moet na de begintijd liggen.")
    duration = end - start

    clips_dir = project_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    name = f"clip_{clip.rank:02d}_{clip.id[:8]}"
    output = clips_dir / f"{name}.mp4"
    thumb = clips_dir / f"{name}.jpg"
    srt_path = clips_dir / f"{name}.srt"
    ass_path = clips_dir / "captions.ass"

    cues = [cue for cue in clip.cue_list() if isinstance(cue, dict)]
    cues = _clamp_cues(cues, duration)
    caption_requested = bool(cues)
    captions_burned = bool(cues) and ensure_fontconfig()

    if cues:
        srt_path.write_text(build_srt(cues), encoding="utf-8")
    else:
        srt_path.unlink(missing_ok=True)

    crop = _crop_box(
        int(project.width or 16),
        int(project.height or 9),
        str(clip.crop_mode or "center"),
        bool(project.smart_crop),
    )
    has_audio = bool(project.has_audio)

    audio_chain_parts = ["aresample=48000"]
    if bool(project.denoise):
        audio_chain_parts.append("afftdn=nf=-25")
    if bool(project.normalize_audio):
        audio_chain_parts.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    audio_chain_parts.append("afade=t=in:st=0:d=0.12")
    audio_chain_parts.append(f"afade=t=out:st={max(0.0, duration - 0.25):.2f}:d=0.25")
    audio_chain = ",".join(audio_chain_parts)

    def build_command(burn: bool) -> list[str]:
        filters = [
            f"crop={crop['width']}:{crop['height']}:{crop['x']}:{crop['y']}",
            f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}:flags=lanczos",
            "setsar=1",
            "fade=t=in:st=0:d=0.15",
            f"fade=t=out:st={max(0.0, duration - 0.25):.2f}:d=0.25",
        ]
        if burn:
            ass_path.write_text(
                build_ass(cues, str(clip.caption_style or "bold"), str(project.accent_color or "#8B5CF6")),
                encoding="utf-8",
            )
            fontsdir = escape_filter_path(str(settings.fonts_dir))
            filters.append(f"subtitles=filename=captions.ass:fontsdir={fontsdir}")
        filters.append("format=yuv420p")
        video_chain = ",".join(filters)
        cmd = [
            ffmpeg(),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{duration:.3f}",
            "-i",
            str(source_path),
        ]
        if has_audio:
            cmd += [
                "-filter_complex",
                f"[0:v]{video_chain}[v];[0:a]{audio_chain}[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
            ]
        else:
            cmd += ["-vf", video_chain, "-map", "0:v:0"]
        cmd += [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-level", "4.1",
        ]
        if has_audio:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        cmd += ["-movflags", "+faststart", "-t", f"{duration:.3f}", str(output)]
        return cmd

    try:
        _run_render(build_command(captions_burned), duration, cwd=clips_dir)
    except MediaError:
        if not captions_burned:
            raise
        # Retry once without burned captions so the clip is not lost.
        captions_burned = False
        _run_render(build_command(False), duration, cwd=clips_dir)

    if not output.exists() or output.stat().st_size < 1000:
        raise MediaError("De clip is gerenderd maar het bestand is leeg. Controleer de FFmpeg-log.")

    info = probe(output)
    if info["width"] != OUTPUT_WIDTH or info["height"] != OUTPUT_HEIGHT:
        raise MediaError(
            f"Onverwachte exportafmeting {info['width']}x{info['height']} in plaats van 1080x1920."
        )

    frame_time = start + min(1.0, max(0.2, duration / 3))
    thumb_filters = (
        f"crop={crop['width']}:{crop['height']}:{crop['x']}:{crop['y']},"
        f"scale={OUTPUT_WIDTH // 2}:{OUTPUT_HEIGHT // 2}"
    )
    run(
        [
            ffmpeg(),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{frame_time:.3f}",
            "-i",
            str(source_path),
            "-frames:v",
            "1",
            "-vf",
            thumb_filters,
            "-q:v",
            "3",
            str(thumb),
        ],
        timeout=120,
        label="Thumbnail maken",
        env=media_env(),
    )

    return {
        "file_path": str(output),
        "thumb_path": str(thumb) if thumb.exists() else None,
        "srt_path": str(srt_path) if cues else None,
        "captions_burned": captions_burned,
        "subtitle_count": len(cues),
        "cues": cues,
        "warning": None if captions_burned or not caption_requested else (
            "Ondertitels konden niet in het beeld worden gebrand (geen lettertype gevonden). "
            "De SRT is wel opgeslagen."
        ),
        "rendered_duration": info["duration"],
    }


def thumbnail_for_source(source_path: Path, project_dir: Path, width: int, height: int) -> str | None:
    target = project_dir / "source.jpg"
    duration = 0.0
    try:
        duration = probe(source_path)["duration"]
    except MediaError:
        pass
    at = min(max(1.0, duration * 0.1), max(1.0, duration - 0.5)) if duration else 0.0
    crop = _crop_box(width, height, "center", True)
    command = [
        ffmpeg(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{at:.3f}",
        "-i",
        str(source_path),
        "-frames:v",
        "1",
        "-vf",
        f"crop={crop['width']}:{crop['height']}:{crop['x']}:{crop['y']},"
        f"scale={OUTPUT_WIDTH // 2}:{OUTPUT_HEIGHT // 2}",
        "-q:v",
        "4",
        str(target),
    ]
    try:
        run(command, timeout=120, label="Bronthumbnail maken", env=media_env())
    except MediaError:
        return None
    return str(target) if target.exists() else None


def _run_render(command: list[str], duration: float, cwd: Path) -> None:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=max(180.0, duration * 6 + 90),
            cwd=str(cwd),
            env=media_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Het renderen duurde te lang en is gestopt.") from exc
    if result.returncode != 0:
        tail = " | ".join((result.stderr or "").strip().splitlines()[-6:])
        raise MediaError(f"Renderen mislukt: {tail}")


def escape_filter_path(path: str) -> str:
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _clamp_cues(cues: list[dict[str, Any]], duration: float) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for cue in cues:
        try:
            start = max(0.0, float(cue.get("start") or 0))
            end = min(duration, float(cue.get("end") or 0))
        except (TypeError, ValueError):
            continue
        text = str(cue.get("text") or "").strip()
        if not text or end <= start:
            continue
        cleaned.append({"start": round(start, 3), "end": round(end, 3), "text": text[:200]})
    cleaned.sort(key=lambda item: item["start"])
    return cleaned


def _crop_box(width: int, height: int, mode: str, smart: bool) -> dict[str, int]:
    if width <= 0 or height <= 0:
        width, height = 1920, 1080
    target_ratio = OUTPUT_WIDTH / OUTPUT_HEIGHT  # 9:16
    if width / height > target_ratio:
        crop_height = height
        crop_width = int(round(height * target_ratio))
    else:
        crop_width = width
        crop_height = int(round(width / target_ratio))
    crop_width = max(2, min(width, crop_width) // 2 * 2)
    crop_height = max(2, min(height, crop_height) // 2 * 2)
    if mode == "left":
        x = 0
    elif mode == "right":
        x = width - crop_width
    else:
        x = max(0, (width - crop_width) // 2)
    y = max(0, (height - crop_height) // 2)
    if not smart and mode == "center":
        y = max(0, int((height - crop_height) * 0.4))
    return {"width": crop_width, "height": crop_height, "x": x, "y": y}
