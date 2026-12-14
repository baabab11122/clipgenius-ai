"""OpenAI-backed ranking and metadata generation (optional)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from ..config import settings


class AIError(RuntimeError):
    pass


def ai_ready() -> bool:
    return settings.ai_ready


def _post_json(path: str, payload: dict[str, Any], timeout: float = 120.0) -> dict[str, Any]:
    if not settings.ai_ready:
        raise AIError("OPENAI_API_KEY ontbreekt.")
    url = f"{settings.openai_base_url.rstrip('/')}{path}"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=timeout)
    except httpx.HTTPError as exc:
        raise AIError(f"AI-provider niet bereikbaar: {exc}") from exc
    if response.status_code >= 400:
        detail = response.text[:400].strip()
        raise AIError(f"AI-provider gaf status {response.status_code}: {detail}")
    try:
        return response.json()
    except ValueError as exc:
        raise AIError("AI-provider gaf geen geldige JSON terug.") from exc


def _chat_json(system: str, user: str, *, max_tokens: int = 1800) -> dict[str, Any]:
    payload = {
        "model": settings.llm_model,
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    data = _post_json("/chat/completions", payload, timeout=150.0)
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIError("AI-provider gaf een onverwacht antwoord.") from exc
    return _parse_json(content)


def _parse_json(content: Any) -> dict[str, Any]:
    if isinstance(content, dict):
        return content
    text = str(content or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        parsed = json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise AIError("AI-antwoord bevat geen JSON.")
        try:
            parsed = json.loads(match.group(0))
        except ValueError as exc:
            raise AIError("AI-antwoord bevat ongeldige JSON.") from exc
    if not isinstance(parsed, dict):
        raise AIError("AI-antwoord heeft een onverwacht formaat.")
    return parsed


def rank_candidates(candidates: list[dict[str, Any]], language: str) -> dict[int, dict[str, Any]]:
    """Ask the model to score candidate moments. Returns {index: {score, reason}}."""
    if not candidates:
        return {}
    compact = [
        {
            "index": item["index"],
            "start": round(float(item["start"]), 1),
            "duration": round(float(item["end"]) - float(item["start"]), 1),
            "transcript": (item.get("text") or "")[:320],
        }
        for item in candidates
    ]
    system = (
        "Je bent een professionele korte-video editor die virale clips selecteert voor "
        "TikTok, YouTube Shorts en Instagram Reels. Je analyseert alleen het aangeleverde "
        "transcript en de meegestuurde audio-/beeldkenmerken. Verzin nooit citaten of "
        "gebeurtenissen die niet in de tekst staan."
    )
    user = (
        f"Taal van de video: {language}.\n"
        "Beoordeel elk kandidaatfragment. Geef een score van 0-100 op basis van: sterkte van de hook, "
        "emotie/verrassing, zelfstandige begrijpelijkheid zonder context, kijkretentie en geschiktheid "
        "voor korte verticale video. Straf lange stiltes, zwakke intro's en fragmenten zonder duidelijke "
        "payoff af. Geef per fragment een korte reden in dezelfde taal als de video (max 120 tekens).\n"
        "Antwoord strikt als JSON: {\"moments\":[{\"index\":0,\"score\":87,\"reason\":\"...\"}]}\n\n"
        f"Kandidaten:\n{json.dumps(compact, ensure_ascii=False)}"
    )
    data = _chat_json(system, user, max_tokens=2000)
    moments = data.get("moments")
    result: dict[int, dict[str, Any]] = {}
    if not isinstance(moments, list):
        raise AIError("AI-antwoord bevat geen momentenlijst.")
    for item in moments:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index"))
            score = float(item.get("score"))
        except (TypeError, ValueError):
            continue
        result[index] = {
            "score": max(0.0, min(100.0, score)),
            "reason": str(item.get("reason") or "").strip()[:240],
        }
    if not result:
        raise AIError("AI gaf geen bruikbare scores terug.")
    return result


def generate_metadata(
    project_title: str,
    clips: list[dict[str, Any]],
    language: str,
    edit_style: str,
) -> list[dict[str, Any]]:
    """Generate title/hook/description/hashtags for rendered candidates."""
    if not clips:
        return []
    payload_items = [
        {
            "index": item["index"],
            "title_context": project_title,
            "duration": round(float(item["end"]) - float(item["start"]), 1),
            "transcript": (item.get("text") or "")[:900],
            "reason": (item.get("reason") or "")[:200],
        }
        for item in clips
    ]
    system = (
        "Je schrijft pakkende, eerlijke metadata voor korte video's op basis van een transcript. "
        "Verzin geen citaten, cijfers of gebeurtenissen. Hashtags zijn relevant en zonder spaties."
    )
    user = (
        f"Stijl: {edit_style}. Taal: {language}. Project: {project_title}.\n"
        "Maak per clip: een pakkende titel (max 70 tekens), een hook van één zin (max 90 tekens), "
        "een korte beschrijving (max 220 tekens) en 4-6 relevante hashtags met #. "
        "Antwoord strikt als JSON: {\"clips\":[{\"index\":0,\"title\":\"...\",\"hook\":\"...\","
        "\"description\":\"...\",\"hashtags\":[\"#...\"]}]}\n\n"
        f"Clips:\n{json.dumps(payload_items, ensure_ascii=False)}"
    )
    data = _chat_json(system, user, max_tokens=2400)
    items = data.get("clips")
    if not isinstance(items, list):
        raise AIError("AI-antwoord bevat geen clipmetadata.")
    cleaned: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            continue
        hashtags = item.get("hashtags") or []
        tags: list[str] = []
        if isinstance(hashtags, list):
            for raw in hashtags[:8]:
                tag = str(raw).strip()
                if not tag:
                    continue
                tag = re.sub(r"[^\w#]", "", tag.replace(" ", ""))
                if not tag.startswith("#"):
                    tag = "#" + tag
                if len(tag) > 2:
                    tags.append(tag[:42])
        cleaned.append(
            {
                "index": index,
                "title": str(item.get("title") or "").strip()[:120],
                "hook": str(item.get("hook") or "").strip()[:160],
                "description": str(item.get("description") or "").strip()[:400],
                "hashtags": tags[:6],
            }
        )
    if not cleaned:
        raise AIError("AI gaf geen bruikbare clipmetadata terug.")
    return cleaned
