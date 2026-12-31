# -*- coding: utf-8 -*-
"""AI 测谎仪本地 Web API 路由。"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from ..agent_engines import BUILTIN_ENGINES, probe_engine_connection
from ..lie_detector import (
    AuditInput,
    AuditJobManager,
    build_prompt_package,
    render_report_html,
    render_report_markdown,
    settings_payload,
)
from ..service import JobManager
from ..subtitles import safe_filename


class EngineOverridePatch(BaseModel):
    executable: str | None = None
    model: str | None = None
    extra_args: str | None = None
    profile: str | None = None
    enable_sandbox: bool | None = None
    custom_command: str | None = None


class AuditSettingsPatch(BaseModel):
    enabled_by_default: bool | None = None
    engine_id: str | None = None
    strictness: str | None = None
    timeout_seconds: int | None = None
    history_limit: int | None = None
    engines: dict[str, EngineOverridePatch] | None = None


class TestEngineReq(BaseModel):
    engine_id: str
    executable: str | None = None
    model: str | None = None
    extra_args: str | None = None
    profile: str | None = None
    enable_sandbox: bool | None = None
    custom_command: str | None = None


class ManualTrackPayload(BaseModel):
    bvid: str = ""
    title: str = "自定义字幕"
    owner: str = ""
    url: str = ""
    desc: str = ""
    tname: str = ""
    pubdate: int = 0
    duration: int = 0
    page: int = 1
    part: str = ""
    lan: str = "zh"
    lan_doc: str = "字幕"
    source: str = "manual"
    provenance: dict[str, Any] | None = None
    body: list[dict[str, Any]] = Field(default_factory=list)


class CreateAuditReq(BaseModel):
    extract_job_id: str | None = None
    result_index: int = 0
    track_index: int = 0
    manual: ManualTrackPayload | None = None
    engine_id: str | None = None
    strictness: str | None = None
    focus_note: str = ""
    timeout_seconds: int | None = None


class PromptPackageReq(BaseModel):
    extract_job_id: str | None = None
    result_index: int = 0
    track_index: int = 0
    manual: ManualTrackPayload | None = None
    strictness: str | None = None
    focus_note: str = ""


def _resolve_audit_input(
    jobs: JobManager,
    *,
    extract_job_id: str | None,
    result_index: int,
    track_index: int,
    manual: ManualTrackPayload | None,
    focus_note: str,
) -> AuditInput:
    if manual is not None:
        if not manual.body:
            raise ValueError("字幕正文为空，无法生成核查任务。")
        return AuditInput(
            bvid=manual.bvid,
            title=manual.title,
            owner=manual.owner,
            url=manual.url,
            desc=manual.desc,
            tname=manual.tname,
            pubdate=manual.pubdate,
            duration=manual.duration,
            page=manual.page,
            part=manual.part,
            lan=manual.lan,
            lan_doc=manual.lan_doc,
            source=manual.source,
            provenance=manual.provenance if isinstance(manual.provenance, dict) else None,
            body=manual.body,
            focus_note=focus_note,
        )

    if not extract_job_id:
        raise ValueError("缺少字幕提取任务编号（extract_job_id）。")
    job = jobs.get(extract_job_id)
    if not job:
        raise LookupError("未找到对应的字幕提取任务，请重新提取后再试。")
    results = job.get("results") or []
    if result_index < 0 or result_index >= len(results):
        raise LookupError("所选视频结果不存在。")
    video = results[result_index]
    tracks = video.get("track_results") or []
    if track_index < 0 or track_index >= len(tracks):
        raise LookupError("所选字幕轨道不存在。")
    track = tracks[track_index]
    if track.get("status") != "ok" or not track.get("body"):
        raise ValueError("所选字幕轨道未成功提取或正文为空，不能启动核查。")

    return AuditInput(
        bvid=str(video.get("bvid") or ""),
        title=str(video.get("title") or video.get("url") or "未命名视频"),
        owner=str(video.get("owner") or ""),
        url=str(video.get("url") or ""),
        desc=str(video.get("desc") or ""),
        tname=str(video.get("tname") or ""),
        pubdate=int(video.get("pubdate") or 0),
        duration=int(video.get("duration") or 0),
        page=int(track.get("page") or 1),
        part=str(track.get("part") or ""),
        lan=str(track.get("lan") or ""),
        lan_doc=str(track.get("lan_doc") or track.get("lan") or ""),
        source=str(track.get("source") or "cc"),
        provenance=track.get("provenance") if isinstance(track.get("provenance"), dict) else None,
        body=list(track["body"]),
        focus_note=focus_note,
    )


def _attachment_headers(filename: str) -> dict[str, str]:
    ascii_name = "".join(ch if 32 <= ord(ch) < 127 and ch not in '"\\;' else "_" for ch in filename)
    ascii_name = ascii_name.strip("_") or "report"
    encoded = quote(filename, safe="")
    return {
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded}",
        "Cache-Control": "no-store",
    }


def audit_router(jobs: JobManager, manager: AuditJobManager) -> APIRouter:
    router = APIRouter(prefix="/api/audit", tags=["audit"])

    @router.get("/settings")
    def get_settings():
        return settings_payload(manager.settings_store)

    @router.put("/settings")
    def update_settings(patch: AuditSettingsPatch):
        data = patch.model_dump(exclude_none=True)
        if patch.engines is not None:
            data["engines"] = {
                k: v.model_dump(exclude_none=True)
                for k, v in patch.engines.items()
                if k in BUILTIN_ENGINES
            }
        manager.settings_store.save(data)
        return settings_payload(manager.settings_store)

    @router.post("/engines/test")
    def test_engine(req: TestEngineReq):
        if req.engine_id not in BUILTIN_ENGINES:
            return JSONResponse({"ok": False, "message": f"未知引擎：{req.engine_id}"}, status_code=400)
        settings = manager.settings_store.load()
        base = manager.settings_store.engine_config(settings, req.engine_id)
        from ..agent_engines import EngineConfig
        cfg = EngineConfig(
            engine_id=req.engine_id,
            executable=req.executable if req.executable is not None else base.executable,
            model=req.model if req.model is not None else base.model,
            extra_args=req.extra_args if req.extra_args is not None else base.extra_args,
            profile=req.profile if req.profile is not None else base.profile,
            enable_sandbox=req.enable_sandbox if req.enable_sandbox is not None else base.enable_sandbox,
            custom_command=req.custom_command if req.custom_command is not None else base.custom_command,
        )
        return probe_engine_connection(cfg)

    @router.post("/jobs")
    def create_audit_job(req: CreateAuditReq):
        try:
            audit_input = _resolve_audit_input(
                jobs,
                extract_job_id=req.extract_job_id,
                result_index=req.result_index,
                track_index=req.track_index,
                manual=req.manual,
                focus_note=req.focus_note,
            )
            audit_id = manager.create(
                audit_input,
                engine_id=req.engine_id,
                strictness=req.strictness,
                timeout_seconds=req.timeout_seconds,
            )
        except LookupError as exc:
            return JSONResponse({"error": "not_found", "message": str(exc)}, status_code=404)
        except ValueError as exc:
            return JSONResponse({"error": "invalid_request", "message": str(exc)}, status_code=400)
        return {"audit_id": audit_id}

    @router.get("/jobs")
    def list_audit_jobs():
        return {"jobs": manager.list_jobs()}

    @router.get("/jobs/{audit_id}")
    def get_audit_job(audit_id: str):
        job = manager.get(audit_id)
        if job is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return job

    @router.post("/jobs/{audit_id}/cancel")
    def cancel_audit_job(audit_id: str):
        job = manager.cancel(audit_id)
        if job is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return job

    @router.post("/prompt-package")
    def create_prompt_package(req: PromptPackageReq):
        try:
            audit_input = _resolve_audit_input(
                jobs,
                extract_job_id=req.extract_job_id,
                result_index=req.result_index,
                track_index=req.track_index,
                manual=req.manual,
                focus_note=req.focus_note,
            )
        except LookupError as exc:
            return JSONResponse({"error": "not_found", "message": str(exc)}, status_code=404)
        except ValueError as exc:
            return JSONResponse({"error": "invalid_request", "message": str(exc)}, status_code=400)
        settings = manager.settings_store.load()
        strictness = req.strictness or settings.get("strictness") or "balanced"
        return build_prompt_package(audit_input, strictness=strictness)

    @router.get("/history")
    def list_history(q: str = ""):
        items = manager.history_store.list(query=q)
        return {"items": items, "total": len(items)}

    @router.get("/history/{report_id}")
    def get_history_report(report_id: str):
        report = manager.history_store.get(report_id)
        if report is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return report

    @router.delete("/history/{report_id}")
    def delete_history_report(report_id: str):
        removed = manager.history_store.delete(report_id)
        if not removed:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return {"ok": True, "id": report_id}

    @router.delete("/history")
    def clear_history():
        removed = manager.history_store.clear()
        return {"ok": True, "removed": removed}

    @router.get("/history/{report_id}/export")
    def export_history_report(report_id: str, fmt: str = "md"):
        report = manager.history_store.get(report_id)
        if report is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        meta = report.get("meta") or {}
        stem = safe_filename(f"{meta.get('title') or 'report'}_{meta.get('bvid') or report_id}", 60)
        fmt_norm = (fmt or "md").strip().lower()
        if fmt_norm == "html":
            content = render_report_html(report)
            return Response(
                content=content.encode("utf-8"),
                media_type="text/html; charset=utf-8",
                headers=_attachment_headers(f"{stem}.audit.html"),
            )
        if fmt_norm == "md":
            content = render_report_markdown(report)
            return Response(
                content=content.encode("utf-8"),
                media_type="text/markdown; charset=utf-8",
                headers=_attachment_headers(f"{stem}.audit.md"),
            )
        return JSONResponse(
            {"error": "invalid_format", "message": "导出格式仅支持 md 或 html。"},
            status_code=400,
        )

    return router
