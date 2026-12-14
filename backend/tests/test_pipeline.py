from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from app.media import ffmpeg, media_env
from app.models import Clip, Project
from app.services.analyze import analyze_moments
from app.services.render import render_clip
from app.services.subtitles import build_ass, build_srt, prepare_cues


def make_source(path: Path, duration: float = 10.0, size: str = "1280x720") -> Path:
    """Create a real H.264/AAC test video with a silent gap in the middle."""
    command = [
        ffmpeg(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size={size}:rate=30:duration={duration}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=300:duration={duration}",
        "-filter_complex",
        "[1:a]volume=enable='between(t,4,6)':volume=0[a]",
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-shortest",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        str(path),
    ]
    subprocess.run(command, check=True, capture_output=True, env=media_env(), timeout=120)
    assert path.exists() and path.stat().st_size > 1000
    return path


def test_prepare_cues_and_caption_documents() -> None:
    global_cues = [
        {
            "start": 9.0,
            "end": 15.0,
            "text": "Dit is een test met een belangrijk woord",
            "words": [
                {"start": 9.2, "end": 9.6, "word": "Dit"},
                {"start": 9.6, "end": 9.9, "word": "is"},
                {"start": 9.9, "end": 10.2, "word": "een"},
                {"start": 10.2, "end": 10.6, "word": "test"},
                {"start": 10.6, "end": 11.0, "word": "met"},
                {"start": 11.0, "end": 11.3, "word": "een"},
                {"start": 11.3, "end": 12.0, "word": "belangrijk"},
                {"start": 12.0, "end": 12.5, "word": "woord"},
            ],
        }
    ]
    cues = prepare_cues(global_cues, 9.0, 15.0)
    assert cues, "Er moeten ondertitels binnen de clip vallen"
    assert cues[0]["start"] >= 0
    assert cues[0]["end"] <= 6.0
    ass = build_ass(cues, "bold", "#8B5CF6")
    assert "Dialogue:" in ass
    assert "&HF65C8B&" in ass
    assert "PlayResY: 1920" in ass
    srt = build_srt(cues)
    assert "-->" in srt and "Dit" in srt


def test_analyze_finds_scored_moments(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source.mp4", duration=14.0)
    moments, mode, warning = analyze_moments(
        str(source),
        14.0,
        [],
        5,
        has_audio=True,
    )
    assert moments, "Er moeten momenten worden gevonden"
    assert mode == "heuristic"
    assert len(moments) <= 5
    for moment in moments:
        assert 0 <= moment["score"] <= 100
        assert moment["end"] > moment["start"]
        assert moment["end"] - moment["start"] <= 49
    ordered = sorted(moments, key=lambda item: item["start"])
    for first, second in zip(ordered, ordered[1:]):
        assert first["end"] <= second["start"] + 0.01


def test_render_vertical_clip(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source.mp4", duration=10.0)
    project = Project(
        id="testproject",
        width=1280,
        height=720,
        has_audio=True,
        normalize_audio=True,
        denoise=False,
        smart_crop=True,
        accent_color="#8B5CF6",
        duration=10.0,
    )
    clip = Clip(
        id="testclip12345678",
        project_id=project.id,
        rank=1,
        start=2.0,
        end=6.0,
        caption_style="bold",
        crop_mode="center",
    )
    clip.cues = json.dumps(
        [
            {"start": 0.2, "end": 2.0, "text": "Dit is een test met een belangrijk woord"},
            {"start": 2.2, "end": 3.4, "text": "En dit is de tweede regel"},
        ]
    )

    result = render_clip(project, clip, source, tmp_path)

    output = Path(result["file_path"])
    assert output.exists() and output.stat().st_size > 5000
    assert result["captions_burned"] is True
    assert Path(result["srt_path"]).exists()
    assert result["rendered_duration"] <= 4.5

    probe = subprocess.run(
        [
            str(Path(ffmpeg()).with_name("ffprobe")),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_streams",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=media_env(),
    )
    data = json.loads(probe.stdout)
    video = next(stream for stream in data["streams"] if stream["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)


def test_basic_auth_gate(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.main import app

    monkeypatch.setattr(settings, "access_user", "clipgenius")
    monkeypatch.setattr(settings, "access_password", "geheim")
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/projects").status_code == 401
        bad = client.get("/api/projects", auth=("clipgenius", "fout"))
        assert bad.status_code == 401
        good = client.get("/api/projects", auth=("clipgenius", "geheim"))
        assert good.status_code == 200


def test_api_end_to_end(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    source = make_source(tmp_path / "upload.mp4", duration=10.0, size="640x360")
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        config = client.get("/api/config").json()
        assert config["ai"]["ready"] is False
        assert config["media"]["ffmpeg"] is True

        with source.open("rb") as handle:
            response = client.post(
                "/api/projects/upload",
                files={"file": ("upload.mp4", handle, "video/mp4")},
                data={
                    "target_clips": "5",
                    "edit_style": "creator",
                    "caption_style": "bold",
                    "language": "auto",
                    "normalize_audio": "true",
                    "denoise": "false",
                    "smart_crop": "true",
                },
            )
        assert response.status_code == 201, response.text
        project_id = response.json()["id"]

        payload = {}
        status = None
        for _ in range(180):
            payload = client.get(f"/api/projects/{project_id}").json()
            status = payload["status"]
            if status in {"completed", "failed"}:
                break
            time.sleep(1)
        assert status == "completed", payload

        clips = client.get(f"/api/projects/{project_id}/clips").json()
        ready = [clip for clip in clips if clip["status"] == "ready"]
        assert ready, clips
        assert payload["clip_count"] == len(clips)
        assert payload["ready_count"] == len(ready)

        first = ready[0]
        video = client.get(f"/api/clips/{first['id']}/download")
        assert video.status_code == 200
        assert video.headers["content-type"].startswith("video/mp4")
        assert len(video.content) > 5000

        # Without OPENAI_API_KEY there is geen transcript, dus ook geen ondertitels.
        subtitles = client.get(f"/api/clips/{first['id']}/subtitles")
        assert subtitles.status_code == 404
        assert "ondertitel" in subtitles.json()["detail"].lower()

        archive = client.get(f"/api/projects/{project_id}/download")
        assert archive.status_code == 200
        assert archive.content[:2] == b"PK"

        usage = client.get("/api/usage").json()
        assert usage["clips_ready"] >= 1
        assert usage["projects_completed"] >= 1
