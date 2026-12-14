"""Speech-to-text via the OpenAI audio API (chunked for long videos)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import httpx

from ..config import settings
from ..media import MediaError, extract_audio


class TranscriptionError(RuntimeError):
    pass


ProgressCb = Callable[[float], None]


def transcribe(
    source_path: Path,
    duration: float,
    *,
    language: str = "auto",
    on_progress: ProgressCb | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Return (sentence cues with word timings, detected language)."""
    if not settings.ai_ready:
        raise TranscriptionError("OPENAI_API_KEY ontbreekt; transcriptie is uitgeschakeld.")
    if duration <= 0:
        raise TranscriptionError("De videoduur is onbekend; transcriptie kan niet starten.")

    work_dir = source_path.parent / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    chunk_seconds = max(60, settings.transcription_chunk_seconds)
    offset = 0.0
    cues: list[dict[str, Any]] = []
    detected_language: str | None = None
    chunk_index = 0
    total_chunks = max(1, int((duration + chunk_seconds - 1) // chunk_seconds))

    while offset < duration - 0.2:
        chunk_index += 1
        length = min(chunk_seconds, duration - offset)
        audio_path = work_dir / f"audio_{chunk_index}.mp3"
        try:
            extract_audio(source_path, audio_path, start=offset, length=length)
        except MediaError as exc:
            raise TranscriptionError(
                "Audio voor transcriptie kon niet worden gemaakt. "
                f"Controleer het audiospoor: {exc}"
            ) from exc
        try:
            payload = _request_transcription(audio_path, language)
        finally:
            audio_path.unlink(missing_ok=True)

        if detected_language is None:
            value = payload.get("language")
            if isinstance(value, str) and value.strip():
                detected_language = value.strip().lower()[:10]

        for segment in payload.get("segments") or []:
            if not isinstance(segment, dict):
                continue
            try:
                start = float(segment.get("start")) + offset
                end = float(segment.get("end")) + offset
            except (TypeError, ValueError):
                continue
            text = str(segment.get("text") or "").strip()
            if not text:
                continue
            words: list[dict[str, Any]] = []
            for word in segment.get("words") or []:
                if not isinstance(word, dict):
                    continue
                try:
                    word_start = float(word.get("start")) + offset
                    word_end = float(word.get("end")) + offset
                except (TypeError, ValueError):
                    continue
                raw = str(word.get("word") or word.get("text") or "").strip()
                if raw:
                    words.append({"start": round(word_start, 3), "end": round(word_end, 3), "word": raw})
            cues.append(
                {
                    "start": round(start, 3),
                    "end": round(max(end, start + 0.2), 3),
                    "text": text,
                    "words": words,
                }
            )
        offset += length
        if on_progress:
            on_progress(min(0.99, chunk_index / total_chunks))

    if not cues:
        raise TranscriptionError("De transcriptie bevatte geen herkenbare spraak.")
    cues.sort(key=lambda item: item["start"])
    return cues, detected_language


def _request_transcription(audio_path: Path, language: str) -> dict[str, Any]:
    url = f"{settings.openai_base_url.rstrip('/')}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    # Try word-level timestamps first; some accounts/models only accept segments.
    for include_words in (True, False):
        data: list[tuple[str, str]] = [
            ("model", settings.transcription_model),
            ("response_format", "verbose_json"),
            ("timestamp_granularities[]", "segment"),
        ]
        if include_words:
            data.append(("timestamp_granularities[]", "word"))
        if language and language != "auto":
            data.append(("language", language))
        with audio_path.open("rb") as handle:
            files = {"file": (audio_path.name, handle, "audio/mpeg")}
            try:
                response = httpx.post(
                    url,
                    headers=headers,
                    data=data,
                    files=files,
                    timeout=600.0,
                )
            except httpx.HTTPError as exc:
                raise TranscriptionError(f"Transcriptiedienst niet bereikbaar: {exc}") from exc
        if response.status_code < 400:
            try:
                payload = response.json()
            except ValueError as exc:
                raise TranscriptionError("Transcriptiedienst gaf geen geldige JSON terug.") from exc
            if not isinstance(payload, dict):
                raise TranscriptionError("Transcriptiedienst gaf een onverwacht antwoord.")
            return payload
        if include_words and response.status_code == 400:
            continue
        detail = response.text[:500].strip()
        hint = ""
        if response.status_code in {401, 403}:
            hint = " Controleer OPENAI_API_KEY."
        elif response.status_code == 429:
            hint = " Probeer het later opnieuw of controleer je tegoed."
        raise TranscriptionError(
            f"Transcriptie mislukt (status {response.status_code}).{hint} {detail}"
        )
    raise TranscriptionError("Transcriptie mislukt.")
