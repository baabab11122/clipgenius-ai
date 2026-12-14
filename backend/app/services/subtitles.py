"""Caption cue preparation, ASS generation and SRT export."""

from __future__ import annotations

import re
from typing import Any

STOPWORDS = {
    "the", "and", "that", "this", "with", "have", "from", "your", "just", "they",
    "them", "what", "when", "where", "which", "there", "their", "would", "could",
    "should", "about", "because", "really", "going", "gonna", "want", "know",
    "like", "yeah", "okay", "very", "much", "some", "time", "into", "over",
    "will", "well", "then", "than", "also", "been", "were", "was", "are", "you",
    "our", "its", "for", "not", "but", "all", "can", "get", "got", "here",
    "de", "het", "een", "en", "van", "dat", "die", "in", "te", "op", "voor",
    "met", "zijn", "niet", "maar", "ook", "als", "dan", "bij", "aan", "om",
    "uit", "naar", "wordt", "worden", "heeft", "hebben", "kan", "kunnen",
    "wat", "wie", "waar", "wanneer", "waarom", "hoe", "deze", "dit", "die",
    "ons", "onze", "jullie", "zij", "hij", "zij", "we", "ik", "je", "jij",
    "nou", "even", "gewoon", "zeg", "zegt", "gaat", "gaan", "kom", "komt",
    "wel", "geen", "nog", "al", "hier", "daar", "dus", "toch", "want",
    "omdat", "terwijl", "heel", "veel", "meer", "zo", "nu", "mijn", "jouw",
}

CAPTION_STYLES: dict[str, dict[str, Any]] = {
    "minimal": {
        "fontsize": 52, "outline": 3, "shadow": 1, "bold": 0,
        "uppercase": False, "margin": 300, "box": False, "pop": False,
    },
    "bold": {
        "fontsize": 64, "outline": 7, "shadow": 2, "bold": 1,
        "uppercase": True, "margin": 380, "box": False, "pop": False,
    },
    "creator": {
        "fontsize": 62, "outline": 4, "shadow": 2, "bold": 1,
        "uppercase": False, "margin": 400, "box": True, "pop": False,
    },
    "dynamic": {
        "fontsize": 66, "outline": 7, "shadow": 3, "bold": 1,
        "uppercase": True, "margin": 400, "box": False, "pop": True,
    },
}

MAX_WORDS = 5
MAX_CHARS = 34
MAX_LINE_CHARS = 26


def style_config(name: str) -> dict[str, Any]:
    return CAPTION_STYLES.get(name, CAPTION_STYLES["bold"])


def prepare_cues(
    global_cues: list[dict[str, Any]],
    start: float,
    end: float,
) -> list[dict[str, Any]]:
    """Cut global transcript cues to clip-local caption cues (times start at 0)."""
    result: list[dict[str, Any]] = []
    for cue in global_cues or []:
        if not isinstance(cue, dict):
            continue
        try:
            cue_start = float(cue.get("start") or 0)
            cue_end = float(cue.get("end") or 0)
        except (TypeError, ValueError):
            continue
        if cue_end <= start + 0.01 or cue_start >= end - 0.01:
            continue
        words: list[dict[str, Any]] = []
        for raw in cue.get("words") or []:
            if not isinstance(raw, dict):
                continue
            try:
                word_start = float(raw.get("start") or 0)
                word_end = float(raw.get("end") or 0)
            except (TypeError, ValueError):
                continue
            word = str(raw.get("word") or raw.get("text") or "").strip()
            if not word or word_end <= start or word_start >= end:
                continue
            words.append(
                {
                    "start": round(max(0.0, word_start - start), 3),
                    "end": round(max(0.0, min(end, word_end) - start), 3),
                    "word": word,
                }
            )
        if not words:
            text = str(cue.get("text") or "").strip()
            if not text:
                continue
            local_start = max(0.0, cue_start - start)
            local_end = max(local_start + 0.3, min(end, cue_end) - start)
            tokens = text.split()
            span = max(0.5, local_end - local_start)
            per = span / max(1, len(tokens))
            words = [
                {
                    "start": round(local_start + index * per, 3),
                    "end": round(min(local_end, local_start + (index + 1) * per), 3),
                    "word": token,
                }
                for index, token in enumerate(tokens)
            ]
        for chunk in _chunk_words(words):
            chunk_start = chunk[0]["start"]
            chunk_end = max(chunk[-1]["end"], chunk_start + 0.55)
            result.append(
                {
                    "start": round(chunk_start, 3),
                    "end": round(min(end - start, chunk_end), 3),
                    "text": " ".join(item["word"] for item in chunk).strip(),
                }
            )
    result.sort(key=lambda item: item["start"])
    for index, cue in enumerate(result):
        if cue["end"] <= cue["start"]:
            cue["end"] = round(cue["start"] + 0.8, 3)
        if index + 1 < len(result) and cue["end"] > result[index + 1]["start"]:
            cue["end"] = round(max(cue["start"] + 0.3, result[index + 1]["start"] - 0.02), 3)
    return result


def _chunk_words(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    chunks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for word in words:
        if current:
            chars = sum(len(item["word"]) + 1 for item in current)
            gap = word["start"] - current[-1]["end"]
            if len(current) >= MAX_WORDS or chars + len(word["word"]) > MAX_CHARS or gap > 1.1:
                chunks.append(current)
                current = []
        current.append(word)
    if current:
        chunks.append(current)
    return chunks


def extract_keywords(texts: list[str]) -> set[str]:
    counts: dict[str, int] = {}
    for text in texts:
        for raw in re.findall(r"[A-Za-zÀ-ÿ0-9']+", text):
            word = raw.strip("'").lower()
            if len(word) < 5 or word in STOPWORDS or word.isdigit():
                continue
            counts[word] = counts.get(word, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (item[1] * len(item[0]), len(item[0])), reverse=True)
    keywords = {word for word, _ in ranked[:3]}
    for text in texts:
        for raw in re.findall(r"\b[A-Z]{2,5}\b", text):
            keywords.add(raw.lower())
    return keywords


def keywords_from_cues(cues: list[dict[str, Any]]) -> list[str]:
    return sorted(extract_keywords([str(cue.get("text") or "") for cue in cues]))


def build_ass(cues: list[dict[str, Any]], style_name: str, accent_hex: str) -> str:
    style = style_config(style_name)
    accent = _ass_color(accent_hex)
    white = "&HFFFFFF&"
    fontsize = int(style["fontsize"])
    outline = int(style["outline"])
    shadow = int(style["shadow"])
    border_style = 3 if style["box"] else 1
    margin = int(style["margin"])
    bold = -1 if style["bold"] else 0
    keywords = extract_keywords([str(cue.get("text") or "") for cue in cues])

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Caption,DejaVu Sans,{fontsize},&H00FFFFFF,{accent},&H00000000,&H96000000,"
        f"{bold},0,0,0,100,100,0,0,{border_style},{outline},{shadow},2,90,90,{margin},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    for cue in cues:
        text = str(cue.get("text") or "").strip()
        if not text:
            continue
        start = _ass_time(float(cue.get("start") or 0))
        end = _ass_time(float(cue.get("end") or 0.6))
        display = text.upper() if style["uppercase"] else text
        wrapped = _wrap(display, MAX_LINE_CHARS)
        rendered_lines: list[str] = []
        for line in wrapped:
            tokens = []
            for token in line.split():
                clean = re.sub(r"[^\w]", "", token).lower()
                if clean and clean in keywords:
                    tokens.append(f"{{\\c{accent}}}{token}{{\\c{white}}}")
                else:
                    tokens.append(token)
            rendered_lines.append(" ".join(tokens))
        body = "\\N".join(rendered_lines)
        prefix = ""
        if style["pop"]:
            prefix = "{\\fscx88\\fscy88\\t(0,140,\\fscx102\\fscy102)}"
        lines.append(
            f"Dialogue: 0,{start},{end},Caption,,0,0,0,,{prefix}{body}\n"
        )
    return "".join(lines)


def _wrap(text: str, max_chars: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:3]


def build_srt(cues: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for index, cue in enumerate(cues, start=1):
        text = str(cue.get("text") or "").strip()
        if not text:
            continue
        start = _srt_time(float(cue.get("start") or 0))
        end = _srt_time(float(cue.get("end") or 0.6))
        blocks.append(f"{index}\n{start} --> {end}\n{text}\n")
    return "\n".join(blocks)


def _ass_color(hex_color: str) -> str:
    value = (hex_color or "#8B5CF6").strip().lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if len(value) != 6 or re.fullmatch(r"[0-9a-fA-F]{6}", value) is None:
        value = "8B5CF6"
    red, green, blue = value[0:2], value[2:4], value[4:6]
    return f"&H{blue.upper()}{green.upper()}{red.upper()}&"


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def _srt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        secs += 1
        millis -= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
