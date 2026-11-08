# -*- coding: utf-8 -*-
"""Versioned provenance for machine-generated transcripts."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


ASR_PROVENANCE_SCHEMA = "biliscribe.asr-provenance"
ASR_PROVENANCE_VERSION = 1


def make_asr_provenance(
    *,
    identifier: str,
    source_type: str,
    source: dict[str, Any],
    model_id: str | None,
    requested_device: str | None,
    actual_device: str | None,
    timestamp_source: str | None,
) -> dict[str, Any]:
    """Build the single JSON-safe schema shared by every local ASR entry point."""
    actual = actual_device or requested_device or "unknown"
    return {
        "schema": ASR_PROVENANCE_SCHEMA,
        "schema_version": ASR_PROVENANCE_VERSION,
        "kind": "machine_transcription",
        "identifier": identifier,
        "source_type": source_type,
        "source": source,
        "model_id": model_id or "unknown",
        "requested_device": requested_device or actual,
        "actual_device": actual,
        "timestamp_source": timestamp_source or "unknown",
    }


def engine_devices(engine: object) -> tuple[str | None, str | None]:
    requested = getattr(engine, "requested_device", None)
    actual = getattr(engine, "device", None) or requested
    return requested, actual


def bilibili_asr_provenance(
    *, bvid: str, aid: int, page: int, part: str, engine: object,
    timestamp_source: str | None,
) -> dict[str, Any]:
    requested, actual = engine_devices(engine)
    return make_asr_provenance(
        identifier=f"bilibili:{bvid}:p{page}",
        source_type="bilibili_audio",
        source={
            "platform": "bilibili",
            "bvid": bvid,
            "aid": aid,
            "page": page,
            "part": part,
        },
        model_id=getattr(engine, "model_id", None),
        requested_device=requested,
        actual_device=actual,
        timestamp_source=timestamp_source,
    )


def local_audio_asr_provenance(
    *, audio_path: Path, engine: object, timestamp_source: str | None,
) -> dict[str, Any]:
    requested, actual = engine_devices(engine)
    path_fingerprint = hashlib.sha256(
        str(audio_path.resolve()).encode("utf-8")
    ).hexdigest()[:16]
    return make_asr_provenance(
        identifier=f"local-audio:{path_fingerprint}",
        source_type="local_audio",
        source={"platform": "local", "filename": audio_path.name},
        model_id=getattr(engine, "model_id", None),
        requested_device=requested,
        actual_device=actual,
        timestamp_source=timestamp_source,
    )
