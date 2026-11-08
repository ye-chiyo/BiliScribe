# -*- coding: utf-8 -*-
"""Exclusive export file creation shared by local entry points."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .subtitles import render, safe_filename


ASR_STEM_SUFFIX = ".asr"
MAX_ASR_STEM_LENGTH = 80


def _safe_asr_stem(stem: str) -> str:
    """Sanitize the base while reserving room for the ASR identity suffix."""
    base = stem[:-len(ASR_STEM_SUFFIX)] if stem.endswith(ASR_STEM_SUFFIX) else stem
    return safe_filename(
        base, MAX_ASR_STEM_LENGTH - len(ASR_STEM_SUFFIX),
    ) + ASR_STEM_SUFFIX


def write_export(path: Path, content: str, encoding: str) -> Path:
    """Write content to a new file, adding a numbered suffix on collision."""
    path.parent.mkdir(parents=True, exist_ok=True)
    index = 1
    while True:
        target = path if index == 1 else path.with_name(
            f"{path.stem}.{index}{path.suffix}")
        try:
            with target.open("x", encoding=encoding, newline="") as stream:
                stream.write(content)
            return target
        except FileExistsError:
            index += 1


def write_asr_exports(
    output_dir: Path,
    stem: str,
    formats: list[str],
    body: list[dict],
    meta: dict,
    provenance: dict[str, Any],
) -> list[dict[str, Any]]:
    """Render ASR formats and attach non-overwriting provenance sidecars."""
    artifacts: list[dict[str, Any]] = []
    stem = _safe_asr_stem(stem)
    for fmt in formats:
        encoding = "utf-8-sig" if fmt == "srt" else "utf-8"
        subtitle_path = write_export(
            output_dir / f"{stem}.{fmt}",
            render(fmt, body, meta, provenance),
            encoding,
        )
        provenance_path = None
        provenance_mode = {
            "json": "embedded",
            "md": "visible",
        }.get(fmt, "pending")
        if fmt in {"srt", "vtt", "txt"}:
            companion = write_export(
                subtitle_path.with_name(
                    f"{subtitle_path.name}.provenance.json"
                ),
                json.dumps(
                    provenance, ensure_ascii=False, indent=2, sort_keys=True,
                ) + "\n",
                "utf-8",
            )
            provenance_path = str(companion)
            provenance_mode = "companion"
        artifacts.append({
            "format": fmt,
            "path": str(subtitle_path),
            "provenance_mode": provenance_mode,
            "provenance_path": provenance_path,
        })
    return artifacts
