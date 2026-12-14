"""Moment detection: real audio energy, silence and visual-cut analysis."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from ..media import detect_scene_changes, detect_silences, energy_windows
from .ai import AIError, ai_ready, rank_candidates

STEP = 0.5
IDEAL_DURATION = 30.0
MIN_WINDOW = 12.0
MAX_WINDOW = 48.0

ENGAGEMENT_WORDS = {
    "wow", "whoa", "omg", "insane", "crazy", "unbelievable", "shocking", "secret",
    "exposed", "never", "always", "best", "worst", "love", "hate", "money", "rich",
    "free", "huge", "biggest", "fastest", "record", "viral", "actually", "seriously",
    "stop", "wait", "look", "watch", "holy", "damn", "problem", "mistake", "wrong",
    "gek", "bizar", "ongelofelijk", "nooit", "altijd", "beste", "slechtste", "geld",
    "gratis", "geheim", "belachelijk", "gestoord", "wacht", "kijk", "stop", "fout",
    "miljoen", "record", "viraal", "serieus", "eerlijk", "probleem", "fout",
}

FILLER_STARTS = {
    "so", "and", "but", "um", "uh", "okay", "ok", "yeah", "dus", "en", "maar",
    "eh", "euh", "nou", "oke", "ja", "hmm", "wel",
}

StageCb = Callable[[str], None]


@dataclass
class Candidate:
    start: float
    end: float
    text: str = ""
    score: float = 0.0
    reason: str = ""
    features: dict[str, float] = field(default_factory=dict)


def analyze_moments(
    source_path: str,
    duration: float,
    transcript_cues: list[dict[str, Any]],
    target_count: int,
    *,
    has_audio: bool,
    on_stage: StageCb | None = None,
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Return (clip candidates, mode, warning)."""
    target = max(5, min(20, int(target_count or 10)))
    warnings: list[str] = []
    if on_stage:
        on_stage("Audio analyseren")

    energy = np.zeros(0, dtype=np.float32)
    silences: list[tuple[float, float]] = []
    if has_audio:
        try:
            silences = detect_silences(source_path, duration)
            energy = energy_windows(source_path, duration, STEP)
        except Exception as exc:  # noqa: BLE001 - fall back to transcript/visual
            warnings.append(f"Audio-analyse beperkt: {exc}")

    scenes = detect_scene_changes(source_path, duration)

    if transcript_cues:
        windows = _windows_from_cues(transcript_cues, duration)
    elif energy.size:
        windows = _windows_from_energy(silences, energy, duration)
    else:
        windows = _windows_from_scenes(scenes, duration)
        if has_audio:
            warnings.append("Geen bruikbare audio-analyse; momenten zijn op beeldwisselingen gebaseerd.")
    if not windows:
        windows = _fallback_windows(duration)
        warnings.append("Geen duidelijke spraak of montage gevonden; gelijkmatige fragmenten gebruikt.")

    global_peak = float(np.percentile(energy, 95)) if energy.size else -30.0
    candidates: list[Candidate] = []
    for start, end in windows:
        start = max(0.0, min(start, duration - 1.0))
        end = max(start + 1.0, min(end, duration))
        if end - start < 6.0:
            continue
        text = _text_between(transcript_cues, start, end)
        features = _features(start, end, energy, silences, scenes, global_peak, text)
        score = _score(features, bool(transcript_cues))
        reason, text_notes = _reason(features, text, bool(energy.size))
        candidates.append(
            Candidate(
                start=round(start, 2),
                end=round(end, 2),
                text=text,
                score=round(score, 1),
                reason=reason,
                features=features,
            )
        )

    if not candidates:
        raise RuntimeError("Er konden geen bruikbare momenten worden gevonden in deze video.")

    mode = "heuristic"
    if ai_ready() and transcript_cues:
        if on_stage:
            on_stage("AI beoordeelt de beste momenten")
        candidates.sort(key=lambda item: item.score, reverse=True)
        shortlist = candidates[:24]
        payload = [
            {
                "index": index,
                "start": item.start,
                "end": item.end,
                "text": item.text,
            }
            for index, item in enumerate(shortlist)
        ]
        try:
            ranked = rank_candidates(payload, _language_label(transcript_cues))
            for index, item in enumerate(shortlist):
                returned = ranked.get(index)
                if not returned:
                    continue
                item.score = round(0.7 * returned["score"] + 0.3 * item.score, 1)
                if returned.get("reason"):
                    item.reason = returned["reason"]
            mode = "ai"
        except AIError as exc:
            warnings.append(f"AI-ranking niet beschikbaar: {exc}")
    elif not transcript_cues and not ai_ready():
        warnings.append(
            "AI uitgeschakeld: stel OPENAI_API_KEY in voor transcriptie, AI-ranking en metadata."
        )
    elif not transcript_cues:
        warnings.append("Geen transcript: ranking en ondertitels zijn op audio/beeld gebaseerd.")

    selected = _select(candidates, target)
    selected.sort(key=lambda item: item.start)
    result = [
        {
            "start": item.start,
            "end": item.end,
            "score": item.score,
            "reason": item.reason,
            "text": item.text,
        }
        for item in selected
    ]
    warning = " ".join(warnings) if warnings else None
    return result, mode, warning


def _windows_from_cues(cues: list[dict[str, Any]], duration: float) -> list[tuple[float, float]]:
    cues = sorted(
        (cue for cue in cues if _cue_ok(cue)),
        key=lambda cue: float(cue.get("start") or 0),
    )
    windows: list[tuple[float, float]] = []
    current: list[float] | None = None
    for cue in cues:
        start = float(cue["start"])
        end = float(cue["end"])
        if current is None:
            current = [start, end]
            continue
        gap = start - current[1]
        length = current[1] - current[0]
        if length >= MAX_WINDOW or (length >= 24 and gap > 1.0):
            windows.append((current[0], current[1]))
            current = [start, end]
        elif length >= 20 and gap > 1.6:
            windows.append((current[0], current[1]))
            current = [start, end]
        else:
            current[1] = max(current[1], end)
    if current:
        windows.append((current[0], current[1]))

    fixed: list[tuple[float, float]] = []
    for start, end in windows:
        if end - start < MIN_WINDOW:
            end = min(duration, start + 16.0)
        if end - start > MAX_WINDOW:
            end = start + MAX_WINDOW
        fixed.append((max(0.0, start), min(duration, end)))
    return fixed


def _windows_from_energy(
    silences: list[tuple[float, float]],
    energy: np.ndarray,
    duration: float,
) -> list[tuple[float, float]]:
    active = _active_intervals(silences, duration)
    windows: list[tuple[float, float]] = []
    current: list[float] | None = None
    for start, end in active:
        if current is None:
            current = [start, end]
            continue
        gap = start - current[1]
        length = current[1] - current[0]
        if length >= MAX_WINDOW or (length >= 22 and gap >= 0.55):
            windows.append((current[0], current[1]))
            current = [start, end]
        else:
            current[1] = end
    if current:
        windows.append((current[0], current[1]))

    fixed: list[tuple[float, float]] = []
    for start, end in windows:
        if end - start < MIN_WINDOW:
            end = min(duration, start + 18.0)
        if end - start > MAX_WINDOW:
            end = start + MAX_WINDOW
        if end - start >= 8:
            fixed.append((max(0.0, start), min(duration, end)))
    return fixed


def _active_intervals(silences: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    intervals: list[tuple[float, float]] = []
    position = 0.0
    for start, end in sorted(silences):
        if start > position + 0.15:
            intervals.append((position, min(start, duration)))
        position = max(position, end)
    if position < duration - 0.15:
        intervals.append((position, duration))
    if not intervals:
        return []
    merged: list[list[float]] = []
    for start, end in intervals:
        if merged and start - merged[-1][1] < 0.35:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged if end - start >= 1.5]


def _windows_from_scenes(scenes: list[float], duration: float) -> list[tuple[float, float]]:
    times = [max(0.0, min(duration, value)) for value in scenes]
    if duration <= 0:
        return []
    windows: list[tuple[float, float]] = []
    if not times:
        return _fallback_windows(duration)
    for index, start in enumerate(times):
        end = times[index + 1] if index + 1 < len(times) else duration
        if end - start >= 8:
            windows.append((start, min(duration, start + max(18.0, end - start))))
    return windows or _fallback_windows(duration)


def _fallback_windows(duration: float) -> list[tuple[float, float]]:
    windows: list[tuple[float, float]] = []
    start = 0.0
    while start + 8 < duration:
        end = min(duration, start + 30.0)
        windows.append((start, end))
        start = end
        if len(windows) >= 40:
            break
    return windows


def _cue_ok(cue: Any) -> bool:
    if not isinstance(cue, dict):
        return False
    try:
        start = float(cue.get("start"))
        end = float(cue.get("end"))
    except (TypeError, ValueError):
        return False
    return end > start and bool(str(cue.get("text") or "").strip())


def _text_between(cues: list[dict[str, Any]], start: float, end: float) -> str:
    parts: list[str] = []
    for cue in cues:
        if not _cue_ok(cue):
            continue
        cue_start = float(cue["start"])
        cue_end = float(cue["end"])
        if cue_end <= start + 0.05 or cue_start >= end - 0.05:
            continue
        text = str(cue.get("text") or "").strip()
        if text:
            parts.append(text)
    return " ".join(parts).strip()[:2000]


def _language_label(cues: list[dict[str, Any]]) -> str:
    text = " ".join(str(cue.get("text") or "") for cue in cues[:80]).lower()
    dutch = sum(text.count(word) for word in (" de ", " het ", " een ", " ik ", " je ", " dat ", " niet ", " is "))
    english = sum(text.count(word) for word in (" the ", " and ", " you ", " that ", " is ", " it ", " to "))
    return "Nederlands" if dutch > english else "Engels"


def _features(
    start: float,
    end: float,
    energy: np.ndarray,
    silences: list[tuple[float, float]],
    scenes: list[float],
    global_peak: float,
    text: str,
) -> dict[str, float]:
    duration = max(0.1, end - start)
    features = {
        "hook": 0.5,
        "peak": 0.5,
        "emotion": 0.4,
        "density": 0.5,
        "fit": math.exp(-(((duration - IDEAL_DURATION) / 10.0) ** 2)),
        "visual": 0.0,
        "language": 0.5,
    }

    if energy.size:
        first = max(0, int(round(start / STEP)))
        last = min(len(energy), max(first + 1, int(math.ceil(end / STEP))))
        window = energy[first:last]
        if window.size:
            mean = float(window.mean())
            peak = float(np.percentile(window, 90))
            head_end = min(last, first + max(1, int(round(2.5 / STEP))))
            head = float(energy[first:head_end].mean())
            features["hook"] = _clamp(0.5 + (head - mean) / 14.0)
            features["peak"] = _clamp((peak + 42.0) / max(6.0, global_peak + 42.0))
            jumps = 0
            for value in np.diff(window):
                if abs(float(value)) >= 6.0:
                    jumps += 1
            features["emotion"] = _clamp(jumps / max(2.0, duration / 7.0))
            features["density"] = _clamp(float((window > -42.0).mean()))
        silence_inside = sum(
            max(0.0, min(end, silence_end) - max(start, silence_start))
            for silence_start, silence_end in silences
        )
        features["density"] = _clamp(features["density"] * (1.0 - min(0.7, silence_inside / duration)))

    if scenes:
        inside = sum(1 for value in scenes if start <= value < end)
        expected = max(1.0, duration / 10.0)
        features["visual"] = _clamp(inside / expected / 2.5)

    features["language"], _notes = _text_features(text, duration)
    return features


def _text_features(text: str, duration: float) -> tuple[float, list[str]]:
    clean = text.strip()
    if not clean:
        return 0.5, []
    notes: list[str] = []
    score = 0.5
    words = clean.split()
    lower = clean.lower()
    if clean.rstrip()[-1:] in {".", "!", "?"}:
        score += 0.08
    if "?" in clean:
        score += 0.08
        notes.append("vraag in het transcript")
    if "!" in clean:
        score += 0.06
        notes.append("uitroep in het transcript")
    hits = sorted({word for word in ENGAGEMENT_WORDS if re.search(rf"\b{re.escape(word)}\b", lower)})
    if hits:
        score += min(0.18, 0.06 * len(hits))
        notes.append(f"opvallende uitspraak ({hits[0]})")
    first = re.sub(r"[^\w]", "", words[0]).lower() if words else ""
    if first in FILLER_STARTS:
        score -= 0.12
        notes.append("zwakke opening")
    if len(words) < 5:
        score -= 0.14
    if len(words) / max(1.0, duration) < 1.0:
        score -= 0.08
    return _clamp(score), notes


def _score(features: dict[str, float], has_transcript: bool) -> float:
    score = 100.0 * (
        0.22 * features["hook"]
        + 0.20 * features["peak"]
        + 0.13 * features["emotion"]
        + 0.14 * features["density"]
        + 0.11 * features["fit"]
        + 0.10 * features["visual"]
        + 0.10 * features["language"]
    )
    if not has_transcript:
        score *= 0.92
    return max(0.0, min(100.0, score))


def _reason(features: dict[str, float], text: str, has_energy: bool) -> tuple[str, list[str]]:
    labels: list[str] = []
    if features["hook"] >= 0.6:
        labels.append("sterke hook")
    if features["peak"] >= 0.65 and has_energy:
        labels.append("hoge audio-energie")
    if features["emotion"] >= 0.5:
        labels.append("veel dynamiek")
    if features["visual"] >= 0.6:
        labels.append("snelle beeldwisselingen")
    if features["density"] >= 0.75:
        labels.append("weinig stiltes")
    if features["fit"] >= 0.8:
        labels.append("ideale lengte voor shorts")
    _language, notes = _text_features(text, max(1.0, features.get("duration", 30.0)))
    labels.extend(notes)
    if not labels:
        labels.append("representatief fragment")
    return "Moment met " + ", ".join(labels[:3]) + ".", notes


def _select(candidates: list[Candidate], target: int) -> list[Candidate]:
    ordered = sorted(candidates, key=lambda item: item.score, reverse=True)
    selected: list[Candidate] = []
    for candidate in ordered:
        if len(selected) >= target:
            break
        if any(_overlap(candidate, chosen) >= 0.35 for chosen in selected):
            continue
        selected.append(candidate)
    return selected


def _overlap(first: Candidate, second: Candidate) -> float:
    intersection = max(0.0, min(first.end, second.end) - max(first.start, second.start))
    union = max(first.end, second.end) - min(first.start, second.start)
    return intersection / union if union > 0 else 0.0


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
