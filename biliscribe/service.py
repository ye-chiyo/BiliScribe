# -*- coding: utf-8 -*-
"""高层编排: 链接 -> 视频信息 -> 各分P字幕 -> 多格式落盘; 含批量作业管理。"""
from __future__ import annotations

import inspect
import queue
import os
import re
import hashlib
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable

from . import subtitles as subs_mod
from .asr import AsrEngine, AudioSource, ParaformerEngine, segments_to_body
from .api import (BiliClient, BiliError, extract_urls,
                  parse_video_url, subtitle_resource_id)
from .auth import OUTPUT_DIR, get_client
from .exports import write_asr_exports, write_export
from .provenance import bilibili_asr_provenance


ProgressCallback = Callable[[float, str, str, bool], None]

JOB_STATUS_LABELS = {
    "done": "全部完成",
    "partial": "部分完成，已保留成功产物",
    "no_subtitle": "未找到可导出的字幕",
    "asr_empty": "本地转写未识别到文字",
    "asr_error": "本地转写失败",
    "error": "作业失败",
}


def is_asr_enabled() -> bool:
    return os.environ.get("BILISCRIBE_ASR_ENABLED", "false").lower() in {
        "1", "true", "yes", "on",
    }


def _transcribe_with_progress(engine: AsrEngine, audio_path: Path,
                              progress_callback: Callable) -> list:
    try:
        parameters = inspect.signature(engine.transcribe).parameters.values()
    except (TypeError, ValueError):
        parameters = ()
    accepts_callback = any(
        parameter.name == "progress_callback"
        or parameter.kind is inspect.Parameter.VAR_KEYWORD
        for parameter in parameters
    )
    if accepts_callback:
        return engine.transcribe(
            audio_path, language="zh", progress_callback=progress_callback,
        )
    return engine.transcribe(audio_path, language="zh")


def _validated_subtitle_body(body) -> list:
    try:
        return subs_mod.validate_subtitle_body(body)
    except ValueError:
        raise BiliError(
            -1, "字幕正文格式无效，请稍后重试。",
            reason="subtitle_parse_error",
        ) from None


def parse_pages_spec(spec: str, total: int) -> list[int]:
    """'all' 或 '1,3,5-8' -> 页码列表。"""
    spec = (spec or "all").strip().lower()
    if spec in ("all", "*", ""):
        return list(range(1, total + 1))
    pages: set[int] = set()
    for chunk in spec.replace("，", ",").split(","):
        chunk = chunk.strip()
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            if a.strip().isdigit() and b.strip().isdigit():
                pages.update(range(int(a), int(b) + 1))
        elif chunk.isdigit():
            pages.add(int(chunk))
    return sorted(p for p in pages if 1 <= p <= total)


def _lang_match(lan: str, wanted: set[str]) -> bool:
    """语言族匹配: 统一 B 站别名后匹配 ai-zh / zh-CN / cmn 等轨道。"""
    def canonical(value: str) -> str:
        value = value.strip().lower().replace("_", "-")
        return {"cmn": "zh", "zh-cn": "zh", "zh-hans": "zh",
                "zh-hant": "zh"}.get(value, value)

    lan = (lan or "").lower().replace("_", "-")
    if canonical(lan) in {canonical(item) for item in wanted}:
        return True
    parts = re.split(r"-", lan)
    return any(canonical(part) in {canonical(item) for item in wanted} for part in parts)


def _pick_tracks(tracks: list[dict], langs: list[str]) -> list[dict]:
    normalized = [str(lang).strip().lower() for lang in langs if str(lang).strip()]
    if not normalized or "all" in normalized:
        return tracks
    wanted = set(normalized)
    picked = [t for t in tracks if _lang_match(t.get("lan", ""), wanted)]
    return picked


def _aggregate_job_outcome(results: list[dict]) -> tuple[str, str]:
    """Map child extraction results to one terminal job status and label."""
    if not results:
        return "error", "作业未产生任何结果"
    if all(result.get("status") == "ok" for result in results):
        status = "done"
    elif any(result.get("files") for result in results):
        status = "partial"
    else:
        statuses = {result.get("status") for result in results}
        if statuses == {"no_subtitle"}:
            status = "no_subtitle"
        elif statuses == {"asr_empty"}:
            status = "asr_empty"
        elif "asr_error" in statuses:
            status = "asr_error"
        else:
            status = "error"
    return status, JOB_STATUS_LABELS[status]


def extract_one(client: BiliClient, raw_url: str, fmts: list[str],
                pages_spec: str, langs: list[str], out_dir: Path,
                log, *, asr_engine: AsrEngine | None = None,
                audio_source: AudioSource | None = None,
                force_asr: bool = False,
                on_progress: ProgressCallback | None = None) -> dict:
    fmts = subs_mod.normalize_formats(fmts)
    url = client.resolve(raw_url.strip())
    if on_progress:
        on_progress(0.0, "video_info", "正在读取视频信息", True)
    bvid, aid, linked_page = parse_video_url(url)
    if not bvid and not aid:
        raise BiliError(-1, "链接中未找到 BV/av 号")
    info = client.get_video_info(bvid=bvid, aid=aid)
    bvid = info["bvid"]
    total = len(info["pages"])
    page_nos = parse_pages_spec(pages_spec, total)
    # 没有另行指定分 P 时，遵从链接中的 ?p=；普通链接仍处理全部分 P。
    if pages_spec.strip().lower() in ("all", "*", "") and re.search(r"[?&]p=\d+", url):
        page_nos = [linked_page] if 1 <= linked_page <= total else []
    if not page_nos:
        raise ValueError("没有有效的分 P 页码，请检查链接或分 P 选项")
    log(f"视频《{info['title']}》UP主:{info['owner']} | 共 {total} P, 本次处理 {len(page_nos)} P")

    last_progress = [0.0]

    def report_url(fraction: float, stage: str, label: str,
                   indeterminate: bool = False) -> None:
        fraction = max(last_progress[0], max(0.0, min(1.0, fraction)))
        last_progress[0] = fraction
        if on_progress:
            on_progress(fraction, stage, label, indeterminate)

    report_url(0.03, "video_info", "已读取视频信息，准备检查字幕", False)

    result = {"url": raw_url, "bvid": bvid, "title": info["title"],
              "owner": info["owner"], "pic": info.get("pic", ""),
              "duration": info.get("duration", 0),
              "tname": info.get("tname", ""),
              "desc": info.get("desc", ""),
              "pubdate": info.get("pubdate", 0),
              "pages_total": total, "pages_done": 0, "tracks": 0,
              "files": [], "track_results": [],
              "track_errors": [],
              "no_subtitle_pages": [], "subtitle_absent_pages": [],
              "subtitle_mismatch_pages": [],
              "empty_body_pages": [], "asr_empty_pages": [],
              "asr_errors": [], "sources": [], "status": "ok"}
    multi = total > 1
    # 目录/文件名带 bvid, 避免同名视频互相覆盖
    title_part = subs_mod.safe_filename(info["title"], 60)
    if multi:
        video_dir = out_dir / f"{title_part}_{bvid}"
    else:
        video_dir = out_dir
    video_dir.mkdir(parents=True, exist_ok=True)

    valid_fmts = [f for f in fmts if f in subs_mod.CONVERTERS]
    track_exceptions: list[BiliError] = []
    for idx, pno in enumerate(page_nos):
        page = next(p for p in info["pages"] if p["page"] == pno)
        label = f"P{pno}" + (f"《{page['part']}》" if multi else "")

        def report_page(within_page: float, stage: str, message: str,
                        indeterminate: bool = False) -> None:
            local = (idx + max(0.0, min(1.0, within_page))) / len(page_nos)
            report_url(local, stage, message, indeterminate)

        report_page(0.02, "checking_subtitles", f"正在检查 {label} 字幕轨")
        track_lookup_error = None
        if force_asr:
            all_tracks = []
        else:
            subtitle_kwargs = {"on_log": log}
            if info.get("owner_mid") is not None:
                subtitle_kwargs["owner_mid"] = info["owner_mid"]
            # Validation failure is an error, never evidence that no subtitle exists.
            try:
                all_tracks = client.get_subtitle_list(
                    bvid, info["aid"], page["cid"], **subtitle_kwargs)
            except BiliError as exc:
                track_lookup_error = exc
                all_tracks = []
        tracks = _pick_tracks(all_tracks, langs)
        report_page(0.08, "checking_subtitles",
                    f"已完成 {label} 字幕轨检查")
        if track_lookup_error is not None:
            failure = {
                "status": "error", "page": pno, "lan": None,
                "reason": track_lookup_error.reason,
                "message": str(track_lookup_error), "files": [],
            }
            result["track_errors"].append(failure)
            track_exceptions.append(track_lookup_error)
            log(f"  {label}: 字幕轨检查失败: {track_lookup_error}")
        elif force_asr or not all_tracks:
            if not force_asr:
                result["subtitle_absent_pages"].append(pno)
            page_written = False
            page_asr_empty = False
            page_asr_failed = False
            if asr_engine is not None and audio_source is not None:
                try:
                    if force_asr:
                        log(f"  {label}: 已强制启用本地 ASR，开始下载音频并准备本地转写")
                    else:
                        log(f"  {label}: 未发现可用字幕，开始下载音频并准备本地转写")
                    report_page(0.12, "audio", f"正在准备 {label} 音频")

                    def audio_progress(fraction: float | None,
                                       detail: str) -> None:
                        ratio = fraction if fraction is not None else 0.0
                        report_page(0.12 + ratio * 0.28, "audio", detail,
                                    fraction is None)

                    with audio_source.open_audio(
                            bvid=bvid, aid=info["aid"], page=page,
                            progress_callback=audio_progress) as audio_path:
                        report_page(
                            0.42, "model",
                            f"{label} 音频已就绪，正在加载本地识别模型",
                            True,
                        )

                        def asr_progress(stage: str,
                                         fraction: float | None,
                                         detail: str) -> None:
                            if stage == "model":
                                within = 0.42
                                indeterminate = fraction is None
                            elif stage == "transcribe":
                                within = (0.46 if fraction is None
                                          else 0.46 + fraction * 0.42)
                                indeterminate = fraction is None
                            else:
                                within = 0.88
                                indeterminate = fraction is None
                            report_page(within, stage, detail, indeterminate)

                        segments = _transcribe_with_progress(
                            asr_engine, audio_path, asr_progress,
                        )
                    body = segments_to_body(segments)
                    if body:
                        report_page(0.90, "export",
                                    f"正在写入 {label} 转写字幕文件")
                        timestamp_source = segments[0].timestamp_source
                        provenance = bilibili_asr_provenance(
                            bvid=bvid, aid=info["aid"], page=pno,
                            part=page["part"], engine=asr_engine,
                            timestamp_source=timestamp_source,
                        )
                        meta = {"title": info["title"], "owner": info["owner"],
                                "bvid": bvid, "lan_doc": "机器转写（普通话）",
                                "page": pno, "part": page["part"]}
                        stem = (
                            f"P{pno:02d}-{subs_mod.safe_filename(page['part'], 40)}.asr"
                            if multi else f"{title_part}_{bvid}.asr"
                        )
                        artifacts = write_asr_exports(
                            video_dir, stem, valid_fmts, body, meta, provenance,
                        )
                        track_files = []
                        for artifact in artifacts:
                            for key in ("path", "provenance_path"):
                                value = artifact[key]
                                if value:
                                    result["files"].append(value)
                                    track_files.append(value)
                        result["tracks"] += 1
                        result["sources"].append("asr")
                        result["track_results"].append({
                            "status": "ok", "page": pno, "part": page["part"],
                            "lan": "asr-zh", "lan_doc": "机器转写（普通话）",
                            "source": "asr", "files": track_files,
                            "body": body, "provenance": provenance,
                            "artifacts": artifacts,
                        })
                        page_written = True
                        log(f"  {label} [机器转写] {len(body)} 条 -> {', '.join(valid_fmts)}")
                    else:
                        page_asr_empty = True
                        log(f"  {label}: ASR 未检测到语音")
                except Exception as exc:
                    page_asr_failed = True
                    message = f"P{pno}: {exc}"
                    result["asr_errors"].append(message)
                    log(f"  {label}: 本地 ASR 失败: {exc}")
            else:
                log(f"  {label}: 没有字幕轨道")
            if not page_written:
                if page_asr_empty:
                    result["asr_empty_pages"].append(pno)
                else:
                    result["no_subtitle_pages"].append(pno)
        elif not tracks:
            log(f"  {label}: 有字幕轨道，但没有所选语言")
            result["no_subtitle_pages"].append(pno)
        else:
            report_page(0.14, "subtitles",
                        f"已找到 {label} 的 {len(tracks)} 条字幕轨")
        language_counts = {}
        for track in tracks:
            language = str(track.get("lan", "unk"))
            language_counts[language] = language_counts.get(language, 0) + 1
        page_had_empty_body = False
        refreshed_tracks = None
        def fetch_track(track):
            approved_fetch = getattr(client, "fetch_track", None)
            if callable(approved_fetch):
                return approved_fetch(track, bvid, info["aid"], page["cid"],
                                      owner_mid=info.get("owner_mid"))
            return client.fetch_subtitle(track["subtitle_url"], bvid)
        for track_index, t in enumerate(tracks):
            report_page(
                0.18 + 0.60 * track_index / max(len(tracks), 1),
                "subtitles", f"正在读取 {label} 字幕正文",
            )
            try:
                signature_failure = None
                try:
                    body = fetch_track(t)
                except BiliError as exc:
                    if (exc.reason != "subtitle_signature_expired"
                            or refreshed_tracks is not None):
                        raise
                    signature_failure = exc
                    body = []
                body = _validated_subtitle_body(body)
                if not body and refreshed_tracks is None:
                    invalidate = getattr(client, "invalidate_subtitle_cache", None)
                    if not callable(invalidate):
                        refreshed_tracks = []
                        fresh = []
                    else:
                        invalidate(bvid, info["aid"], page["cid"])
                        fresh = client.get_subtitle_list(
                            bvid, info["aid"], page["cid"],
                            **dict(subtitle_kwargs, force_refresh=True))
                    refreshed_tracks = [candidate for candidate in
                                        _pick_tracks(fresh, langs)
                                        if candidate.get("lan") == t.get("lan")]
                    for candidate in refreshed_tracks:
                        body = fetch_track(candidate)
                        body = _validated_subtitle_body(body)
                        if body:
                            t = candidate
                            break
                if signature_failure is not None and not refreshed_tracks:
                    raise signature_failure
                if not body:
                    page_had_empty_body = True
                    continue
                lan = t.get("lan", "unk")
                meta = {"title": info["title"], "owner": info["owner"], "bvid": bvid,
                        "lan_doc": t.get("lan_doc", lan), "page": pno, "part": page["part"]}
                report_page(
                    0.82, "export",
                    f"正在写入 {label} 的 {t.get('lan_doc', lan)} 字幕文件",
                )
                track_files = []
                for fmt in valid_fmts:
                    if multi:
                        stem = (f"P{pno:02d}-{subs_mod.safe_filename(page['part'], 40)}"
                                f".{lan}")
                    else:
                        stem = f"{title_part}_{bvid}.{lan}"
                    if language_counts.get(str(lan), 0) > 1:
                        resource_id = subtitle_resource_id(
                            str(t.get("subtitle_url", "")))
                        identity = hashlib.sha256(resource_id.encode()).hexdigest()[:8]
                        stem += f".track-{identity}"
                    fpath = video_dir / f"{stem}.{fmt}"
                    # SRT 带 UTF-8 BOM, 避免 Premiere/剪映等导入中文乱码
                    enc = "utf-8-sig" if fmt == "srt" else "utf-8"
                    fpath = write_export(
                        fpath, subs_mod.render(fmt, body, meta), enc,
                    )
                    result["files"].append(str(fpath))
                    track_files.append(str(fpath))
                result["tracks"] += 1
                source = ("ai_subtitle" if str(lan).lower().startswith("ai-")
                          else "cc")
                if source not in result["sources"]:
                    result["sources"].append(source)
                result["track_results"].append({
                    "status": "ok", "page": pno, "part": page["part"], "lan": lan,
                    "lan_doc": t.get("lan_doc", lan), "source": source,
                    "files": track_files, "body": body,
                })
                log(f"  {label} [{t.get('lan_doc', lan)}] {len(body)} 条 -> "
                    f"{', '.join(valid_fmts)}")
                client.polite_sleep()
            except BiliError as exc:
                failure = {
                    "status": "error", "page": pno,
                    "lan": t.get("lan", "unk"),
                    "reason": exc.reason, "message": str(exc), "files": [],
                }
                result["track_errors"].append(failure)
                track_exceptions.append(exc)
                log(f"  {label} [{t.get('lan_doc', '未知')}] 失败: {exc}")
        if tracks and page_had_empty_body and pno not in result["empty_body_pages"]:
            result["empty_body_pages"].append(pno)
        result["pages_done"] += 1
        page_failed = (
            track_lookup_error is not None
            or (locals().get("page_asr_failed") is True)
        )
        if page_failed:
            report_url(
                last_progress[0],
                "asr_error" if locals().get("page_asr_failed") else "error",
                f"{label} 处理失败",
                False,
            )
        else:
            report_page(1.0, "page_done", f"{label} 处理完成")
        if idx < len(page_nos) - 1:
            client.polite_sleep()

    if track_exceptions and not result["files"]:
        raise track_exceptions[0]
    if result["track_errors"]:
        result["status"] = "partial" if result["files"] else "error"
        if result["files"]:
            result["message"] = "部分字幕轨提取失败，已保留成功产物。"
    elif result["asr_errors"]:
        result["status"] = "partial" if result["files"] else "asr_error"
    elif result["asr_empty_pages"]:
        result["status"] = "partial" if result["files"] else "asr_empty"
        result["reason"] = "asr_empty"
        result["message"] = "本地 ASR 已执行，但没有识别到可导出的文字。"
    elif result["files"] and (
            result["no_subtitle_pages"]
            or result["empty_body_pages"]
            or result["subtitle_mismatch_pages"]):
        result["status"] = "partial"
        result["reason"] = "partial_pages"
        result["message"] = "部分分P未找到可导出的字幕，已保留成功产物。"
    elif not result["files"]:
        result["status"] = "no_subtitle"
        if result["empty_body_pages"]:
            result["reason"] = "subtitle_body_empty"
            result["message"] = "已找到所选语言字幕轨, 但字幕正文接口暂时返回空内容; 请稍后重试。"
        elif any(p not in result["subtitle_absent_pages"] for p in result["no_subtitle_pages"]):
            result["reason"] = "language_unavailable"
            result["message"] = "已找到字幕轨，但没有所选语言。"
        else:
            result["reason"] = "subtitle_absent"
            result["message"] = "字幕接口未返回 CC/AI 字幕轨。"
    if result["status"] == "ok":
        report_url(1.0, "done", "视频处理完成")
    elif result["status"] == "partial":
        report_url(1.0, "partial", result.get("message") or "部分完成")
    else:
        report_url(
            last_progress[0],
            result["status"],
            result.get("message") or JOB_STATUS_LABELS.get(result["status"], "处理结束"),
            False,
        )
    return result


class JobManager:
    """作业串行执行(同时只跑一个, 避免并发请求互相加剧 B 站限流),
    多余作业排队; 作业记录保留最近 MAX_JOBS 条。"""

    MAX_JOBS = 50

    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()
        self._q: "queue.Queue[tuple]" = queue.Queue()
        self._worker_started = False
        self._asr_engines: dict[tuple[str, str], AsrEngine] = {}

    def _get_asr_engine(self, *, device: str = "auto",
                        model_id: str = "paraformer-zh") -> AsrEngine:
        key = (device.lower().strip(), model_id.strip())
        with self.lock:
            engine = self._asr_engines.get(key)
            if engine is None:
                engine = ParaformerEngine(device=device, model_id=model_id)
                self._asr_engines[key] = engine
            return engine

    def create(self, urls_text: str, fmts=None, pages_spec: str = "all",
               langs=None, out_dir: str | None = None, *,
               asr_enabled: bool = False, asr_engine: AsrEngine | None = None,
               audio_source: AudioSource | None = None,
               force_asr: bool = False) -> str:
        formats = subs_mod.normalize_formats(fmts if fmts is not None else ["md"])
        urls = extract_urls(urls_text)
        if not urls:
            raise ValueError("未识别到有效的 B 站视频链接")
        if (asr_enabled or force_asr) and not is_asr_enabled():
            raise ValueError("本地 ASR 未启用；设置 BILISCRIBE_ASR_ENABLED=true")
        job_id = uuid.uuid4().hex[:12]
        out = Path(out_dir) if out_dir else OUTPUT_DIR
        out.mkdir(parents=True, exist_ok=True)
        now = time.time()
        job = {"id": job_id, "urls": urls, "status": "queued", "logs": [],
               "results": [], "percent": 0, "created_at": now,
               "updated_at": now, "started_at": None, "finished_at": None,
               "stage": "queued", "stage_label": "排队中，等待前一个作业完成",
               "progress_mode": "waiting", "out_dir": str(out)}
        with self.lock:
            self.jobs[job_id] = job
            self._prune_locked()
        if (asr_enabled or force_asr) and asr_engine is None:
            asr_engine = self._get_asr_engine()
        self._q.put((job, urls, formats, pages_spec,
                     langs or ["zh"], out, asr_enabled or force_asr,
                     asr_engine, audio_source, force_asr))
        self._ensure_worker()
        return job_id

    def _prune_locked(self):
        overflow = len(self.jobs) - self.MAX_JOBS
        if overflow <= 0:
            return
        finished = sorted((j["created_at"], jid)
                          for jid, j in self.jobs.items()
                          if j["status"] not in ("queued", "running"))
        for _, jid in finished[:overflow]:
            self.jobs.pop(jid, None)

    def _ensure_worker(self):
        if not self._worker_started:
            self._worker_started = True
            threading.Thread(target=self._worker_loop, daemon=True).start()

    def _worker_loop(self):
        while True:
            item = self._q.get()
            try:
                self._run(*item)
            except Exception as e:  # 兜底, 绝不让工作线程死掉
                job = item[0]
                self._finish_job(job, "error", "error", f"作业失败: {e}")
                self._log(job, f"作业失败: {e}")
                traceback.print_exc()

    def _log(self, job, msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        with self.lock:
            job["logs"].append(line)
            job["updated_at"] = time.time()

    def _update_progress(self, job, fraction: float, stage: str, label: str,
                         indeterminate: bool = False) -> None:
        percent = min(99, round(max(0.0, min(1.0, fraction)) * 100))
        with self.lock:
            job["percent"] = max(job["percent"], percent)
            job["stage"] = stage
            job["stage_label"] = label
            job["progress_mode"] = ("indeterminate" if indeterminate
                                    else "determinate")
            job["updated_at"] = time.time()

    def _finish_job(self, job, status: str, stage: str, label: str) -> None:
        now = time.time()
        with self.lock:
            job["status"] = status
            job["stage"] = stage
            job["stage_label"] = label
            job["progress_mode"] = "complete" if status == "done" else "stopped"
            job["finished_at"] = now
            job["updated_at"] = now
            if status == "done":
                job["percent"] = 100

    def _run(self, job, urls, fmts, pages_spec, langs, out,
             asr_enabled=False, asr_engine=None, audio_source=None,
             force_asr=False):
        now = time.time()
        with self.lock:
            job["status"] = "running"
            job["started_at"] = now
            job["updated_at"] = now
        self._update_progress(job, 0.01, "login", "正在检查登录状态", True)
        try:
            with get_client() as client:
                nav = client.nav()
                if nav.get("isLogin") is False:
                    reason = "登录凭证已过期" if nav.get("expired") else "未登录"
                    self._log(job, f"{reason}: 游客无法获取字幕, 请先扫码登录")
                    self._finish_job(job, "need_login", "need_login", reason)
                    return
                if nav.get("isLogin") is None:
                    self._log(job,
                              f"登录状态校验失败({nav.get('error', '网络异常')}),"
                              "仍尝试提取, 若失败请检查网络后重试")
                else:
                    self._log(job, f"登录账号: {nav['uname']} | 共 {len(urls)} 个链接")
                if asr_enabled and audio_source is None:
                    from .audio import BilibiliAudioSource
                    audio_source = BilibiliAudioSource(
                        cookies=client.cookies_dict(),
                        max_audio_mb=float(os.environ.get("BILISCRIBE_ASR_MAX_AUDIO_MB", "512")),
                        max_duration_seconds=int(os.environ.get(
                            "BILISCRIBE_ASR_MAX_DURATION_SECONDS", "7200")),
                    )
                if asr_enabled:
                    self._log(job, "本地 ASR 已启用；仅在字幕缺失时准备音频，界面会显示模型加载与转写阶段")
                for i, u in enumerate(urls):
                    self._update_progress(
                        job, i / len(urls), "video_info",
                        f"正在处理第 {i + 1}/{len(urls)} 个链接", True,
                    )
                    self._log(job, f"({i + 1}/{len(urls)}) 处理: {u}")

                    def update_url_progress(fraction, stage, label,
                                            indeterminate):
                        if len(urls) > 1:
                            label = f"链接 {i + 1}/{len(urls)} · {label}"
                        self._update_progress(
                            job, (i + fraction) / len(urls),
                            stage, label, indeterminate,
                        )

                    try:
                        r = extract_one(client, u, fmts, pages_spec, langs, out,
                                        lambda m: self._log(job, m),
                                        asr_engine=asr_engine if asr_enabled else None,
                                        audio_source=audio_source if asr_enabled else None,
                                        force_asr=force_asr,
                                        on_progress=update_url_progress)
                        job["results"].append(r)
                        if r["status"] == "no_subtitle":
                            self._log(job, "  -> 该视频没有可用字幕")
                        else:
                            self._log(job, f"  -> 已导出 {len(r['files'])} 个文件")
                    except BiliError as e:
                        self._log(job, f"  !! 接口错误: {e}")
                        job["results"].append({"url": u, "status": "error", "reason": e.reason,
                                               "message": str(e),
                                               "files": []})
                        self._update_progress(
                            job, (i + 1) / len(urls), "error",
                            f"第 {i + 1} 个链接提取失败", False,
                        )
                    except Exception as e:
                        self._log(job, f"  !! 异常: {e}")
                        traceback.print_exc()
                        job["results"].append({"url": u, "status": "error", "message": str(e),
                                               "files": []})
                        self._update_progress(
                            job, (i + 1) / len(urls), "error",
                            f"第 {i + 1} 个链接处理异常", False,
                        )
            status, label = _aggregate_job_outcome(job["results"])
            self._finish_job(job, status, status, label)
            if status == "done":
                self._log(job, "全部完成, 文件保存在: " + job["out_dir"])
            elif status == "partial":
                self._log(job, "部分完成, 成功文件保存在: " + job["out_dir"])
            else:
                self._log(job, f"作业结束: {label}")
        except Exception as e:
            self._finish_job(job, "error", "error", f"作业失败: {e}")
            self._log(job, f"作业失败: {e}")

    def get(self, job_id: str) -> dict | None:
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                return None
            snapshot = dict(job)
            snapshot["logs"] = list(job["logs"])
            snapshot["results"] = list(job["results"])
            started = job.get("started_at") or job["created_at"]
            ended = job.get("finished_at") or time.time()
            snapshot["elapsed_seconds"] = max(0, round(ended - started))
            return snapshot
