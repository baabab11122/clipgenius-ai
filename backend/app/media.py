"""FFmpeg/FFprobe helpers and real media analysis primitives."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from .config import settings


class MediaError(RuntimeError):
    """A media tool failed or a file cannot be processed."""


class ToolMissing(MediaError):
    """ffmpeg or ffprobe is not installed."""


@lru_cache(maxsize=4)
def _resolve_tool(name: str, configured: str) -> str:
    candidate = shutil.which(configured)
    if candidate is None and Path(configured).is_file():
        candidate = str(Path(configured).resolve())
    if candidate is None:
        raise ToolMissing(
            f"{name} is niet gevonden ({configured!r}). Installeer FFmpeg en zet "
            f"{name.upper()}_BIN in je .env of in je PATH."
        )
    return candidate


def ffmpeg() -> str:
    return _resolve_tool("ffmpeg", settings.ffmpeg_bin)


def ffprobe() -> str:
    return _resolve_tool("ffprobe", settings.ffprobe_bin)


def tools_status() -> dict[str, Any]:
    status: dict[str, Any] = {"ffmpeg": False, "ffprobe": False, "path": None, "error": None}
    try:
        status["ffmpeg"] = True
        status["path"] = ffmpeg()
        status["ffprobe"] = bool(ffprobe())
    except MediaError as exc:
        status["error"] = str(exc)
    return status


def ensure_fontconfig() -> bool:
    """Write a minimal fontconfig file for libass. Returns True if fonts exist."""
    fonts = [
        path
        for path in settings.fonts_dir.glob("*")
        if path.suffix.lower() in {".ttf", ".otf", ".ttc"}
    ] if settings.fonts_dir.exists() else []
    settings.fonts_conf.write_text(
        "<?xml version=\"1.0\"?>\n"
        "<!DOCTYPE fontconfig SYSTEM \"fonts.dtd\">\n"
        "<fontconfig>\n"
        f"  <dir>{settings.fonts_dir}</dir>\n"
        f"  <cachedir>{settings.storage_dir / 'font-cache'}</cachedir>\n"
        "  <match target=\"pattern\">\n"
        "    <edit name=\"family\" mode=\"assign\" binding=\"strong\"><string>DejaVu Sans</string></edit>\n"
        "  </match>\n"
        "</fontconfig>\n",
        encoding="utf-8",
    )
    return bool(fonts)


def media_env() -> dict[str, str]:
    env = os.environ.copy()
    ensure_fontconfig()
    env["FONTCONFIG_FILE"] = str(settings.fonts_conf)
    env.setdefault("AV_LOG_FORCE_NOCOLOR", "1")
    return env


def run(
    cmd: list[str],
    *,
    timeout: float = 120,
    cwd: str | Path | None = None,
    label: str = "ffmpeg",
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            cwd=str(cwd) if cwd else None,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"{label} duurde te lang en is gestopt.") from exc
    except FileNotFoundError as exc:
        raise ToolMissing(f"{label} is niet gevonden. Installeer FFmpeg.") from exc
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip().splitlines()[-6:]
        raise MediaError(f"{label} mislukt: " + " | ".join(tail))
    return result


def probe(path: str | Path) -> dict[str, Any]:
    result = run(
        [
            ffprobe(),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=120,
        label="ffprobe",
    )
    try:
        data = json.loads(result.stdout or "{}")
    except ValueError as exc:
        raise MediaError("Kon de videometadata niet lezen.") from exc
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}
    duration = _to_float(fmt.get("duration"))
    if duration <= 0 and video:
        duration = _to_float(video.get("duration"))
    width = int(video.get("width") or 0) if video else 0
    height = int(video.get("height") or 0) if video else 0
    return {
        "duration": round(duration, 3),
        "width": width,
        "height": height,
        "has_audio": audio is not None,
        "has_video": video is not None,
        "size": int(_to_float(fmt.get("size"))),
        "format_name": fmt.get("format_name") or "",
        "codec": (video or {}).get("codec_name") or "",
    }


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


SILENCE_RE = re.compile(r"silence_(start|end):\s*(-?\d+(?:\.\d+)?)")
SCENE_RE = re.compile(r"pts_time:(\d+(?:\.\d+)?)")


def detect_silences(
    path: str | Path,
    duration: float,
    *,
    noise_db: float = -30.0,
    min_silence: float = 0.45,
) -> list[tuple[float, float]]:
    """Return silence intervals (start, end) detected by ffmpeg."""
    cmd = [
        ffmpeg(),
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "info",
        "-i",
        str(path),
        "-vn",
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=max(180.0, duration * 1.5 + 60),
        env=media_env(),
    )
    if result.returncode != 0:
        raise MediaError("Silencedetectie mislukt: " + _tail(result.stderr))
    intervals: list[tuple[float, float]] = []
    open_start: float | None = None
    for match in SILENCE_RE.finditer(result.stderr):
        kind, raw = match.group(1), float(match.group(2))
        if kind == "start":
            open_start = max(0.0, raw)
        elif open_start is not None:
            intervals.append((open_start, max(open_start, raw)))
            open_start = None
    if open_start is not None and duration > open_start:
        intervals.append((open_start, duration))
    return intervals


def energy_windows(path: str | Path, duration: float, step: float = 0.5) -> np.ndarray:
    """Decode mono PCM with FFmpeg and return RMS loudness (dBFS) per `step` window."""
    expected = max(1, int(math.ceil(duration / step)))
    cmd = [
        ffmpeg(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "s16le",
        "-",
    ]
    samples_per_window = int(16000 * step)
    levels: list[float] = []
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=media_env(),
    )
    try:
        assert proc.stdout is not None
        while True:
            data = proc.stdout.read(samples_per_window * 2)
            if not data:
                break
            samples = np.frombuffer(data, dtype=np.int16)
            if samples.size == 0:
                continue
            rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
            db = 20.0 * math.log10(max(rms, 1.0) / 32768.0)
            levels.append(max(-90.0, min(0.0, db)))
    finally:
        proc.stdout.close() if proc.stdout else None
        proc.wait()
    if proc.returncode not in (0, None) and not levels:
        raise MediaError("Audio-analyse mislukt. Controleer of FFmpeg dit audiospoor kan decoderen.")
    if not levels:
        raise MediaError("Geen audiospoor gevonden om te analyseren.")
    if len(levels) < expected:
        levels.extend([-90.0] * (expected - len(levels)))
    return np.asarray(levels[:expected], dtype=np.float32)


def detect_scene_changes(path: str | Path, duration: float, *, max_duration: float = 1800.0) -> list[float]:
    """Detect visual cuts/motion peaks. Skipped for very long sources to bound runtime."""
    if duration <= 0 or duration > max_duration:
        return []
    cmd = [
        ffmpeg(),
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "info",
        "-i",
        str(path),
        "-an",
        "-vf",
        "fps=2,select='gt(scene,0.32)',metadata=print",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=max(120.0, duration * 1.2 + 60),
            env=media_env(),
        )
    except MediaError:
        return []
    if result.returncode != 0:
        return []
    return [float(m.group(1)) for m in SCENE_RE.finditer(result.stderr)]


def extract_audio(
    path: str | Path,
    dest: str | Path,
    *,
    start: float = 0.0,
    length: float | None = None,
    bitrate: str = "48k",
) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg(), "-y", "-hide_banner", "-loglevel", "error"]
    if start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if length is not None:
        cmd += ["-t", f"{length:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", bitrate, str(dest)]
    run(cmd, timeout=max(180.0, (length or 60) * 2), label="Audio extraheren")
    if not dest.exists() or dest.stat().st_size == 0:
        raise MediaError("Audio extraheren leverde geen bruikbaar audiobestand op.")
    return dest


def _tail(text: str, lines: int = 5) -> str:
    return " | ".join((text or "").strip().splitlines()[-lines:])
