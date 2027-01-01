# -*- coding: utf-8 -*-
"""Offline unit & FastAPI integration tests for BiliScribe AI 测谎仪."""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from biliscribe.agent_engines import (
    AgentEvent,
    AgentRunResult,
    EngineConfig,
    StreamEventParser,
    SubprocessAgentRunner,
    _sanitized_env,
    build_command,
    probe_engine_connection,
)
from biliscribe.lie_detector import (
    AUDIT_OUTPUT_SCHEMA,
    AuditHistoryStore,
    AuditInput,
    AuditJobManager,
    AuditSettingsStore,
    _infer_risk_level,
    build_audit_prompt,
    build_prompt_package,
    parse_audit_output,
    render_report_html,
    render_report_markdown,
)


def _sample_input(**overrides) -> AuditInput:
    base = dict(
        bvid="BV1testAudit123",
        title="彻底颠覆行业！3 分钟带你拆解这款神器的真实表现",
        owner="科技评测君",
        url="https://www.bilibili.com/video/BV1testAudit123/",
        desc="本期实测宣称性能翻倍的新芯片，附公开论文链接。",
        tname="科技",
        pubdate=1735516800,
        duration=210,
        page=1,
        part="正片",
        lan="ai-zh",
        lan_doc="中文（AI）",
        source="ai_subtitle",
        body=[
            {"from": 0.0, "to": 4.2, "content": "各位好，这玩意真的绝了，我觉得今年最爽！"},
            {"from": 4.2, "to": 10.5, "content": "官方宣传它能让任意手机续航直接翻倍，而且完全零发热。"},
            {"from": 10.5, "to": 18.0, "content": "另外他们还引用一篇 2024 年论文说鱼的记忆只有七秒。"},
        ],
    )
    base.update(overrides)
    return AuditInput(**base)


def _sample_json_output() -> str:
    payload = {
        "overview": {
            "risk_level": "high",
            "verdict_title": "含 1 处明确虚假信息与 1 处误导性夸大",
            "summary": "视频将实验室特定低负载续航测试宣传为任意手机翻倍，且“鱼记忆七秒”与动物行为学原始实验矛盾。",
            "methodology_note": "仅核查字幕与文字元信息，未检查视频画面图表。",
        },
        "key_points": [
            {
                "title": "评测产品主打续航与温控",
                "summary": "作者转述厂商续航翻倍与零发热卖点。",
                "timestamp": "00:04",
                "quote": "官方宣传它能让任意手机续航直接翻倍，而且完全零发热。",
            }
        ],
        "claims": [
            {
                "claim_text": "该产品已于 2024 年公开了官方白皮书",
                "source_location": "description",
                "timestamp": "00:04",
                "original_quote": "附公开论文链接",
                "verdict": "supported",
                "one_line_verdict": "官网确实发布了 2024 年技术白皮书。",
                "reasoning": "官网归档页可查到对应发布记录。",
                "context_conditions": "仅说明文件存在，不代表全部性能指标成立。",
                "evidence": [
                    {
                        "title": "Official Whitepaper 2024",
                        "url": "https://example.org/whitepaper-2024",
                        "publisher": "Example Labs",
                        "date": "2024-09-01",
                        "stance": "supports",
                        "excerpt": "Technical Whitepaper v1.0 released.",
                        "chinese_explanation": "官方确实发布了 1.0 版技术白皮书。",
                    }
                ],
            },
            {
                "claim_text": "鱼的记忆只有七秒",
                "source_location": "subtitle",
                "timestamp": "00:10",
                "original_quote": "鱼的记忆只有七秒",
                "verdict": "false_claim",
                "one_line_verdict": "多项鱼类行为学实验证明鱼类记忆远超七秒（可达数天至数月）。",
                "reasoning": "Frontiers in Behavioral Neuroscience 2016 实验显示慈鲷在 12 天后仍保留习得偏好。",
                "context_conditions": "具体时长因物种与学习任务不同而异，但“只有七秒”的全称上限被直接反驳。",
                "evidence": [
                    {
                        "title": "Cichlid memory retention over 12 days",
                        "url": "https://www.frontiersin.org/articles/10.3389/fnbeh.2016.00157/full",
                        "publisher": "Frontiers",
                        "date": "2016-08-18",
                        "stance": "contradicts",
                        "excerpt": "Fish remembered the learned preference after 12 days.",
                        "chinese_explanation": "实验鱼在 12 天后仍记得训练形成的空间偏好。",
                    },
                    {
                        "title": "XSS link must be stripped",
                        "url": "javascript:alert(1)",
                        "publisher": "Bad",
                        "date": "2026-01-01",
                        "stance": "context",
                        "excerpt": "bad link",
                        "chinese_explanation": "非法协议链接应被过滤。",
                    },
                ],
            },
            {
                "claim_text": "能让任意手机续航直接翻倍且完全零发热",
                "source_location": "subtitle",
                "timestamp": "00:04",
                "original_quote": "官方宣传它能让任意手机续航直接翻倍，而且完全零发热。",
                "verdict": "misleading_exaggeration",
                "one_line_verdict": "省略了特定机型与低亮度待机测试前提，“零发热”违背基本热力学常识。",
                "reasoning": "实测数据仅针对特定样机待机场景，外推为任意手机翻倍构成误导性夸大。",
                "context_conditions": "高负载游戏场景下提升有限且存在明显温升。",
                "evidence": [],
            },
        ],
        "allowed_rhetoric": [
            {
                "quote": "这玩意真的绝了，我觉得今年最爽！",
                "timestamp": "00:00",
                "reason_allowed": "创作者个人主观体验与吸引观众的正常情绪修辞，不计入打假。",
            }
        ],
        "transcript_anomalies": [],
    }
    return json.dumps(payload, ensure_ascii=False)


def test_build_command_for_builtin_and_custom_engines(tmp_path):
    fake_bin = tmp_path / ("fake_cli.exe" if sys.platform == "win32" else "fake_cli")
    fake_bin.write_text("", encoding="utf-8")
    prompt_file = tmp_path / "prompt.md"
    schema_file = tmp_path / "schema.json"

    argv_dsh, use_stdin_dsh = build_command(
        EngineConfig(engine_id="dsh", executable=str(fake_bin), profile="headless"),
        prompt_file=prompt_file, schema_file=schema_file, work_dir=tmp_path,
    )
    assert use_stdin_dsh is True
    assert argv_dsh == [str(fake_bin.resolve()), "--profile", "headless", "--json", "-"]

    argv_gemini, use_stdin_gemini = build_command(
        EngineConfig(engine_id="gemini", executable=str(fake_bin), model="gemini-2.5-pro", enable_sandbox=True),
        prompt_file=prompt_file, schema_file=schema_file, work_dir=tmp_path,
    )
    assert use_stdin_gemini is True
    assert "--output-format" in argv_gemini and "stream-json" in argv_gemini
    assert "--sandbox" in argv_gemini
    assert "-m" in argv_gemini and "gemini-2.5-pro" in argv_gemini

    argv_codex, use_stdin_codex = build_command(
        EngineConfig(engine_id="codex", executable=str(fake_bin)),
        prompt_file=prompt_file, schema_file=schema_file, work_dir=tmp_path,
    )
    assert use_stdin_codex is True
    assert argv_codex[1:4] == ["--search", "exec", "--json"]
    assert "--output-schema" in argv_codex and str(schema_file) in argv_codex
    assert "-s" in argv_codex and "read-only" in argv_codex
    assert "--ephemeral" in argv_codex
    assert argv_codex[-1] == "-"

    argv_custom, use_stdin_custom = build_command(
        EngineConfig(
            engine_id="custom",
            custom_command=f'"{fake_bin}" --input "{{prompt_file}}" --schema "{{schema_file}}"',
        ),
        prompt_file=prompt_file, schema_file=schema_file, work_dir=tmp_path,
    )
    assert use_stdin_custom is False
    assert str(prompt_file) in argv_custom
    assert str(schema_file) in argv_custom


def test_stream_event_parser_handles_codex_gemini_and_dsh():
    codex_parser = StreamEventParser("codex")
    evs1 = codex_parser.feed_line(json.dumps({"type": "thread.started", "thread_id": "t1"}))
    evs2 = codex_parser.feed_line(json.dumps({"type": "item.started", "item": {"type": "web_search", "query": "goldfish memory study"}}))
    evs3 = codex_parser.feed_line(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": '{"overview":{}}'}}))
    assert evs1[0].stage == "analyzing"
    assert evs2[0].kind == "tool" and codex_parser.tool_calls == 1
    assert evs3[0].stage == "synthesizing"
    assert codex_parser.final_text() == '{"overview":{}}'

    gemini_parser = StreamEventParser("gemini")
    gemini_parser.feed_line(json.dumps({"type": "init"}))
    gemini_parser.feed_line(json.dumps({"type": "tool_use", "tool_name": "web_search", "parameters": {"query": "test"}}))
    gemini_parser.feed_line(json.dumps({"type": "message", "role": "assistant", "delta": True, "content": '{"ok":'}))
    gemini_parser.feed_line(json.dumps({"type": "message", "role": "assistant", "delta": True, "content": 'true}'}))
    assert gemini_parser.tool_calls == 1
    assert gemini_parser.final_text() == '{"ok":true}'


def test_subprocess_runner_sandbox_env_isolation_and_streaming(tmp_path, monkeypatch):
    monkeypatch.setenv("BILISCRIBE_SECRET_TOKEN", "must-not-leak")
    mock_cli = tmp_path / "mock_agent.py"
    mock_cli.write_text(
        "\n".join([
            "import json, os, sys",
            "prompt = sys.stdin.read()",
            "assert 'BILISCRIBE_SECRET_TOKEN' not in os.environ",
            "assert os.path.basename(os.getcwd()).startswith('biliscribe-audit-')",
            "assert '<untrusted_video_content>' in prompt",
            "print(json.dumps({'type': 'tool_use', 'tool_name': 'web_search', 'parameters': {'query': 'fish memory'}}), flush=True)",
            f"print(json.dumps({{'type': 'result', 'response': {json.dumps(_sample_json_output())}}}), flush=True)",
        ]),
        encoding="utf-8",
    )

    events: list[AgentEvent] = []
    runner = SubprocessAgentRunner()
    cfg = EngineConfig(
        engine_id="custom",
        custom_command=f'"{sys.executable}" "{mock_cli}"',
    )
    prompt, _ = build_audit_prompt(_sample_input(), strictness="balanced")
    res = runner.run(cfg, prompt, AUDIT_OUTPUT_SCHEMA, timeout_seconds=30, on_event=events.append)

    assert res.status == "ok", res.error_message
    assert res.tool_calls == 1
    assert any(ev.kind == "tool" for ev in events)
    assert "false_claim" in res.output_text


def test_subprocess_runner_cancel_terminates_process(tmp_path):
    slow_cli = tmp_path / "slow_agent.py"
    slow_cli.write_text("import time; time.sleep(30)", encoding="utf-8")
    cancel_ev = threading.Event()
    threading.Timer(0.25, cancel_ev.set).start()

    runner = SubprocessAgentRunner()
    cfg = EngineConfig(engine_id="custom", custom_command=f'"{sys.executable}" "{slow_cli}"')
    started = time.monotonic()
    res = runner.run(cfg, "hello", AUDIT_OUTPUT_SCHEMA, timeout_seconds=30, cancel_event=cancel_ev)

    assert res.status == "cancelled"
    assert time.monotonic() - started < 5.0


def test_prompt_rubric_and_explicit_truncation_coverage():
    long_body = [
        {"from": i * 2.0, "to": i * 2.0 + 1.8, "content": f"第 {i} 句长测试内容" * 20}
        for i in range(400)
    ]
    prompt, coverage = build_audit_prompt(_sample_input(body=long_body), strictness="relaxed")
    assert "<untrusted_video_content>" in prompt
    assert "合理修辞与主观观点" in prompt
    assert "宽松" in prompt
    assert coverage["truncated"] is True
    assert coverage["covered_segments"] < coverage["total_segments"]
    assert "后续区间未纳入本次核查" in coverage["note"]

    pkg = build_prompt_package(_sample_input(), strictness="strict")
    assert pkg["filename"].endswith("_ai_audit_prompt.md")
    assert "严格" in pkg["content"]


def test_parse_output_sorting_xss_sanitization_and_markdown_fallback():
    audit_input = _sample_input(
        source="asr",
        provenance={"model": "paraformer-zh", "device": "cpu", "timestamp_source": "asr_vad"},
    )
    _, coverage = build_audit_prompt(audit_input)
    report = parse_audit_output(
        "```json\n" + _sample_json_output() + "\n```",
        audit_input=audit_input,
        engine_id="codex",
        strictness="balanced",
        coverage=coverage,
        duration_seconds=12.4,
        tool_calls=3,
        verify_urls=False,
    )
    assert report["parse_mode"] == "structured"
    # Sorted by risk priority: false_claim -> misleading_exaggeration -> supported
    assert [c["verdict"] for c in report["claims"]] == [
        "false_claim",
        "misleading_exaggeration",
        "supported",
    ]
    # javascript: URL stripped
    false_claim_evs = report["claims"][0]["evidence"]
    assert false_claim_evs[0]["url"].startswith("https://")
    assert false_claim_evs[1]["url"] == ""
    assert report["counts"]["allowed_rhetoric"] == 1
    assert report["counts"]["false_claim"] == 1

    md = render_report_markdown(report)
    assert "机器转写溯源" in md
    assert "已放行的合理修辞与主观观点" in md
    assert "虚假信息" in md

    html_doc = render_report_html(report)
    assert "javascript:alert(1)" not in html_doc
    assert "已放行的合理修辞与主观观点" in html_doc
    assert "含 1 处明确虚假信息与 1 处误导性夸大" in html_doc

    # Fallback when agent returns non-JSON prose
    fallback = parse_audit_output(
        "# 自由研究报告\n\n未输出 JSON，直接给出结论。",
        audit_input=audit_input,
        engine_id="dsh",
        strictness="balanced",
        coverage=coverage,
        duration_seconds=8.0,
        tool_calls=1,
    )
    assert fallback["parse_mode"] == "markdown_fallback"
    assert "自由研究报告" in fallback["raw_markdown"]
    assert "自由研究报告" in render_report_markdown(fallback)
    assert "自由研究报告" in render_report_html(fallback)


def test_history_store_pruning_search_and_path_safety(tmp_path):
    store = AuditHistoryStore(tmp_path / "hist")
    inp = _sample_input()
    _, cov = build_audit_prompt(inp)
    for i in range(7):
        rep = parse_audit_output(
            _sample_json_output(),
            audit_input=_sample_input(title=f"视频样本 {i}", bvid=f"BV1sample00{i}"),
            engine_id="codex",
            strictness="balanced",
            coverage=cov,
            duration_seconds=1.0,
            tool_calls=1,
            report_id=f"rep_000{i}",
            verify_urls=False,
        )
        store.save(rep, max_items=5)
        time.sleep(0.01)

    items = store.list()
    assert len(items) == 5
    assert len(store.list(query="BV1sample006")) == 1
    assert store.get("../secret") is None
    assert store.delete("../secret") is False
    assert store.delete("rep_0006") is True
    assert store.clear() == 4
    assert store.list() == []


def test_web_audit_api_full_lifecycle(tmp_path, monkeypatch):
    import httpx
    import biliscribe.web.server as server

    transport = httpx.MockTransport(lambda req: httpx.Response(200))
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda *a, **kw: real_client(*a, transport=transport, **kw))

    class FakeExtractJobs:
        def get(self, job_id):
            if job_id != "job_ok":
                return None
            return {
                "id": "job_ok",
                "status": "done",
                "results": [
                    {
                        "bvid": "BV1testAudit123",
                        "title": "测试视频标题",
                        "owner": "测试UP",
                        "url": "https://www.bilibili.com/video/BV1testAudit123/",
                        "desc": "测试简介",
                        "pubdate": 1735516800,
                        "duration": 120,
                        "track_results": [
                            {
                                "status": "ok",
                                "page": 1,
                                "lan": "ai-zh",
                                "lan_doc": "中文（AI）",
                                "source": "ai_subtitle",
                                "body": _sample_input().body,
                            },
                            {
                                "status": "error",
                                "page": 2,
                                "lan": "en",
                                "body": [],
                            },
                        ],
                    }
                ],
            }

    class FakeRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds=300, cancel_event=None, on_event=None):
            if on_event:
                on_event(AgentEvent("tool", "researching", "检索原始实验"))
            return AgentRunResult(
                engine_id=config.engine_id,
                command=["fake"],
                status="ok",
                exit_code=0,
                output_text=_sample_json_output(),
                tool_calls=2,
                events_count=3,
                duration_seconds=1.5,
            )

    monkeypatch.setattr(server, "JobManager", lambda: FakeExtractJobs())
    settings_store = AuditSettingsStore(tmp_path / "ai_settings.json")
    history_store = AuditHistoryStore(tmp_path / "history")
    manager = AuditJobManager(
        settings_store=settings_store,
        history_store=history_store,
        runner=FakeRunner(),
    )
    client = TestClient(server.create_app(audit_manager=manager))

    # 1. Settings read & update
    r_get = client.get("/api/audit/settings")
    assert r_get.status_code == 200
    assert r_get.json()["settings"]["enabled_by_default"] is False
    assert [e["id"] for e in r_get.json()["engines"]] == ["agy", "dsh", "gemini", "codex", "custom"]

    r_put = client.put(
        "/api/audit/settings",
        json={"enabled_by_default": True, "engine_id": "dsh", "strictness": "strict", "timeout_seconds": 180},
    )
    assert r_put.status_code == 200
    assert r_put.json()["settings"]["engine_id"] == "dsh"
    assert r_put.json()["settings"]["strictness"] == "strict"

    # 2. Reject failed/empty track
    r_bad = client.post("/api/audit/jobs", json={"extract_job_id": "job_ok", "result_index": 0, "track_index": 1})
    assert r_bad.status_code == 400

    # 3. Zero-CLI prompt package fallback
    r_pkg = client.post("/api/audit/prompt-package", json={"extract_job_id": "job_ok", "result_index": 0, "track_index": 0})
    assert r_pkg.status_code == 200
    assert "<untrusted_video_content>" in r_pkg.json()["content"]

    # 4. Run full audit job & poll to completion
    r_start = client.post(
        "/api/audit/jobs",
        json={"extract_job_id": "job_ok", "result_index": 0, "track_index": 0, "focus_note": "重点查续航"},
    )
    assert r_start.status_code == 200
    audit_id = r_start.json()["audit_id"]

    final = None
    for _ in range(40):
        res = client.get(f"/api/audit/jobs/{audit_id}")
        assert res.status_code == 200
        data = res.json()
        if data["status"] in ("done", "error", "cancelled", "timeout"):
            final = data
            break
        time.sleep(0.05)

    assert final is not None and final["status"] == "done"
    assert final["tool_calls"] == 2
    report_id = final["report_id"]
    assert report_id

    # 5. History list, get, export MD/HTML, delete
    r_hist = client.get("/api/audit/history")
    assert r_hist.status_code == 200
    assert r_hist.json()["total"] == 1

    r_md = client.get(f"/api/audit/history/{report_id}/export?fmt=md")
    assert r_md.status_code == 200
    assert "AI 测谎报告" in r_md.text

    r_html = client.get(f"/api/audit/history/{report_id}/export?fmt=html")
    assert r_html.status_code == 200
    assert "<!DOCTYPE html>" in r_html.text

    r_del = client.delete(f"/api/audit/history/{report_id}")
    assert r_del.status_code == 200
    assert client.get("/api/audit/history").json()["total"] == 0


def test_engine_connection_probe_handles_missing_and_valid_binary():
    missing = probe_engine_connection(EngineConfig(engine_id="codex", executable="definitely_missing_cli_xyz"))
    assert missing["ok"] is False

    valid = probe_engine_connection(EngineConfig(engine_id="custom", custom_command=f'"{sys.executable}"'))
    assert valid["ok"] is True
    assert "Python" in valid["version"]


def test_dsh_read_only_sandbox_env_and_patch_arg_order(tmp_path, monkeypatch):
    monkeypatch.setenv("DSH_PERMISSION_MODE", "workspace-write")
    monkeypatch.setenv("BILISCRIBE_SECRET_KEY", "do-not-pass")

    dsh_env = _sanitized_env("dsh")
    assert dsh_env["DSH_PERMISSION_MODE"] == "read-only"
    assert "BILISCRIBE_SECRET_KEY" not in dsh_env

    # Launcher options like --patch must appear BEFORE `--json -`
    fake_dsh = tmp_path / ("fake_dsh.cmd" if sys.platform == "win32" else "fake_dsh")
    fake_dsh.write_text("", encoding="utf-8")
    argv, use_stdin = build_command(
        EngineConfig(
            engine_id="dsh",
            executable=str(fake_dsh),
            profile="headless",
            extra_args="--patch model=deepseek-chat",
        ),
        prompt_file=tmp_path / "p.md",
        schema_file=tmp_path / "s.json",
        work_dir=tmp_path,
    )
    assert use_stdin is True
    assert argv == [
        str(fake_dsh.resolve()),
        "--profile",
        "headless",
        "--patch",
        "model=deepseek-chat",
        "--json",
        "-",
    ]

    # Real subprocess run with engine_id="dsh" receives DSH_PERMISSION_MODE=read-only
    runner_script = tmp_path / "dsh_env_check.py"
    runner_script.write_text(
        "\n".join([
            "import json, os, sys",
            "_ = sys.stdin.read()",
            "assert os.environ.get('DSH_PERMISSION_MODE') == 'read-only', os.environ.get('DSH_PERMISSION_MODE')",
            "assert 'BILISCRIBE_SECRET_KEY' not in os.environ",
            f"print(json.dumps({{'type': 'text', 'text': {json.dumps(_sample_json_output())}}}), flush=True)",
        ]),
        encoding="utf-8",
    )
    if sys.platform == "win32":
        wrapper = tmp_path / "mock_dsh.cmd"
        wrapper.write_text(f'@echo off\r\n"{sys.executable}" "{runner_script}" %*\r\n', encoding="utf-8")
    else:
        wrapper = tmp_path / "mock_dsh"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{runner_script}" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)

    res = SubprocessAgentRunner().run(
        EngineConfig(engine_id="dsh", executable=str(wrapper), extra_args="--patch model=test"),
        "prompt body",
        AUDIT_OUTPUT_SCHEMA,
        timeout_seconds=30,
    )
    assert res.status == "ok", res.error_message
    assert "false_claim" in res.output_text


def test_stream_event_parser_dsh_events_queries_and_tool_errors():
    parser = StreamEventParser("dsh")

    ev_sess = parser.feed_line(json.dumps({"type": "session", "session_id": "s1"}))
    assert ev_sess[0].stage == "analyzing"

    ev_start = parser.feed_line(json.dumps({"type": "status", "status": "turn_start"}))
    assert ev_start[0].stage == "analyzing"

    ev_think = parser.feed_line(json.dumps({"type": "thinking", "text": "先拆分待核查主张与合理修辞"}))
    assert ev_think[0].kind == "log" and ev_think[0].stage == "analyzing"
    assert "推理分析" in ev_think[0].message

    ev_tool = parser.feed_line(json.dumps({
        "type": "tool_call",
        "tool": "web_search",
        "input": {"queries": ["fish memory 7 seconds", "cichlid memory 12 days"]},
    }))
    assert parser.tool_calls == 1
    assert ev_tool[0].kind == "tool"
    assert ev_tool[0].tool_name == "web_search"
    assert "（web_search）" in ev_tool[0].message
    assert "fish memory 7 seconds / cichlid memory 12 days" in ev_tool[0].message
    assert "{" not in ev_tool[0].message

    # Status after tool call must not regress to analyzing
    ev_step = parser.feed_line(json.dumps({"type": "status", "status": "step_start"}))
    assert ev_step[0].stage == "researching"

    ev_err1 = parser.feed_line(json.dumps({
        "type": "tool_result",
        "tool": "web_search",
        "status": "error",
        "result": "Error: DNS lookup failed",
    }))
    assert parser.tool_errors == 1
    assert "失败" in ev_err1[0].message
    assert "已获取一条外部查证结果" not in ev_err1[0].message

    ev_err2 = parser.feed_line(json.dumps({
        "type": "tool_result",
        "name": "web_fetch",
        "is_error": True,
        "message": "HTTP 403 Forbidden",
    }))
    assert parser.tool_errors == 2
    assert "失败" in ev_err2[0].message

    ev_text1 = parser.feed_line(json.dumps({"type": "text", "text": '{"overview":'}))
    ev_text2 = parser.feed_line(json.dumps({"type": "text", "text": '{"risk_level":"low"}}'}))
    assert any(e.stage == "synthesizing" for e in (ev_text1 + ev_text2))
    assert parser.final_text() == '{"overview":{"risk_level":"low"}}'

    # Degradation notice when all tool calls failed
    inp = _sample_input()
    _, cov = build_audit_prompt(inp)
    report = parse_audit_output(
        _sample_json_output(),
        audit_input=inp,
        engine_id="dsh",
        strictness="balanced",
        coverage=cov,
        duration_seconds=5.0,
        tool_calls=2,
        tool_errors=2,
        verify_urls=False,
    )
    assert report["meta"]["web_search_degraded"] is True
    assert report["meta"]["tool_errors"] == 2
    assert "全部失败" in report["overview"]["methodology_note"]
    assert "全部失败" in render_report_markdown(report)
    assert "联网查证降级提示" in render_report_html(report)


def test_codex_jsonl_error_propagation_and_stage_stability(tmp_path):
    parser = StreamEventParser("codex")
    parser.feed_line(json.dumps({"type": "thread.started", "thread_id": "t1"}))

    # Intermediate planning monologue must NOT jump to synthesizing
    ev_plan = parser.feed_line(json.dumps({
        "type": "item.completed",
        "item": {"type": "agent_message", "text": "我将先联网核查续航翻倍和鱼类记忆两条主张。"},
    }))
    assert ev_plan[0].kind == "log"
    assert ev_plan[0].stage == "analyzing"

    # item.started with empty query + item.completed with query should show query without double counting
    ev_ws_start = parser.feed_line(json.dumps({
        "type": "item.started",
        "item": {"id": "ws_1", "type": "web_search", "query": ""},
    }))
    ev_ws_done = parser.feed_line(json.dumps({
        "type": "item.completed",
        "item": {"id": "ws_1", "type": "web_search", "query": "goldfish memory scientific paper"},
    }))
    assert parser.tool_calls == 1
    assert ev_ws_start[0].kind == "tool" and ev_ws_start[0].stage == "researching"
    assert ev_ws_done[0].kind == "log" and "goldfish memory scientific paper" in ev_ws_done[0].message

    # Non-zero exit with empty stderr must surface JSONL turn.failed / error message
    err_cli = tmp_path / "codex_err.py"
    err_cli.write_text(
        "\n".join([
            "import json, sys",
            "_ = sys.stdin.read()",
            "print(json.dumps({'type': 'error', 'message': 'Model gpt-x is not supported on this account'}), flush=True)",
            "print(json.dumps({'type': 'turn.failed', 'error': {'message': 'Selected model is not enabled for your tier'}}), flush=True)",
            "sys.exit(1)",
        ]),
        encoding="utf-8",
    )
    res = SubprocessAgentRunner().run(
        EngineConfig(engine_id="custom", custom_command=f'"{sys.executable}" "{err_cli}"'),
        "prompt",
        AUDIT_OUTPUT_SCHEMA,
        timeout_seconds=30,
    )
    assert res.status == "error"
    assert res.exit_code == 1
    assert "Selected model is not enabled for your tier" in res.error_message
    assert "进程退出码 1" not in res.error_message


def test_risk_level_monotonic_floor_calibration():
    assert _infer_risk_level({"false_claim": 2, "misleading_exaggeration": 0}, "caution") == "high"
    assert _infer_risk_level({"false_claim": 1}, "low") == "high"
    assert _infer_risk_level({"false_claim": 0, "misleading_exaggeration": 1}, "low") == "caution"
    assert _infer_risk_level({"false_claim": 0, "conflicting_evidence": 1}, "insufficient") == "caution"
    assert _infer_risk_level({"false_claim": 0, "misleading_exaggeration": 2}, "high") == "high"
    assert _infer_risk_level({"false_claim": 0, "misleading_exaggeration": 0, "supported": 2}, "low") == "low"


def test_html_and_markdown_export_asr_provenance_anomalies_and_homepage_flag():
    payload = json.loads(_sample_json_output())
    payload["overview"]["risk_level"] = "caution"  # must be calibrated up to high due to false_claim=1
    payload["claims"][0]["evidence"].append({
        "title": "Example Home",
        "url": "https://example.com/",
        "publisher": "Example",
        "date": "2026-01-01",
        "stance": "context",
        "excerpt": "homepage only",
        "chinese_explanation": "仅站点主页。",
    })
    payload["transcript_anomalies"] = [
        {
            "quote": "鱼的记忆只有七年",
            "timestamp": "00:10",
            "note": "疑似 ASR 将“七秒”识别为“七年”。",
        }
    ]
    audit_input = _sample_input(
        source="asr",
        provenance={"model": "paraformer-zh", "device": "cpu", "timestamp_source": "asr_vad"},
    )
    _, cov = build_audit_prompt(audit_input)
    report = parse_audit_output(
        json.dumps(payload, ensure_ascii=False),
        audit_input=audit_input,
        engine_id="dsh",
        strictness="balanced",
        coverage=cov,
        duration_seconds=6.5,
        tool_calls=2,
        verify_urls=False,
    )

    assert report["overview"]["risk_level"] == "high"
    supported_claim = next(c for c in report["claims"] if c["verdict"] == "supported")
    assert supported_claim["evidence"][0]["is_homepage_only"] is False
    assert supported_claim["evidence"][1]["is_homepage_only"] is True

    md = render_report_markdown(report)
    html_doc = render_report_html(report)
    for rendered in (md, html_doc):
        assert "机器转写溯源" in rendered
        assert "paraformer-zh" in rendered
        assert "cpu" in rendered
        assert "asr_vad" in rendered
        assert "字幕/转写疑误提示" in rendered
        assert "鱼的记忆只有七年" in rendered
        assert "仅站点主页，非具体原文" in rendered


def test_audit_job_manager_concurrent_create_starts_single_worker(tmp_path, monkeypatch):
    import httpx

    transport = httpx.MockTransport(lambda req: httpx.Response(200))
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda *a, **kw: real_client(*a, transport=transport, **kw))

    started_threads: list[threading.Thread] = []
    real_thread_cls = threading.Thread

    class CountingThread(real_thread_cls):
        def start(self):
            started_threads.append(self)
            super().start()

    monkeypatch.setattr("biliscribe.lie_detector.threading.Thread", CountingThread)

    active_runs = 0
    max_concurrent = 0
    run_lock = threading.Lock()

    class SerialCheckRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds=300, cancel_event=None, on_event=None):
            nonlocal active_runs, max_concurrent
            with run_lock:
                active_runs += 1
                max_concurrent = max(max_concurrent, active_runs)
            time.sleep(0.03)
            with run_lock:
                active_runs -= 1
            return AgentRunResult(
                engine_id=config.engine_id,
                command=["fake"],
                status="ok",
                exit_code=0,
                output_text=_sample_json_output(),
                tool_calls=1,
                duration_seconds=0.03,
            )

    manager = AuditJobManager(
        settings_store=AuditSettingsStore(tmp_path / "settings.json"),
        history_store=AuditHistoryStore(tmp_path / "history"),
        runner=SerialCheckRunner(),
    )

    barrier = threading.Barrier(6)
    ids: list[str] = []
    ids_lock = threading.Lock()

    def submit_one():
        barrier.wait()
        aid = manager.create(_sample_input())
        with ids_lock:
            ids.append(aid)

    submitters = [real_thread_cls(target=submit_one) for _ in range(6)]
    for t in submitters:
        t.start()
    for t in submitters:
        t.join(timeout=5)

    assert len(ids) == 6
    assert len(started_threads) == 1

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if all((manager.get(aid) or {}).get("status") == "done" for aid in ids):
            break
        time.sleep(0.05)

    assert all((manager.get(aid) or {}).get("status") == "done" for aid in ids)
    assert max_concurrent == 1


def test_prompt_anti_hallucination_rules_and_three_tier_examples():
    prompt, _ = build_audit_prompt(_sample_input(), strictness="balanced")
    assert '"evidence": []' in prompt
    assert "未获取在线一手页面" in prompt
    assert "严禁填写站点根域名主页" in prompt
    assert "引文逐字锚定" in prompt
    assert "严格收敛 `transcript_anomalies`" in prompt
    assert "三层尺度正反示例" in prompt
    assert "标题疑问句 + 正文实测证伪" in prompt
    assert "复述商家话术 + 无条件背书推荐" in prompt


def test_web_engine_test_endpoint_accepts_profile(tmp_path, monkeypatch):
    import biliscribe.web.server as server

    captured: list[EngineConfig] = []

    def fake_probe(cfg: EngineConfig, timeout_seconds: int = 10):
        captured.append(cfg)
        return {"ok": True, "engine_id": cfg.engine_id, "message": f"profile={cfg.profile}"}

    monkeypatch.setattr("biliscribe.web.audit_api.probe_engine_connection", fake_probe)
    manager = AuditJobManager(
        settings_store=AuditSettingsStore(tmp_path / "ai_settings.json"),
        history_store=AuditHistoryStore(tmp_path / "history"),
    )
    client = TestClient(server.create_app(audit_manager=manager))
    resp = client.post(
        "/api/audit/engines/test",
        json={"engine_id": "dsh", "profile": "custom-headless", "extra_args": "--patch model=deepseek-chat"},
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert captured and captured[0].profile == "custom-headless"


def test_real_asr_provenance_schema_and_html_defense_in_depth():
    from biliscribe.provenance import make_asr_provenance

    real_prov = make_asr_provenance(
        identifier="bilibili:BV1testAudit123:p1",
        source_type="bilibili_audio",
        source={"platform": "bilibili", "bvid": "BV1testAudit123", "aid": 1, "page": 1, "part": "正片"},
        model_id="iic/speech_paraformer-large-vad-punc_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
        requested_device="auto",
        actual_device="cuda:0",
        timestamp_source="paraformer_timestamps",
    )
    audit_input = _sample_input(source="asr", provenance=real_prov)
    _, cov = build_audit_prompt(audit_input)
    report = parse_audit_output(
        _sample_json_output(),
        audit_input=audit_input,
        engine_id="codex",
        strictness="balanced",
        coverage=cov,
        duration_seconds=4.2,
        tool_calls=2,
        verify_urls=False,
    )
    # Tamper persisted report with unsafe URL and None tool_calls to test HTML defense-in-depth
    report["claims"][0]["evidence"].append({
        "title": "Tampered",
        "url": "javascript:alert(2)",
        "publisher": "Bad",
        "date": "",
        "stance": "context",
        "excerpt": "",
        "chinese_explanation": "",
    })
    report["meta"]["tool_calls"] = None
    report["meta"]["tool_errors"] = None

    md = render_report_markdown(report)
    html_doc = render_report_html(report)
    for rendered in (md, html_doc):
        assert "speech_paraformer-large-vad-punc" in rendered
        assert "cuda:0" in rendered
        assert "paraformer_timestamps" in rendered
        assert "模型 unknown" not in rendered
        assert "设备 unknown" not in rendered
    assert "javascript:alert(2)" not in html_doc


def test_unclosed_quote_in_custom_command_does_not_500(tmp_path):
    import biliscribe.web.server as server

    manager = AuditJobManager(
        settings_store=AuditSettingsStore(tmp_path / "ai_settings.json"),
        history_store=AuditHistoryStore(tmp_path / "history"),
    )
    client = TestClient(server.create_app(audit_manager=manager))

    r_put = client.put(
        "/api/audit/settings",
        json={"engines": {"custom": {"custom_command": 'my-cli --flag "unclosed'}}},
    )
    assert r_put.status_code == 200
    custom_engine = next(e for e in r_put.json()["engines"] if e["id"] == "custom")
    assert custom_engine["installed"] is False

    r_get = client.get("/api/audit/settings")
    assert r_get.status_code == 200

    r_test = client.post(
        "/api/audit/engines/test",
        json={"engine_id": "custom", "custom_command": 'my-cli --flag "unclosed'},
    )
    assert r_test.status_code == 200
    assert r_test.json()["ok"] is False
    assert "引号" in r_test.json()["message"]


def test_agy_engine_command_streaming_and_subprocess_envelope(tmp_path):
    fake_agy = tmp_path / ("fake_agy.cmd" if sys.platform == "win32" else "fake_agy")
    fake_agy.write_text("", encoding="utf-8")
    schema_file = tmp_path / "schema.json"
    argv, use_stdin = build_command(
        EngineConfig(
            engine_id="agy",
            executable=str(fake_agy),
            model="gemini-4-neon",
            enable_sandbox=True,
            extra_args="--effort high",
        ),
        prompt_file=tmp_path / "prompt.md",
        schema_file=schema_file,
        work_dir=tmp_path,
    )
    assert use_stdin is True
    assert "--input-format" in argv and "stream-json" in argv
    assert "--output-format" in argv
    assert "--json-schema" in argv and str(schema_file) in argv
    assert "--disable-slash-commands" in argv
    assert "--sandbox" in argv
    assert "--model" in argv and "gemini-4-neon" in argv
    assert "--effort" in argv and "high" in argv

    # StreamEventParser handles real agy NDJSON events & structured_output
    parser = StreamEventParser("agy")
    e_init = parser.feed_line(json.dumps({"event": "init", "conversation_id": "c1"}))
    assert e_init[0].stage == "analyzing" and "Antigravity" in e_init[0].message

    e_act = parser.feed_line(json.dumps({
        "event": "step_update",
        "step_update": {
            "step_index": 2,
            "state": "ACTIVE",
            "step_type": "tool",
            "tool_name": "search_web",
            "tool_info": {"name": "search_web", "parameters": {"query": "goldfish memory"}},
        },
    }))
    e_done = parser.feed_line(json.dumps({
        "event": "step_update",
        "step_update": {
            "step_index": 2,
            "state": "DONE",
            "step_type": "tool",
            "tool_name": "search_web",
            "tool_info": {"name": "search_web", "parameters": {"query": "goldfish memory"}},
        },
    }))
    e_err = parser.feed_line(json.dumps({
        "event": "step_update",
        "step_update": {
            "step_index": 3,
            "state": "ERROR",
            "step_type": "tool",
            "tool_name": "run_command",
            "tool_info": {"name": "run_command", "error": {"message": "permission denied"}},
        },
    }))
    assert parser.tool_calls == 2
    assert parser.tool_errors == 1
    assert e_act[0].kind == "tool" and "goldfish memory" in e_act[0].message
    assert e_done[0].kind == "log"
    assert "失败" in e_err[0].message

    sample_obj = json.loads(_sample_json_output())
    e_res = parser.feed_line(json.dumps({
        "event": "result",
        "result": {"status": "SUCCESS", "response": "", "structured_output": sample_obj},
    }))
    assert e_res[0].stage == "synthesizing"
    assert json.loads(parser.final_text())["overview"]["risk_level"] == "high"

    # SubprocessAgentRunner wraps prompt as stream-json user message envelope for agy
    script = tmp_path / "mock_agy.py"
    script.write_text(
        "\n".join([
            "import json, sys",
            "msg = json.loads(sys.stdin.readline())",
            "assert msg['event'] == 'user'",
            "assert '<untrusted_video_content>' in msg['message']['content']",
            f"print(json.dumps({{'event': 'result', 'result': {{'status': 'SUCCESS', 'structured_output': {repr(sample_obj)}}}}}, ensure_ascii=False), flush=True)",
        ]),
        encoding="utf-8",
    )
    if sys.platform == "win32":
        wrapper = tmp_path / "mock_agy.cmd"
        wrapper.write_text(f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    else:
        wrapper = tmp_path / "mock_agy"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)

    prompt, _ = build_audit_prompt(_sample_input(), strictness="balanced")
    res = SubprocessAgentRunner().run(
        EngineConfig(engine_id="agy", executable=str(wrapper)),
        prompt,
        AUDIT_OUTPUT_SCHEMA,
        timeout_seconds=30,
    )
    assert res.status == "ok", res.error_message
    assert "false_claim" in res.output_text


def test_subprocess_runner_ignores_windows_temp_cleanup_errors(tmp_path, monkeypatch):
    """P0-2: TemporaryDirectory cleanup PermissionError must never destroy completed results."""
    import tempfile
    import biliscribe.agent_engines as ae

    captured_kwargs: list[dict] = []
    real_tempdir = tempfile.TemporaryDirectory

    class SpyTempDir:
        def __init__(self, *args, **kwargs):
            captured_kwargs.append(kwargs)
            self._inner = real_tempdir(*args, **kwargs)

        def __enter__(self):
            return self._inner.__enter__()

        def __exit__(self, exc_type, exc, tb):
            # Verify ignore_cleanup_errors=True was passed so WinError 32 cannot crash
            return self._inner.__exit__(exc_type, exc, tb)

    monkeypatch.setattr(ae.tempfile, "TemporaryDirectory", SpyTempDir)

    mock_cli = tmp_path / "ok_agent.py"
    mock_cli.write_text(
        "\n".join([
            "import json, sys",
            "_ = sys.stdin.read()",
            f"print(json.dumps({{'type': 'result', 'response': {json.dumps(_sample_json_output())}}}), flush=True)",
        ]),
        encoding="utf-8",
    )
    res = SubprocessAgentRunner().run(
        EngineConfig(engine_id="custom", custom_command=f'"{sys.executable}" "{mock_cli}"'),
        "prompt",
        AUDIT_OUTPUT_SCHEMA,
        timeout_seconds=30,
    )
    assert res.status == "ok", res.error_message
    assert captured_kwargs and captured_kwargs[0].get("ignore_cleanup_errors") is True


def test_dsh_turn_end_without_output_and_nested_json_error_and_probe_validation():
    # 1) dsh turn_end before any output must not falsely claim "本轮深度核查已完成"
    parser = StreamEventParser("dsh")
    ev_end = parser.feed_line(json.dumps({"type": "status", "status": "turn_end"}))
    assert ev_end[0].stage != "synthesizing"
    assert "本轮深度核查已完成" not in ev_end[0].message

    # 2) Nested JSON error extracts concise message instead of raw truncated JSON
    ev_err = parser.feed_line(json.dumps({
        "type": "error",
        "message": 'HTTP 403: {"error":{"message":"Insufficient Balance","type":"invalid_request_error"}}',
    }))
    assert ev_err[0].kind == "error"
    assert "Insufficient Balance" in parser.last_error
    assert '{"error":' not in parser.last_error

    # 3) probe_engine_connection checks extra_args quoting for builtin engines & gives honest success wording
    bad_extra = probe_engine_connection(
        EngineConfig(engine_id="codex", executable=sys.executable, extra_args='--flag "unclosed')
    )
    assert bad_extra["ok"] is False
    assert "引号" in bad_extra["message"]

    ok_probe = probe_engine_connection(
        EngineConfig(engine_id="custom", custom_command=f'"{sys.executable}"')
    )
    assert ok_probe["ok"] is True
    assert "仅校验启动" in ok_probe["message"]
    assert "未消耗额度" in ok_probe["message"]


def test_web_status_asr_enabled_quick_mode_and_manual_provenance(tmp_path, monkeypatch):
    import biliscribe.web.server as server

    nav_calls = []

    def fake_login_status():
        nav_calls.append(1)
        return {"logged_in": True, "uname": "MockTester", "expires": 9999999999}

    monkeypatch.setattr(server, "login_status", fake_login_status)
    monkeypatch.setattr(server, "load_credentials", lambda: {"uname": "MockTester", "expires": 9999999999, "cookies": {}})
    monkeypatch.setenv("BILISCRIBE_ASR_ENABLED", "false")

    captured_inputs: list[AuditInput] = []

    class CaptureRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds=300, cancel_event=None, on_event=None):
            return AgentRunResult(
                engine_id=config.engine_id,
                command=["fake"],
                status="ok",
                exit_code=0,
                output_text=_sample_json_output(),
                tool_calls=1,
                duration_seconds=0.5,
            )

    manager = AuditJobManager(
        settings_store=AuditSettingsStore(tmp_path / "ai_settings.json"),
        history_store=AuditHistoryStore(tmp_path / "history"),
        runner=CaptureRunner(),
    )
    orig_create = manager.create

    def spy_create(audit_input, **kwargs):
        captured_inputs.append(audit_input)
        return orig_create(audit_input, **kwargs)

    manager.create = spy_create  # type: ignore[method-assign]
    client = TestClient(server.create_app(audit_manager=manager))

    # quick=1 does not block on login_status() and reports asr_enabled=False
    r_quick = client.get("/api/status?quick=1")
    assert r_quick.status_code == 200
    assert r_quick.json()["asr_enabled"] is False
    assert r_quick.json()["verifying"] is True
    assert len(nav_calls) == 0

    # full status calls login_status once, second call hits short cache
    r_full1 = client.get("/api/status")
    assert r_full1.status_code == 200
    assert r_full1.json()["logged_in"] is True
    assert r_full1.json()["asr_enabled"] is False
    assert len(nav_calls) == 1

    monkeypatch.setenv("BILISCRIBE_ASR_ENABLED", "true")
    r_full2 = client.get("/api/status")
    assert r_full2.json()["asr_enabled"] is True
    assert len(nav_calls) == 1

    # ManualTrackPayload preserves provenance
    prov = {"model_id": "paraformer-zh", "actual_device": "cuda", "timestamp_source": "paraformer_sentence_info"}
    r_manual = client.post(
        "/api/audit/jobs",
        json={
            "manual": {
                "bvid": "BV1testAudit123",
                "title": "手动核查ASR",
                "source": "asr",
                "provenance": prov,
                "body": [{"from": 0.0, "to": 2.0, "content": "测试句子"}],
            }
        },
    )
    assert r_manual.status_code == 200
    assert captured_inputs and captured_inputs[0].provenance == prov


def test_long_video_transcript_preview_aligns_with_covered_segments():
    # 2000 short lines stay well within MAX_TRANSCRIPT_CHARS (85000), must not be truncated at 1500
    body = [
        {"from": float(i), "to": float(i) + 0.8, "content": f"句{i}"}
        for i in range(2000)
    ]
    inp = _sample_input(body=body)
    _, cov = build_audit_prompt(inp)
    assert cov["covered_segments"] == 2000

    report = parse_audit_output(
        _sample_json_output(),
        audit_input=inp,
        engine_id="codex",
        strictness="balanced",
        coverage=cov,
        duration_seconds=1.0,
        tool_calls=1,
        verify_urls=False,
    )
    assert len(report["transcript"]) == 2000
    assert report["transcript"][-1]["index"] == 2000


def test_frontend_static_regression_contracts():
    static_dir = Path(__file__).resolve().parent.parent / "biliscribe" / "web" / "static"
    js = (static_dir / "audit.js").read_text(encoding="utf-8")
    css = (static_dir / "audit.css").read_text(encoding="utf-8")
    html_src = (static_dir / "index.html").read_text(encoding="utf-8")

    # P0-1: distinguish API error vs terminal job status & render persistent inline error card
    assert "(!j.status && j.error)" in js
    assert "renderAuditErrorStage" in js
    assert "errRetryBtn" in js
    assert "errOpenSettingsBtn" in js
    assert "errCopyPkgBtn" in js

    # P1-5 & P1-6: asr_enabled sync and authChecking state
    assert "syncAsrServerState" in js
    assert "authChecking" in js

    # P1-7: verdict_title as serif quote, inline code rendering, zero-count allowed_rhetoric silence
    assert "var thesisQuoteText = rawTitle || rawSummary" in js
    assert "renderInlineCode" in js
    assert "var rhetoricHtml = allowed.length" in js

    # P1-8: backdrop blur, mobile AI label, dual-icon spin-in
    assert "backdrop-filter: blur(6px)" in css
    assert "themeIconSpinInDark" in css
    assert "ai-lbl-short" in html_src

    # Option A two-page editorial workbench contracts
    assert 'id="pageSwitch"' in html_src
    assert 'id="mobilePageSwitchWrap"' in html_src
    assert "isDualPageReportActive" in js
    assert "renderOverviewPage" in js
    assert "renderClaimsPage" in js
    assert "ov.thesis_statement" in js
    assert ".editorial-card" in css
    assert ".editorial-card::before" not in css
    assert ".thesis-spotlight" in css
    assert ".claims-list-panel" in css


def test_thesis_statement_parsing_and_legacy_report_compatibility():
    inp = _sample_input()
    _, cov = build_audit_prompt(inp)

    # 1) New report with explicit thesis_statement
    with_thesis = json.loads(_sample_json_output())
    with_thesis["overview"]["thesis_statement"] = "该产品能让任意手机续航翻倍且完全零发热。"
    rep_new = parse_audit_output(
        json.dumps(with_thesis, ensure_ascii=False),
        audit_input=inp,
        engine_id="codex",
        strictness="balanced",
        coverage=cov,
        duration_seconds=2.0,
        tool_calls=2,
        verify_urls=False,
    )
    assert rep_new["overview"]["thesis_statement"] == "该产品能让任意手机续航翻倍且完全零发热。"
    assert "视频核心主张" in render_report_markdown(rep_new)
    assert "该产品能让任意手机续航翻倍且完全零发热。" in render_report_html(rep_new)

    # 2) Legacy report missing thesis_statement and key_points remains valid and exports cleanly
    legacy_payload = json.loads(_sample_json_output())
    legacy_payload.pop("key_points", None)
    rep_legacy = parse_audit_output(
        json.dumps(legacy_payload, ensure_ascii=False),
        audit_input=inp,
        engine_id="codex",
        strictness="balanced",
        coverage=cov,
        duration_seconds=2.0,
        tool_calls=2,
        verify_urls=False,
    )
    assert rep_legacy["overview"]["thesis_statement"] == ""
    assert rep_legacy["key_points"] == []
    assert "视频核心主张" not in render_report_markdown(rep_legacy)
    assert "含 1 处明确虚假信息与 1 处误导性夸大" in render_report_html(rep_legacy)


def test_google_redirect_url_resolution_and_source_attribution(tmp_path, monkeypatch):
    import socket
    import httpx
    from biliscribe import lie_detector as ld

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))],
    )

    redirect_article = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQ_ARTICLE"
    redirect_home = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQ_HOME"
    redirect_fail = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQ_FAIL"
    target_article = "https://www.yolegroup.com/product/report/china-wfe-2026/"
    target_home = "https://example.org/"

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == redirect_article:
            if request.method == "HEAD":
                return httpx.Response(405)
            return httpx.Response(302, headers={"Location": target_article})
        if url == redirect_home:
            return httpx.Response(302, headers={"Location": target_home})
        if url == redirect_fail:
            raise httpx.ConnectTimeout("timeout")
        return httpx.Response(200)

    transport = httpx.MockTransport(handler)
    real_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", fake_client)

    assert ld._is_google_redirect_url(redirect_article) is True
    assert ld._is_google_redirect_url(target_article) is False
    assert ld._resolve_redirect_url(redirect_article) == target_article
    assert ld._resolve_redirect_url(redirect_fail) == redirect_fail

    inp = _sample_input()
    _, cov = build_audit_prompt(inp)
    payload = json.loads(_sample_json_output())
    payload["claims"][0]["evidence"] = [
        {
            "title": "Yole WFE Report",
            "url": redirect_article,
            "publisher": "Yole Group",
            "date": "2026",
            "stance": "refutes",
            "excerpt": "Sample excerpt.",
            "chinese_explanation": "示例释义。",
        },
        {
            "title": "Homepage",
            "url": redirect_home,
            "publisher": "",
            "date": "",
            "stance": "context",
            "excerpt": "Home excerpt.",
            "chinese_explanation": "主页释义。",
        },
    ]

    rep = parse_audit_output(
        json.dumps(payload, ensure_ascii=False),
        audit_input=inp,
        engine_id="gemini",
        strictness="balanced",
        coverage=cov,
        duration_seconds=1.0,
        tool_calls=1,
    )
    target_claim_text = payload["claims"][0]["claim_text"]
    target_claim = next(c for c in rep["claims"] if c["claim_text"] == target_claim_text)
    evs = target_claim["evidence"]
    assert evs[0]["url"] == target_article
    assert evs[0]["is_homepage_only"] is False
    assert evs[1]["url"] == target_home
    assert evs[1]["is_homepage_only"] is True

    md = render_report_markdown(rep)
    assert f"[Yole WFE Report]({target_article})" in md
    assert "<sub>出处：Yole Group · yolegroup.com</sub>" in md

    html_doc = render_report_html(rep)
    assert f'href="{target_article}"' in html_doc
    assert '<div class="ev-source">出处：Yole Group · yolegroup.com</div>' in html_doc

    # Verify AuditHistoryStore.get() lazily resolves and persists legacy redirect URLs
    store = AuditHistoryStore(directory=tmp_path)
    legacy_rep = json.loads(json.dumps(rep))
    legacy_rep["id"] = "rep_legacy_redirect"
    legacy_claim = next(c for c in legacy_rep["claims"] if c["claim_text"] == target_claim_text)
    legacy_claim["evidence"][0]["url"] = redirect_article
    legacy_claim["evidence"][0].pop("url_check", None)
    store.save(legacy_rep)

    loaded = store.get("rep_legacy_redirect")
    assert loaded is not None
    loaded_claim = next(c for c in loaded["claims"] if c["claim_text"] == target_claim_text)
    assert loaded_claim["evidence"][0]["url"] == target_article
    persisted = json.loads((tmp_path / "rep_legacy_redirect.json").read_text(encoding="utf-8"))
    persisted_claim = next(c for c in persisted["claims"] if c["claim_text"] == target_claim_text)
    assert persisted_claim["evidence"][0]["url"] == target_article


def test_url_verification_multi_angle_retries(monkeypatch):
    import socket
    import httpx
    from biliscribe import lie_detector as ld

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))],
    )

    redir_429_ok = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/R_429_OK"
    redir_429_exhaust = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/R_429_EXHAUST"
    redir_403_waf = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/R_403_WAF"
    redir_404_dead = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/R_404_DEAD"
    redir_timeout_target = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/R_TIMEOUT_TARGET"

    url_429_ok = "https://www.example.com/retry-ok"
    url_429_exhaust = "https://www.example.com/always-429"
    url_403_waf = "https://www.yolegroup.com/report/2026"
    url_404_dead = "https://www.example.com/missing-page"
    url_timeout_target = "https://www.example.com/slow-page"

    counters = {"429_ok": 0, "429_exhaust": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if u == redir_429_ok:
            return httpx.Response(302, headers={"Location": url_429_ok})
        if u == url_429_ok:
            counters["429_ok"] += 1
            if counters["429_ok"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0.01"})
            return httpx.Response(200)

        if u == redir_429_exhaust:
            return httpx.Response(302, headers={"Location": url_429_exhaust})
        if u == url_429_exhaust:
            counters["429_exhaust"] += 1
            return httpx.Response(429, headers={"Retry-After": "0.01"})

        if u == redir_403_waf:
            return httpx.Response(302, headers={"Location": url_403_waf})
        if u == url_403_waf:
            return httpx.Response(403)

        if u == redir_404_dead:
            return httpx.Response(302, headers={"Location": url_404_dead})
        if u == url_404_dead:
            return httpx.Response(404)

        if u == redir_timeout_target:
            return httpx.Response(302, headers={"Location": url_timeout_target})
        if u == url_timeout_target:
            raise httpx.ConnectTimeout("target timeout")

        return httpx.Response(200)

    transport = httpx.MockTransport(handler)
    real_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", fake_client)
    sleeps: list[float] = []
    noop_sleep = lambda s: sleeps.append(s)

    # 1) 429 with Retry-After recovers on retry
    res_ok = ld._resolve_and_verify_url(redir_429_ok, sleep_fn=noop_sleep)
    assert res_ok["url"] == url_429_ok
    assert res_ok["domain"] == "example.com"
    assert res_ok["url_status"] == 200
    assert res_ok["url_check"] == "ok"
    assert res_ok["is_not_found"] is False

    # 2) Exhausted 429 still preserves resolved real URL & domain, not mislabeled 404
    res_429 = ld._resolve_and_verify_url(redir_429_exhaust, max_retries=1, sleep_fn=noop_sleep)
    assert res_429["url"] == url_429_exhaust
    assert res_429["domain"] == "example.com"
    assert res_429["url_status"] == 429
    assert res_429["url_check"] == "rate_limited"
    assert res_429["is_not_found"] is False

    # 3) 403 WAF is marked blocked, not 404
    res_403 = ld._resolve_and_verify_url(redir_403_waf, sleep_fn=noop_sleep)
    assert res_403["url"] == url_403_waf
    assert res_403["domain"] == "yolegroup.com"
    assert res_403["url_status"] == 403
    assert res_403["url_check"] == "blocked"
    assert res_403["is_not_found"] is False

    # 4) 404 is marked not_found
    res_404 = ld._resolve_and_verify_url(redir_404_dead, sleep_fn=noop_sleep)
    assert res_404["url"] == url_404_dead
    assert res_404["url_status"] == 404
    assert res_404["url_check"] == "not_found"
    assert res_404["is_not_found"] is True

    # 5) Target timeout after Google redirect still preserves real URL
    res_to = ld._resolve_and_verify_url(redir_timeout_target, max_retries=1, sleep_fn=noop_sleep)
    assert res_to["url"] == url_timeout_target
    assert res_to["domain"] == "example.com"
    assert res_to["url_check"] == "timeout"
    assert res_to["is_not_found"] is False


def test_review_fixes_ssrf_non_redirect_and_quote_verification(tmp_path, monkeypatch):
    import socket
    import httpx
    from biliscribe import lie_detector as ld

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))],
    )

    probed_urls: list[str] = []
    expired_redir = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/EXPIRED_404"
    ordinary_404 = "https://www.example.com/fake-codex-page"
    ssrf_redirect = "https://www.example.com/redir-to-local"

    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        probed_urls.append(u)
        if u == expired_redir:
            return httpx.Response(404)
        if u == ordinary_404:
            return httpx.Response(404)
        if u == ssrf_redirect:
            return httpx.Response(302, headers={"Location": "http://127.0.0.1:8765/internal"})
        return httpx.Response(200)

    transport = httpx.MockTransport(handler)
    real_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", fake_client)

    # 1) SSRF direct & redirect blocking
    assert ld._is_safe_public_probe_url("http://127.0.0.1:8765/api") is False
    assert ld._is_safe_public_probe_url("http://localhost:8000/") is False
    assert ld._is_safe_public_probe_url("http://192.168.1.10/admin") is False
    assert ld._is_safe_public_probe_url("http://169.254.169.254/latest/meta-data/") is False
    assert ld._is_safe_public_probe_url("http://198.18.0.168/") is False
    assert ld._is_safe_public_probe_url("http://[2001:2::1d]/") is False

    # 1b) Public domain resolved via proxy TUN Fake-IP (198.18.0.0/15, 2001:2::/48) is allowed,
    #     while DNS resolution to real private/loopback IPs stays blocked.
    with monkeypatch.context() as mp:
        mp.setattr(
            socket,
            "getaddrinfo",
            lambda *args, **kwargs: [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("198.18.0.168", 0)),
                (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:2::1d", 0)),
            ],
        )
        assert ld._is_safe_public_probe_url("https://www.example.com/article") is True

        mp.setattr(
            socket,
            "getaddrinfo",
            lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))],
        )
        assert ld._is_safe_public_probe_url("https://evil.example.com/") is False

    ssrf_res = ld._resolve_and_verify_url(ssrf_redirect)
    assert ssrf_res["url_check"] == "blocked_ssrf"
    assert not any("127.0.0.1" in u for u in probed_urls)

    # 2) Non-Google ordinary URL (e.g., codex/dsh) is verified when verify_urls=True
    inp = _sample_input()
    _, cov = build_audit_prompt(inp)
    payload = json.loads(_sample_json_output())
    # Claim 0: match real subtitle quote; Claim 1: fabricated quote
    payload["claims"][0]["source_location"] = "subtitle"
    payload["claims"][0]["original_quote"] = inp.body[0]["content"]
    payload["claims"][0]["evidence"] = [
        {
            "title": "Fake Codex Link",
            "url": ordinary_404,
            "publisher": "Example",
            "date": "2026",
            "stance": "refutes",
            "excerpt": "Excerpt",
            "chinese_explanation": "释义",
        }
    ]
    payload["claims"][1]["original_quote"] = "这是一句原字幕里完全不存在的捏造台词"
    payload["claims"][1]["evidence"] = []

    rep = parse_audit_output(
        json.dumps(payload, ensure_ascii=False),
        audit_input=inp,
        engine_id="codex",
        strictness="balanced",
        coverage=cov,
        duration_seconds=1.0,
        tool_calls=1,
        verify_urls=True,
    )
    c0 = next(c for c in rep["claims"] if c["claim_text"] == payload["claims"][0]["claim_text"])
    c1 = next(c for c in rep["claims"] if c["claim_text"] == payload["claims"][1]["claim_text"])
    assert c0["quote_verified"] is True
    assert c1["quote_verified"] is False
    assert c0["evidence"][0]["url_check"] == "not_found"
    assert c0["evidence"][0]["is_not_found"] is True

    # 3) Expired Google redirect (404, resolved == orig) still persists url_check/is_not_found
    store = AuditHistoryStore(directory=tmp_path)
    hist_rep = json.loads(json.dumps(rep))
    hist_rep["id"] = "rep_expired_redir"
    hist_c0 = next(c for c in hist_rep["claims"] if c["claim_text"] == payload["claims"][0]["claim_text"])
    hist_c0["evidence"][0] = {
        "title": "Expired Redirect",
        "url": expired_redir,
        "publisher": "Google",
        "date": "2026",
    }
    store.save(hist_rep)

    probed_urls.clear()
    loaded = store.get("rep_expired_redir")
    assert loaded is not None
    loaded_c0 = next(c for c in loaded["claims"] if c["claim_text"] == payload["claims"][0]["claim_text"])
    assert loaded_c0["evidence"][0]["url"] == expired_redir
    assert loaded_c0["evidence"][0]["url_check"] == "not_found"
    assert loaded_c0["evidence"][0]["is_not_found"] is True

    # Second load must NOT re-probe the persisted 404 redirect
    probed_urls.clear()
    loaded2 = store.get("rep_expired_redir")
    assert loaded2 is not None
    assert probed_urls == []


def test_audit_trace_persistence_sanitization_truncation_and_error_stage(tmp_path, monkeypatch):
    from biliscribe import lie_detector as ld
    from biliscribe.agent_engines import AgentEvent, AgentRunResult

    monkeypatch.setattr(ld, "_resolve_report_redirect_urls", lambda report, **kw: report)

    class TraceRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds, cancel_event, on_event):
            # Emit > 85 events, with the sensitive cookie/token event at the end so it stays inside the kept 80 items
            for i in range(86):
                on_event(AgentEvent("log", "researching", f"检索进度 #{i}：量子电池固态电解质参数"))
            on_event(AgentEvent("tool", "researching", "检索 SESSDATA=secret_cookie_123 Bearer sk-secret-token-999999999", tool_name="search_web"))
            return AgentRunResult(
                status="ok",
                engine_id=config.engine_id,
                command=["codex"],
                exit_code=0,
                output_text=_sample_json_output(),
                tool_calls=3,
                tool_errors=1,
                duration_seconds=1.25,
            )

    settings_store = AuditSettingsStore(tmp_path / "ai_settings.json")
    history_store = AuditHistoryStore(tmp_path / "history")
    manager = AuditJobManager(
        settings_store=settings_store,
        history_store=history_store,
        runner=TraceRunner(),
    )

    audit_id = manager.create(_sample_input(), engine_id="codex", strictness="balanced")
    deadline = time.time() + 5.0
    job = None
    while time.time() < deadline:
        job = manager.get(audit_id)
        if job and job["status"] in ("done", "error", "timeout", "cancelled"):
            break
        time.sleep(0.02)

    assert job is not None
    assert job["status"] == "done"
    report_id = job["report_id"]
    assert report_id

    # Verify trace was written to disk JSON and preserved intact by AuditHistoryStore.get()
    raw_disk = json.loads((tmp_path / "history" / f"{report_id}.json").read_text(encoding="utf-8"))
    assert "trace" in raw_disk["meta"]

    loaded = history_store.get(report_id)
    assert loaded is not None
    trace = loaded["meta"]["trace"]
    assert [s["key"] for s in trace["stages"]] == ["prompt_prepare", "engine_execution", "parse_and_verify"]
    assert all(isinstance(s["duration_seconds"], (int, float)) and s["duration_seconds"] >= 0 for s in trace["stages"])
    assert trace["total_duration_seconds"] >= 1.25
    assert trace["tool_calls"] == 3
    assert trace["tool_errors"] == 1
    assert len(trace["activities"]) == 80
    assert trace["activities_truncated"] is True
    assert trace["activities_total"] >= 87

    trace_dump = json.dumps(trace, ensure_ascii=False)
    assert "[REDACTED]" in trace_dump
    assert "secret_cookie_123" not in trace_dump
    assert "sk-secret-token-999999999" not in trace_dump

    # Error stage attribution when engine fails
    class FailingRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds, cancel_event, on_event):
            return AgentRunResult(
                status="error",
                engine_id=config.engine_id,
                command=["codex"],
                exit_code=1,
                output_text="",
                error_message="429 rate limit exceeded",
                duration_seconds=0.42,
            )

    fail_manager = AuditJobManager(
        settings_store=settings_store,
        history_store=history_store,
        runner=FailingRunner(),
    )
    fail_id = fail_manager.create(_sample_input(), engine_id="codex", strictness="balanced")
    deadline = time.time() + 5.0
    fail_job = None
    while time.time() < deadline:
        fail_job = fail_manager.get(fail_id)
        if fail_job and fail_job["status"] in ("done", "error", "timeout", "cancelled"):
            break
        time.sleep(0.02)
    assert fail_job is not None
    assert fail_job["status"] == "error"
    assert fail_job["error_stage"] == "engine_execution"
    assert fail_job["error_stage_label"] == "引擎执行"
    assert [s["key"] for s in fail_job["stage_durations"]] == ["prompt_prepare", "engine_execution"]

    # Legacy report without meta.trace loads cleanly without fabricating an empty trace shell
    legacy = json.loads(json.dumps(loaded))
    legacy["id"] = "rep_legacy_no_trace"
    legacy["meta"].pop("trace", None)
    history_store.save(legacy)
    legacy_loaded = history_store.get("rep_legacy_no_trace")
    assert legacy_loaded is not None
    assert "trace" not in legacy_loaded["meta"]



