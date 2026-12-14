from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

STATIC_CANDIDATES = [
    Path("/tmp/media/ffmpeg-7.0.2-amd64-static"),
    Path("/tmp/media"),
]


def _find_ffmpeg() -> tuple[str, str] | None:
    configured = os.environ.get("FFMPEG_BIN")
    if configured and Path(configured).is_file():
        probe = os.environ.get("FFPROBE_BIN") or str(Path(configured).with_name("ffprobe"))
        if Path(probe).is_file():
            return configured, probe
    on_path = shutil.which("ffmpeg")
    probe_on_path = shutil.which("ffprobe")
    if on_path and probe_on_path:
        return on_path, probe_on_path
    for base in STATIC_CANDIDATES:
        ffmpeg = base / "ffmpeg"
        probe = base / "ffprobe"
        if ffmpeg.is_file() and probe.is_file():
            return str(ffmpeg), str(probe)
    return None


found = _find_ffmpeg()
if found is None:
    pytest.exit(
        "FFmpeg ontbreekt. Installeer FFmpeg of voer scripts/install-ffmpeg.sh uit.",
        returncode=2,
    )

os.environ["FFMPEG_BIN"], os.environ["FFPROBE_BIN"] = found
os.environ.pop("OPENAI_API_KEY", None)

TEST_STORAGE = Path("/tmp/clipgenius-tests/storage")
if TEST_STORAGE.exists():
    shutil.rmtree(TEST_STORAGE, ignore_errors=True)
TEST_STORAGE.mkdir(parents=True, exist_ok=True)
os.environ["STORAGE_DIR"] = str(TEST_STORAGE)
os.environ["RETENTION_HOURS"] = "72"
