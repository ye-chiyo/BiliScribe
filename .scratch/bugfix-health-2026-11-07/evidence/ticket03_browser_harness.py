# -*- coding: utf-8 -*-
"""Deterministic FastAPI harness for Ticket 03 browser journeys."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse

import uvicorn
from fastapi import FastAPI
from fastapi.responses import (FileResponse, HTMLResponse, JSONResponse,
                               PlainTextResponse)

ROOT = Path(__file__).resolve().parents[3]
INDEX = ROOT / "biliscribe" / "web" / "static" / "index.html"


def _scenario(urls: str) -> str:
    parsed = urlparse(urls.strip())
    return parse_qs(parsed.query).get("scenario", ["success"])[0]


def _job(job_id: str) -> dict:
    if job_id == "success":
        results = [{
            "url": "https://www.bilibili.com/video/BV1success/",
            "status": "ok", "title": "成功旅程", "owner": "UP",
            "duration": 125, "pages_total": 1, "tracks": 1,
            "files": ["C:/output/success.md"], "asr_errors": [],
        }]
        status = "done"
        label = "全部完成"
    elif job_id == "partial":
        results = [{
            "url": "https://www.bilibili.com/video/BV1partial/?p=1",
            "status": "partial", "title": "多P部分完成", "owner": "UP",
            "duration": 200, "pages_total": 2, "tracks": 1,
            "files": ["C:/output/P01.partial.md"],
            "track_errors": [{
                "page": 2, "lan": "ai-zh",
                "reason": "network_error", "message": "P2 网络失败",
            }],
            "message": "部分字幕轨提取失败，已保留成功产物。",
        }, {
            "url": "https://www.bilibili.com/video/BV1batch/",
            "status": "partial", "title": "批量中的部分完成", "owner": "UP",
            "duration": 90, "pages_total": 1, "tracks": 1,
            "files": ["C:/output/batch.partial.md"],
            "asr_errors": ["P1: mock ASR failure"],
        }]
        status = "partial"
        label = "部分完成，已保留成功产物"
    elif job_id == "partial_single":
        results = [{
            "url": "https://www.bilibili.com/video/BV1partial_single/",
            "status": "partial", "title": "单视频部分完成", "owner": "UP",
            "duration": 100, "pages_total": 1, "tracks": 1,
            "files": ["C:/output/single.partial.md"],
            "track_errors": [{
                "page": 1, "lan": "ai-zh",
                "reason": "network_error", "message": "第二轨网络失败",
            }],
            "message": "部分字幕轨提取失败，已保留成功产物。",
        }]
        status = "partial"
        label = "部分完成，已保留成功产物"
    elif job_id == "no_subtitle":
        results = [{
            "url": "https://www.bilibili.com/video/BV1nosubtitle/",
            "status": "no_subtitle", "title": "无字幕旅程", "owner": "UP",
            "duration": 60, "pages_total": 1, "tracks": 0,
            "files": [], "no_subtitle_pages": [1],
            "message": "已成功检查字幕轨，但没有找到所选语言。",
        }]
        status = "no_subtitle"
        label = "未找到可导出的字幕"
    elif job_id == "asr_empty":
        results = [{
            "url": "https://www.bilibili.com/video/BV1asrempty/",
            "status": "asr_empty", "title": "空转写旅程", "owner": "UP",
            "duration": 60, "pages_total": 1, "tracks": 0,
            "files": [],
            "message": "本地 ASR 已执行，但没有识别到可导出的文字。",
        }]
        status = "asr_empty"
        label = "本地转写未识别到文字"
    elif job_id == "asr_error":
        results = [{
            "url": "https://www.bilibili.com/video/BV1asrerror/",
            "status": "asr_error", "title": "转写失败旅程", "owner": "UP",
            "duration": 60, "pages_total": 1, "tracks": 0,
            "files": [], "asr_errors": ["P1: mock ASR failure"],
        }]
        status = "asr_error"
        label = "本地转写失败"
    elif job_id == "error":
        results = [{
            "url": "https://www.bilibili.com/video/BV1joberror/",
            "status": "error", "title": "作业失败旅程", "owner": "UP",
            "duration": 60, "pages_total": 1, "tracks": 0,
            "files": [], "message": "mock 作业失败",
        }]
        status = "error"
        label = "作业失败"
    else:
        raise KeyError(job_id)
    return {
        "id": job_id, "status": status, "stage": status,
        "stage_label": label, "progress_mode": "stopped",
        "percent": 100, "logs": ["mock job completed"], "results": results,
        "out_dir": "C:/output", "created_at": 1, "started_at": 1,
        "updated_at": 2, "finished_at": 2, "elapsed_seconds": 1,
    }


app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX.read_text(encoding="utf-8")


@app.get("/api/status")
def status():
    return {
        "logged_in": True, "uname": "browser-test",
        "expires": None, "offline": False,
        "output_dir": "C:/output", "version": "ticket03",
    }


@app.post("/api/extract")
def extract(req: dict):
    return {"job_id": _scenario(req.get("urls", ""))}


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    if job_id == "loss":
        return JSONResponse({"error": "not_found"}, status_code=404)
    if job_id == "invalid":
        return PlainTextResponse("{not-json", status_code=200)
    if job_id == "offline":
        return _job("success")
    try:
        return _job(job_id)
    except KeyError:
        return JSONResponse({"error": "not_found"}, status_code=404)


@app.get("/api/download")
def download(path: str):
    target = ROOT / "README.md"
    return FileResponse(target, media_type="text/markdown")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8876, log_level="warning")
