"""ClipGenius AI — FastAPI application."""

from __future__ import annotations

import base64
import secrets
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from .api import router
from .config import settings
from .db import init_db
from .media import ensure_fontconfig
from .pipeline import cleanup_expired


def _cleanup() -> None:
    try:
        cleanup_expired()
    except Exception:  # noqa: BLE001 - cleanup is best effort
        pass


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """Optionele wachtwoordpoort voor een publiek gehoste studio."""

    OPEN_PATHS = {"/api/health", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        password = settings.access_password
        if not password or request.url.path in self.OPEN_PATHS:
            return await call_next(request)
        header = request.headers.get("authorization", "")
        if header.lower().startswith("basic "):
            try:
                decoded = base64.b64decode(header[6:]).decode("utf-8")
                user, _, provided = decoded.partition(":")
                if secrets.compare_digest(user, settings.access_user) and secrets.compare_digest(
                    provided, password
                ):
                    return await call_next(request)
            except (ValueError, UnicodeDecodeError):
                pass
        return Response(
            "Toegang vereist. Log in met de gebruikersnaam en het wachtwoord.",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="ClipGenius AI", charset="UTF-8"'},
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    ensure_fontconfig()
    threading.Thread(target=_cleanup, daemon=True).start()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI clipping studio: detecteer, monteer en exporteer verticale shorts.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(BasicAuthMiddleware)

app.include_router(router)
settings.media_root.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(settings.media_root)), name="media")

static_index = settings.static_dir / "index.html"
if settings.serve_static and static_index.is_file():
    # Alles op één poort: de gebouwde studio en de API. Geen Node nodig.
    app.mount("/", StaticFiles(directory=str(settings.static_dir), html=True), name="studio")
else:

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "name": settings.app_name,
            "status": "ok",
            "api": "/api/health",
            "docs": "/docs",
        }
