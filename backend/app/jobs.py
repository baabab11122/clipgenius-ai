"""In-process background job runner (thread pool)."""

from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable

from .config import settings
from .db import SessionLocal
from .models import Clip, Project
from .pipeline import rerender_clip, run_project

_executor = ThreadPoolExecutor(
    max_workers=max(1, int(settings.max_concurrent_jobs)),
    thread_name_prefix="clipgenius",
)
_lock = threading.Lock()
_active: dict[str, Future] = {}


def _submit(key: str, function: Callable[..., None], *args: object) -> bool:
    with _lock:
        existing = _active.get(key)
        if existing is not None and not existing.done():
            return False
        _active[key] = _executor.submit(function, *args)
        return True


def start_project(project_id: str) -> bool:
    return _submit(f"project:{project_id}", run_project, project_id)


def start_clip_render(clip_id: str) -> bool:
    return _submit(f"clip:{clip_id}", rerender_clip, clip_id)


def is_running(key: str) -> bool:
    with _lock:
        future = _active.get(key)
        return future is not None and not future.done()


def reset_project(project_id: str) -> None:
    """Put a project back into the queue before starting a new job."""
    with SessionLocal() as db:
        project = db.get(Project, project_id)
        if project is None:
            return
        project.status = "queued"
        project.progress = 0
        project.stage = "In wachtrij"
        project.error = None
        db.commit()


def reset_clip(clip_id: str) -> None:
    with SessionLocal() as db:
        clip = db.get(Clip, clip_id)
        if clip is None:
            return
        clip.status = "pending"
        clip.error = None
        db.commit()


def shutdown() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)
