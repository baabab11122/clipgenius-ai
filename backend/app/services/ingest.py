"""Source ingestion: validate links and download real video with yt-dlp."""

from __future__ import annotations

import ipaddress
import socket
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from ..config import settings
from ..media import ffmpeg

ProgressCb = Callable[[float], None]

VIDEO_SUFFIXES = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi"}


class IngestError(RuntimeError):
    pass


def validate_url(url: str) -> str:
    """Reject non-HTTP links and links pointing at local/private addresses."""
    url = (url or "").strip()
    if not url:
        raise IngestError("Plak eerst een videolink.")
    if len(url) > 2048:
        raise IngestError("Deze link is te lang.")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise IngestError("Alleen http(s)-links naar een publieke video worden ondersteund.")
    host = parsed.hostname
    if host in {"localhost", "localhost.localdomain"}:
        raise IngestError("Lokale adressen zijn niet toegestaan.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise IngestError(f"De host {host} kon niet worden gevonden.") from exc
    for info in infos:
        raw_ip = info[4][0]
        try:
            ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise IngestError("Deze link wijst naar een lokaal of privéadres en kan niet worden verwerkt.")
    return url


def pick_downloaded(project_dir: Path) -> Path | None:
    candidates = [
        path
        for path in project_dir.glob("source.*")
        if path.suffix.lower() in VIDEO_SUFFIXES and path.stat().st_size > 0
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_size)


def download_source(url: str, project_dir: Path, on_progress: ProgressCb) -> tuple[Path, str]:
    """Download the source with yt-dlp. Returns (path, title)."""
    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
    except ImportError as exc:  # pragma: no cover - dependency is required
        raise IngestError("yt-dlp is niet geïnstalleerd. Voer pip install -r backend/requirements.txt uit.") from exc

    project_dir.mkdir(parents=True, exist_ok=True)

    def hook(payload: dict) -> None:
        if payload.get("status") == "downloading":
            total = payload.get("total_bytes") or payload.get("total_bytes_estimate") or 0
            downloaded = payload.get("downloaded_bytes") or 0
            if total:
                on_progress(min(0.9, 0.04 + 0.9 * downloaded / total))
        elif payload.get("status") == "finished":
            on_progress(0.94)

    options: dict = {
        "outtmpl": str(project_dir / "source.%(ext)s"),
        "format": (
            "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/"
            "bv*[height<=1080]+ba/b[height<=1080]/b"
        ),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 30,
        "concurrent_fragment_downloads": 4,
        "progress_hooks": [hook],
        "noprogress": True,
    }
    ffmpeg_path = Path(ffmpeg())
    if ffmpeg_path.parent.exists():
        options["ffmpeg_location"] = str(ffmpeg_path.parent)
    if settings.ytdlp_cookies_file:
        options["cookiefile"] = settings.ytdlp_cookies_file

    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True) or {}
    except DownloadError as exc:
        raise IngestError(_friendly_error(str(exc))) from exc
    except Exception as exc:  # noqa: BLE001 - surfaced to the user
        raise IngestError(f"Video ophalen mislukt: {exc}") from exc

    path = pick_downloaded(project_dir)
    if path is None:
        raise IngestError(
            "De download is afgerond maar er is geen videobestand gevonden. "
            "Controleer of de link naar een publieke video wijst."
        )
    title = (info.get("title") or path.stem).strip()[:300]
    on_progress(0.98)
    return path, title


def _friendly_error(message: str) -> str:
    text = message.replace("ERROR: ", "").strip()
    lower = text.lower()
    if "sign in" in lower or "bot" in lower or "cookies" in lower:
        return (
            "De bron vraagt om een login of blokkeert geautomatiseerde downloads vanaf "
            "deze server. Gebruik een bron die je mag verwerken, upload het videobestand "
            "in de app, of configureer YTDLP_COOKIES_FILE met cookies uit je eigen "
            "browsersessie (zie README). "
            f"Details: {text[:400]}"
        )
    if "unsupported url" in lower:
        return "Deze link wordt niet ondersteund. Gebruik een directe video-URL of een ondersteunde videobron."
    return f"Video ophalen mislukt: {text[:500]}"
