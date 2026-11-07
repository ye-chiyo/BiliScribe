# -*- coding: utf-8 -*-
"""字幕 JSON -> SRT / VTT / TXT / JSON / Markdown 转换(纯函数, 零依赖)。"""
from __future__ import annotations

import json
import math
import re

ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


def safe_filename(name: str, max_len: int = 80) -> str:
    name = ILLEGAL.sub("_", name).strip().strip(".")
    return (name or "untitled")[:max_len]


def _hms(seconds: float, srt: bool = True) -> str:
    """秒 -> HH:MM:SS,mmm(SRT) 或 HH:MM:SS.mmm(VTT)。

    总毫秒数先取整再逐级进位, 避免四舍五入到 1000ms 时产生
    非法时间戳(如 00:00:59,1000)。"""
    total_ms = max(0, int(round(float(seconds or 0) * 1000)))
    h, total_ms = divmod(total_ms, 3_600_000)
    m, total_ms = divmod(total_ms, 60_000)
    s, ms = divmod(total_ms, 1000)
    sep = "," if srt else "."
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _seg(seg: dict) -> tuple[float, float, str]:
    """容错读取单条字幕; 缺字段时跳过会得到空文本。"""
    return (float(seg.get("from", 0) or 0),
            float(seg.get("to", 0) or 0),
            str(seg.get("content", "")).strip())


def to_srt(body: list[dict]) -> str:
    blocks = []
    n = 0
    for seg in body:
        start, end, text = _seg(seg)
        if not text:
            continue
        n += 1
        blocks.append(f"{n}\n{_hms(start)} --> {_hms(end)}\n{text}\n")
    return "\n".join(blocks)


def to_vtt(body: list[dict]) -> str:
    blocks = []
    for seg in body:
        start, end, text = _seg(seg)
        if not text:
            continue
        blocks.append(f"{_hms(start, False)} --> {_hms(end, False)}\n{text}\n")
    return "WEBVTT\n\n" + "\n".join(blocks)


def to_txt(body: list[dict]) -> str:
    return "\n".join(text for seg in body
                     if (text := str(seg.get("content", "")).strip()))


def to_json(body: list[dict], meta: dict | None = None) -> str:
    return json.dumps({"meta": meta or {}, "body": body},
                      ensure_ascii=False, indent=2)


def to_md(body: list[dict], meta: dict | None = None) -> str:
    meta = meta or {}
    lines = [f"# {meta.get('title', '字幕')}", ""]
    if meta.get("owner"):
        lines.append(f"- UP主: {meta['owner']}")
    if meta.get("bvid"):
        lines.append(f"- 链接: https://www.bilibili.com/video/{meta['bvid']}")
    if meta.get("lan_doc"):
        lines.append(f"- 字幕语言: {meta['lan_doc']}")
    lines.append("")
    for seg in body:
        start, _, text = _seg(seg)
        if not text:
            continue
        total = int(start)
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        ts = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
        lines.append(f"**[{ts}]** {text}")
        lines.append("")
    return "\n".join(lines)


CONVERTERS = {
    "srt": (to_srt, "SRT 字幕(带时间轴)"),
    "vtt": (to_vtt, "WebVTT 字幕"),
    "txt": (to_txt, "纯文本"),
    "json": (to_json, "原始 JSON"),
    "md": (to_md, "Markdown 笔记"),
}


class InvalidFormatError(ValueError):
    """A request-level format error safe to expose at every public entry point."""

    reason = "invalid_format"

    def __init__(self):
        super().__init__(
            "invalid_format: 格式须为非空列表，且只能包含 srt、vtt、txt、json 或 md"
        )


def normalize_formats(formats: list[str]) -> list[str]:
    """Validate the full requested format set and return normalized unique names."""
    if not isinstance(formats, (list, tuple)) or not formats:
        raise InvalidFormatError()
    normalized: list[str] = []
    for value in formats:
        if not isinstance(value, str):
            raise InvalidFormatError()
        fmt = value.strip().lower()
        if fmt not in CONVERTERS:
            raise InvalidFormatError()
        if fmt not in normalized:
            normalized.append(fmt)
    return normalized


def validate_subtitle_body(body) -> list[dict]:
    """Validate present segment fields while preserving missing-field tolerance."""
    if not isinstance(body, list) or any(not isinstance(segment, dict)
                                         for segment in body):
        raise ValueError("subtitle body must be a list of segment objects")
    for segment in body:
        for field in ("from", "to"):
            if field in segment:
                value = segment[field]
                try:
                    finite = math.isfinite(value)
                except (OverflowError, TypeError):
                    finite = False
                if (isinstance(value, bool)
                        or not isinstance(value, (int, float))
                        or not finite or value < 0):
                    raise ValueError(
                        f"subtitle segment {field} must be a finite non-negative number")
        if "content" in segment and not isinstance(segment["content"], str):
            raise ValueError("subtitle segment content must be a string")
        if ("from" in segment and "to" in segment
                and segment["to"] < segment["from"]):
            raise ValueError("subtitle segment end time must not precede start time")
    return body


def render(fmt: str, body: list[dict], meta: dict | None = None) -> str:
    fn = CONVERTERS[fmt][0]
    return fn(body, meta) if fmt in ("json", "md") else fn(body)
