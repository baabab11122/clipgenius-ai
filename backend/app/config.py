from __future__ import annotations

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration. All values can be overridden with env vars."""

    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", BASE_DIR / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ClipGenius AI"
    storage_dir: Path = BASE_DIR / "backend" / "storage"
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    fonts_dir: Path = BASE_DIR / "assets" / "fonts"

    # AI providers (all optional; without a key the app runs in heuristic mode).
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    transcription_model: str = "whisper-1"

    # Limits and processing behaviour.
    max_source_seconds: int = 3 * 60 * 60
    max_upload_mb: int = 2048
    max_concurrent_jobs: int = 2
    transcription_chunk_seconds: int = 900
    retention_hours: int = 72
    default_clip_count: int = 10
    ytdlp_cookies_file: str | None = None
    allowed_origins: str = "*"

    # Optionele toegangsbeveiliging voor een publiek gehoste studio.
    access_user: str = "clipgenius"
    access_password: str | None = None

    # Lokale modus zonder Node: de vooraf gebouwde studio uit frontend/out.
    serve_static: bool = False
    static_dir: Path = BASE_DIR / "frontend" / "out"

    @field_validator("storage_dir", "fonts_dir", "static_dir", mode="after")
    @classmethod
    def _resolve_against_project(cls, value: Path) -> Path:
        """Maak relatieve paden uit .env onafhankelijk van de startmap."""
        return value if value.is_absolute() else (BASE_DIR / value).resolve()

    @property
    def db_file(self) -> Path:
        return self.storage_dir / "clipgenius.db"

    @property
    def media_root(self) -> Path:
        return self.storage_dir / "media"

    @property
    def fonts_conf(self) -> Path:
        return self.storage_dir / "fonts.conf"

    @property
    def ai_ready(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def cors_origins(self) -> list[str]:
        return [part.strip() for part in self.allowed_origins.split(",") if part.strip()]


settings = Settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
settings.media_root.mkdir(parents=True, exist_ok=True)
