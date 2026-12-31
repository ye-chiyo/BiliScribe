# -*- coding: utf-8 -*-
"""BiliScribe 本地 Web 控制台(仅监听 127.0.0.1)。"""
from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..api import BiliClient, QRLogin, cleanup_cache
from ..auth import (CRED_FILE, OUTPUT_DIR, load_credentials, login_status,
                    save_credentials)
from ..lie_detector import AuditJobManager
from ..service import JobManager, is_asr_enabled
from ..subtitles import InvalidFormatError, normalize_formats
from .audit_api import _attachment_headers, audit_router

STATIC_DIR = Path(__file__).parent / "static"
ALLOWED_OUTPUT_ROOTS_ENV = "BILISCRIBE_WEB_ALLOWED_ROOTS"


def _output_roots() -> tuple[Path, ...]:
    configured = os.environ.get(ALLOWED_OUTPUT_ROOTS_ENV, "")
    candidates = [OUTPUT_DIR, *configured.split(os.pathsep)]
    roots = []
    seen = set()
    for candidate in candidates:
        raw = str(candidate).strip()
        if not raw:
            continue
        root = Path(raw).expanduser().resolve()
        key = os.path.normcase(str(root))
        if key not in seen:
            roots.append(root)
            seen.add(key)
    return tuple(roots)


def _is_within_roots(path: Path, roots: tuple[Path, ...]) -> bool:
    return any(path == root or root in path.parents for root in roots)


def _resolve_output_directory(raw: str | None) -> Path:
    if raw and ".." in Path(raw).parts:
        raise ValueError("output directory contains parent traversal")
    target = Path(raw).expanduser().resolve() if raw else OUTPUT_DIR.resolve()
    if not _is_within_roots(target, _output_roots()):
        raise ValueError("output directory is outside allowed roots")
    return target


class ExtractReq(BaseModel):
    urls: str
    fmts: list[str] = ["md"]
    pages: str = "all"
    langs: list[str] = ["zh"]
    out_dir: str | None = None
    asr_local: bool = False
    asr_force: bool = False


def create_app(*, audit_manager: AuditJobManager | None = None) -> FastAPI:
    app = FastAPI(title="BiliScribe")
    jobs = JobManager()
    audits = audit_manager or AuditJobManager()
    app.include_router(audit_router(jobs, audits))
    login_session: dict = {"qr": None}
    status_cache: dict = {"at": 0.0, "cred_sig": None, "data": None}
    STATUS_CACHE_TTL = 45.0

    def _cred_signature():
        try:
            st_stat = CRED_FILE.stat()
            return (st_stat.st_mtime_ns, st_stat.st_size)
        except OSError:
            return None

    try:
        cleanup_cache()
    except Exception:
        pass

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    @app.get("/api/status")
    def status(quick: bool = False):
        sig = _cred_signature()
        now = time.monotonic()
        cached_valid = (
            status_cache["data"] is not None
            and status_cache["cred_sig"] == sig
            and (now - status_cache["at"]) < STATUS_CACHE_TTL
        )
        if cached_valid:
            st = dict(status_cache["data"])
            st["verifying"] = False
        elif quick:
            cred = load_credentials()
            if not cred:
                st = {
                    "logged_in": False,
                    "uname": "",
                    "expires": None,
                    "has_credentials": False,
                    "verifying": False,
                }
            elif cred.get("expires") and float(cred["expires"]) <= time.time():
                st = {
                    "logged_in": False,
                    "expired": True,
                    "uname": "",
                    "saved_uname": cred.get("uname", ""),
                    "expires": cred.get("expires"),
                    "has_credentials": True,
                    "verifying": False,
                }
            else:
                st = {
                    "logged_in": False,
                    "uname": cred.get("uname", ""),
                    "saved_uname": cred.get("uname", ""),
                    "expires": cred.get("expires"),
                    "has_credentials": True,
                    "verifying": True,
                }
        else:
            st = dict(login_status())
            st["verifying"] = False
            status_cache["at"] = now
            status_cache["cred_sig"] = sig
            status_cache["data"] = dict(st)
        st["output_dir"] = str(OUTPUT_DIR)
        st["version"] = _version()
        st["asr_enabled"] = is_asr_enabled()
        return st

    @app.post("/api/login/start")
    def login_start():
        old = login_session.get("qr")
        if old is not None:
            try:
                old.close()  # 重复发起扫码先释放上一个会话, 避免 client 泄漏
            except Exception:
                pass
        qr = QRLogin()
        try:
            _, data_url = qr.generate()
        except Exception:
            qr.close()
            raise
        login_session["qr"] = qr
        return {"qr": data_url}

    @app.get("/api/login/poll")
    def login_poll():
        qr: QRLogin | None = login_session.get("qr")
        if qr is None or qr.key is None:
            return {"state": "none"}
        r = qr.poll()
        if r["state"] == "success":
            with BiliClient(r["cookies"]) as c:
                nav = c.nav()
            save_credentials(r["cookies"], nav.get("uname", ""),
                             nav.get("mid", 0), r.get("expires"))
            status_cache["data"] = None
            qr.close()
            login_session["qr"] = None
            return {"state": "success", "uname": nav.get("uname", "")}
        return r

    @app.post("/api/extract")
    def extract(req: ExtractReq):
        try:
            formats = normalize_formats(req.fmts)
        except InvalidFormatError as e:
            return JSONResponse(
                {"error": e.reason, "message": str(e)}, status_code=400,
            )
        try:
            output_dir = _resolve_output_directory(req.out_dir)
        except ValueError:
            return JSONResponse(
                {
                    "error": "invalid_output_directory",
                    "message": "输出目录必须位于允许的服务端根目录内。",
                },
                status_code=400,
            )
        if not load_credentials():
            return JSONResponse({"error": "not_logged_in"}, status_code=401)
        try:
            job_id = jobs.create(req.urls, fmts=formats, pages_spec=req.pages,
                                 langs=req.langs, out_dir=str(output_dir),
                                 asr_enabled=req.asr_local,
                                 force_asr=req.asr_force)
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        return {"job_id": job_id}

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        job = jobs.get(job_id)
        if not job:
            return JSONResponse({"error": "not_found"}, status_code=404)
        return {k: job[k] for k in
                ("id", "status", "logs", "results", "percent", "out_dir",
                 "stage", "stage_label", "progress_mode", "created_at",
                 "started_at", "updated_at", "finished_at",
                 "elapsed_seconds")}

    @app.get("/api/download")
    def download(path: str):
        try:
            target = _resolve_output_directory(path)
        except ValueError:
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if not target.is_file():
            return JSONResponse({"error": "not_found"}, status_code=404)
        return FileResponse(target, headers=_attachment_headers(target.name))

    @app.post("/api/open-output")
    def open_output():
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(OUTPUT_DIR))  # type: ignore[attr-defined]
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    return app


def _version() -> str:
    try:
        from .. import __version__
        return __version__
    except Exception:
        return "unknown"
