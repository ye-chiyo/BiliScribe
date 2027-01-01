# -*- coding: utf-8 -*-
"""Optional stdio MCP server for local BiliScribe workflows."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import subtitles as subs_mod
from .api import BiliError
from .asr import ParaformerEngine, segments_to_body
from .auth import OUTPUT_DIR, get_client, load_credentials
from .exports import write_asr_exports
from .lie_detector import (
    STRICTNESS_OPTIONS,
    AuditHistoryStore,
    AuditInput,
    build_prompt_package,
)
from .provenance import local_audio_asr_provenance
from .service import extract_one
from .subtitles import normalize_formats

MAX_AUDIO_MB = int(os.environ.get("BILISCRIBE_ASR_MAX_AUDIO_MB", "512"))
MAX_AUDIO_SECONDS = int(os.environ.get("BILISCRIBE_ASR_MAX_DURATION_SECONDS", "7200"))
ASR_ENABLED = os.environ.get("BILISCRIBE_ASR_ENABLED", "false").lower() in {
    "1", "true", "yes", "on"
}
ASR_DEVICE = os.environ.get("BILISCRIBE_ASR_DEVICE", "auto")
ASR_MODEL = os.environ.get("BILISCRIBE_ASR_MODEL", "paraformer-zh")

mcp = FastMCP(
    "BiliScribe",
    instructions=(
        "本地 B 站字幕提取、本地音频转写与 AI 核查辅助。"
        "仅调用 extract_subtitles 读取 B 站已有字幕；transcribe_local_audio 只处理允许目录内的本地音频。"
        "另提供 build_audit_package、list_audit_history 与 get_audit_report 用于生成防注入核查任务包及只读查询本地核查历史，"
        "严禁下载视频音频或嵌套拉起本地 Agent CLI。"
    ),
    log_level="ERROR",
)
_engine: ParaformerEngine | None = None


def _get_engine() -> ParaformerEngine:
    global _engine
    if _engine is None:
        _engine = ParaformerEngine(device=ASR_DEVICE, model_id=ASR_MODEL)
    return _engine


def _allowed_audio_roots() -> list[Path]:
    configured = os.environ.get("BILISCRIBE_MCP_AUDIO_DIRS")
    roots = ([Path(part).expanduser() for part in configured.split(os.pathsep) if part.strip()]
             if configured else [Path.home() / "Downloads"])
    return [path.resolve() for path in roots if path.exists()]


def _audio_path(value: str) -> Path:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("音频路径必须指向文件")
    roots = _allowed_audio_roots()
    if not any(path == root or root in path.parents for root in roots):
        raise ValueError("音频文件不在允许目录中；通过 BILISCRIBE_MCP_AUDIO_DIRS 配置目录")
    if path.stat().st_size > MAX_AUDIO_MB * 1024 * 1024:
        raise ValueError(f"音频文件超过大小限制 {MAX_AUDIO_MB} MB")
    return path


def _probe_duration(path: Path) -> float:
    probe = shutil.which("ffprobe")
    if not probe:
        raise RuntimeError("未找到 ffprobe，请先安装 ffmpeg 并将其加入 PATH")
    result = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    duration = float(json.loads(result.stdout)["format"]["duration"])
    if duration <= 0 or duration > MAX_AUDIO_SECONDS:
        raise ValueError(f"音频时长须在 0 到 {MAX_AUDIO_SECONDS} 秒之间")
    return duration


def _to_wav(source: Path, target: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("未找到 ffmpeg，请先安装并将其加入 PATH")
    subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
         "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(target)],
        check=True, capture_output=True, text=True, timeout=min(MAX_AUDIO_SECONDS + 60, 7500),
    )


def _module_available(name: str) -> bool:
    if name in sys.modules:
        return True
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _probe_cuda_lazy() -> tuple[bool | None, str | None, bool]:
    """Lazily detect torch/CUDA without importing heavy modules on cold start."""
    if "torch" in sys.modules:
        torch_mod = sys.modules["torch"]
        try:
            cuda_available = bool(torch_mod.cuda.is_available())
            device_name = torch_mod.cuda.get_device_name(0) if cuda_available else None
            return cuda_available, device_name, True
        except Exception:
            return False, None, True
    if not _module_available("torch"):
        return False, None, False
    return None, None, True


@mcp.tool()
def get_capabilities() -> dict:
    """Return local login, optional ASR, CUDA, and audio policy status."""
    cuda_available, device_name, torch_available = _probe_cuda_lazy()
    return {
        "credentials_present": bool(load_credentials()),
        "login_status": "not_checked",
        "asr_enabled": ASR_ENABLED,
        "asr_dependencies_available": _engine is not None or _asr_importable(),
        "torch_available": torch_available,
        "asr_model": ASR_MODEL,
        "asr_device_requested": ASR_DEVICE,
        "cuda_available": cuda_available,
        "cuda_device": device_name,
        "audio_allowed_dirs": [str(path) for path in _allowed_audio_roots()],
        "max_audio_mb": MAX_AUDIO_MB,
        "max_audio_seconds": MAX_AUDIO_SECONDS,
        "bilibili_audio_download": False,
        "audit_cli_execution": False,
    }


def _asr_importable() -> bool:
    return _module_available("funasr")


@mcp.tool()
def extract_subtitles(url: str, formats: list[str] | None = None,
                      pages: str = "all", languages: list[str] | None = None,
                      output_dir: str | None = None) -> dict:
    """Extract existing CC/AI subtitle tracks from a Bilibili video URL.

    This tool does not download video audio or invoke ASR when subtitles are absent.
    """
    selected_formats = normalize_formats(formats if formats is not None else ["md"])
    if not load_credentials():
        raise RuntimeError("未登录；请先运行 python -m biliscribe login")
    out = Path(output_dir).expanduser().resolve() if output_dir else OUTPUT_DIR.resolve()
    out.mkdir(parents=True, exist_ok=True)
    logs: list[str] = []
    with get_client() as client:
        status = client.nav()
        if status.get("isLogin") is False:
            raise RuntimeError("B 站登录凭证已失效")
        try:
            result = extract_one(client, url, selected_formats, pages,
                                 languages or ["zh"], out, logs.append)
        except BiliError as e:
            raise RuntimeError(f"{e.reason}: {e.message}") from None
    return {"result": result, "logs": logs}


@mcp.tool()
def transcribe_local_audio(audio_path: str, output_format: str | None = None) -> dict:
    """Transcribe a local audio file; returns sentence segments and optional export path."""
    export_format = (
        normalize_formats([output_format])[0]
        if output_format is not None else None
    )
    if not ASR_ENABLED:
        raise RuntimeError("本地 ASR 未启用；设置 BILISCRIBE_ASR_ENABLED=true 后重启 MCP")
    source = _audio_path(audio_path)
    duration = _probe_duration(source)
    with tempfile.TemporaryDirectory(prefix="biliscribe-mcp-") as temp:
        wav_path = Path(temp) / "audio-16k-mono.wav"
        _to_wav(source, wav_path)
        # Keep model progress output off stdout, which carries MCP JSON-RPC.
        with redirect_stdout(sys.stderr):
            engine = _get_engine()
            segments = engine.transcribe(wav_path, language="zh")
    body = segments_to_body(segments)
    export_path = None
    provenance_path = None
    artifacts = []
    timestamp_source = (
        segments[0].timestamp_source if segments else "paraformer_sentence_info"
    )
    provenance = local_audio_asr_provenance(
        audio_path=source,
        engine=engine,
        timestamp_source=timestamp_source,
    )
    if export_format:
        fmt = export_format
        output_dir = Path(os.environ.get("BILISCRIBE_MCP_OUTPUT_DIR", OUTPUT_DIR)).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        output_dir = output_dir.resolve()
        meta = {"title": source.stem, "lan_doc": "机器转写（普通话）"}
        stem = f"{subs_mod.safe_filename(source.stem)}.asr"
        artifacts = write_asr_exports(
            output_dir, stem, [fmt], body, meta, provenance,
        )
        export_path = artifacts[0]["path"]
        provenance_path = artifacts[0]["provenance_path"]
    return {
        "audio_path": str(source), "duration_seconds": duration,
        "source": "asr", "model_id": engine.model_id,
        "device": engine.device or ASR_DEVICE,
        "segments": body, "provenance": provenance,
        "output_path": export_path, "provenance_path": provenance_path,
        "artifacts": artifacts,
    }


def _get_history_store() -> AuditHistoryStore:
    return AuditHistoryStore()


@mcp.tool()
def build_audit_package(
    url: str,
    pages: str = "all",
    languages: list[str] | None = None,
    strictness: str = "balanced",
    focus_note: str = "",
    track_index: int = 0,
) -> dict:
    """Extract existing Bilibili subtitles and build a prompt-injection-safe AI audit package.

    Does not download video audio, run ASR, or spawn nested local Agent CLIs.
    """
    if strictness not in STRICTNESS_OPTIONS:
        raise ValueError(f"不支持的核查严格度：{strictness}")
    if not load_credentials():
        raise RuntimeError("未登录；请先运行 python -m biliscribe login")

    logs: list[str] = []
    with tempfile.TemporaryDirectory(prefix="biliscribe-mcp-audit-") as temp_dir:
        out_dir = Path(temp_dir)
        with get_client() as client:
            status = client.nav()
            if status.get("isLogin") is False:
                raise RuntimeError("B 站登录凭证已失效")
            try:
                result = extract_one(
                    client,
                    url,
                    ["json"],
                    pages,
                    languages or ["zh"],
                    out_dir,
                    logs.append,
                )
            except BiliError as e:
                raise RuntimeError(f"{e.reason}: {e.message}") from None

    tracks = result.get("track_results") or []
    valid_tracks = [
        t for t in tracks if t.get("status") == "ok" and t.get("body")
    ]
    if not valid_tracks:
        raise RuntimeError("未提取到可用于核查的 CC/AI 字幕正文")
    if track_index < 0 or track_index >= len(valid_tracks):
        raise ValueError(f"无效的字幕轨道索引：{track_index}")
    track = valid_tracks[track_index]

    audit_input = AuditInput(
        bvid=str(result.get("bvid") or ""),
        title=str(result.get("title") or result.get("url") or "未命名视频"),
        owner=str(result.get("owner") or ""),
        url=str(result.get("url") or url),
        desc=str(result.get("desc") or ""),
        tname=str(result.get("tname") or ""),
        pubdate=int(result.get("pubdate") or 0),
        duration=int(result.get("duration") or 0),
        page=int(track.get("page") or 1),
        part=str(track.get("part") or ""),
        lan=str(track.get("lan") or ""),
        lan_doc=str(track.get("lan_doc") or track.get("lan") or ""),
        source=str(track.get("source") or "cc"),
        provenance=track.get("provenance") if isinstance(track.get("provenance"), dict) else None,
        body=list(track["body"]),
        focus_note=focus_note,
    )
    package = build_prompt_package(audit_input, strictness=strictness)
    package["video"] = {
        "bvid": audit_input.bvid,
        "title": audit_input.title,
        "owner": audit_input.owner,
        "url": audit_input.url,
        "page": audit_input.page,
        "part": audit_input.part,
        "lan": audit_input.lan,
        "source": audit_input.source,
    }
    return package


@mcp.tool()
def list_audit_history(limit: int = 20, query: str = "") -> dict:
    """List local AI lie-detector audit report summaries."""
    bounded_limit = max(1, min(int(limit), 100))
    items = _get_history_store().list(query=query)
    sliced = items[:bounded_limit]
    return {
        "items": sliced,
        "total": len(items),
        "returned": len(sliced),
    }


@mcp.tool()
def get_audit_report(report_id: str, include_transcript: bool = False) -> dict:
    """Read a persisted AI audit report by ID without triggering network re-probing.

    By default ``include_transcript`` is False to avoid bloating the caller's context window.
    """
    store = _get_history_store()
    if not AuditHistoryStore._VALID_ID.fullmatch(str(report_id or "")):
        raise ValueError("invalid report_id")
    # Pass verify_urls=False so MCP reads never stall on external URL probing.
    report = store.get(report_id, verify_urls=False)
    if report is None:
        raise RuntimeError(f"未找到核查报告：{report_id}")
    payload = dict(report)
    transcript = payload.get("transcript")
    if not include_transcript and "transcript" in payload:
        payload["transcript_count"] = len(transcript) if isinstance(transcript, list) else 0
        payload["transcript_omitted"] = True
        payload.pop("transcript", None)
    else:
        payload["transcript_omitted"] = False
    return payload


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
