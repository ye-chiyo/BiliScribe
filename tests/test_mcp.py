# -*- coding: utf-8 -*-
import asyncio
import json
from pathlib import Path

import pytest

mcp_sdk = pytest.importorskip("mcp")
from biliscribe import mcp_server
from biliscribe.exports import write_asr_exports


def test_mcp_registers_expected_tools():
    tools = asyncio.run(mcp_server.mcp.list_tools())
    assert {tool.name for tool in tools} == {
        "get_capabilities",
        "extract_subtitles",
        "transcribe_local_audio",
        "build_audit_package",
        "list_audit_history",
        "get_audit_report",
    }


def test_capabilities_are_available_over_mcp(monkeypatch):
    import sys

    monkeypatch.delitem(sys.modules, "torch", raising=False)
    monkeypatch.delitem(sys.modules, "funasr", raising=False)
    response = asyncio.run(mcp_server.mcp.call_tool("get_capabilities", {}))
    payload = json.loads(response[0].text)
    assert payload["bilibili_audio_download"] is False
    assert payload["audit_cli_execution"] is False
    assert "credentials_present" in payload
    assert payload["login_status"] == "not_checked"
    assert "logged_in" not in payload
    assert "cuda_available" in payload
    assert "torch_available" in payload
    assert "torch" not in sys.modules
    assert "funasr" not in sys.modules
    assert payload["max_audio_mb"] > 0


@pytest.mark.parametrize("formats", [[], ["md", "bogus"], ["md", ""]])
def test_extract_tool_rejects_invalid_formats_before_credentials(
        formats, monkeypatch):
    monkeypatch.setattr(
        mcp_server, "load_credentials",
        lambda: (_ for _ in ()).throw(AssertionError("非法格式不得读取凭证")),
    )

    with pytest.raises(Exception, match="invalid_format"):
        asyncio.run(mcp_server.mcp.call_tool(
            "extract_subtitles",
            {"url": "https://www.bilibili.com/video/BV11gYd6UEPv/",
             "formats": formats},
        ))


@pytest.mark.parametrize("output_format", ["", "bogus", "srt,bogus"])
def test_transcribe_tool_rejects_invalid_export_format_before_audio(
        output_format, monkeypatch):
    monkeypatch.setattr(mcp_server, "ASR_ENABLED", True)
    monkeypatch.setattr(
        mcp_server, "_audio_path",
        lambda path: (_ for _ in ()).throw(AssertionError("非法格式不得读取音频")),
    )

    with pytest.raises(Exception, match="invalid_format"):
        asyncio.run(mcp_server.mcp.call_tool(
            "transcribe_local_audio",
            {"audio_path": "unused.mp3", "output_format": output_format},
        ))


def test_extract_tool_reports_malformed_body_reason(tmp_path, monkeypatch):
    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def nav(self):
            return {"isLogin": True}

        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123,
                "title": "mock", "owner": "UP",
                "pages": [{"page": 1, "cid": 101, "part": "正片"}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            return [{
                "lan": "ai-zh", "lan_doc": "中文",
                "subtitle_url": "https://aisubtitle.hdslb.com/mock",
            }]

        def fetch_subtitle(self, url, bvid):
            return {"not": "segments"}

        def polite_sleep(self):
            pass

    monkeypatch.setattr(mcp_server, "load_credentials", lambda: True)
    monkeypatch.setattr(mcp_server, "get_client", Client)

    with pytest.raises(Exception, match="subtitle_parse_error"):
        asyncio.run(mcp_server.mcp.call_tool(
            "extract_subtitles",
            {"url": "https://www.bilibili.com/video/BV11gYd6UEPv/",
             "formats": ["json"], "output_dir": str(tmp_path)},
        ))


def test_shared_asr_export_uses_a_new_name_instead_of_overwriting(tmp_path):
    provenance = {"schema": "biliscribe.asr-provenance", "schema_version": 1}
    first = write_asr_exports(
        tmp_path, "meeting.asr", ["txt"],
        [{"from": 1, "to": 2, "content": "first"}], {}, provenance,
    )[0]
    second = write_asr_exports(
        tmp_path, "meeting.asr", ["txt"],
        [{"from": 1, "to": 2, "content": "second"}], {}, provenance,
    )[0]

    assert Path(first["path"]).name == "meeting.asr.txt"
    assert Path(second["path"]).name == "meeting.asr.2.txt"
    assert Path(first["path"]).read_text(encoding="utf-8") == "first"
    assert Path(second["path"]).read_text(encoding="utf-8") == "second"
    assert Path(first["provenance_path"]).name == "meeting.asr.txt.provenance.json"
    assert Path(second["provenance_path"]).name == "meeting.asr.2.txt.provenance.json"


def test_audio_allowlist_checks_resolved_file(tmp_path, monkeypatch):
    allowed = tmp_path / "allowed"
    denied = tmp_path / "elsewhere"
    allowed.mkdir()
    denied.mkdir()
    audio = allowed / "voice.mp3"
    audio.write_bytes(b"test")
    denied_audio = denied / "voice.mp3"
    denied_audio.write_bytes(b"test")
    monkeypatch.setenv("BILISCRIBE_MCP_AUDIO_DIRS", str(allowed))
    assert mcp_server._audio_path(str(audio)) == audio.resolve()
    with pytest.raises(ValueError, match="不在允许目录"):
        mcp_server._audio_path(str(denied_audio))


def test_build_audit_package_returns_untrusted_boundary_without_spawning_cli(monkeypatch):
    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def nav(self):
            return {"isLogin": True}

        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv",
                "aid": 123,
                "title": "芯片架构测试视频",
                "owner": "测试UP",
                "duration": 180,
                "pages": [{"page": 1, "cid": 101, "part": "正片"}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            return [{
                "lan": "zh-CN",
                "lan_doc": "中文",
                "subtitle_url": "https://aisubtitle.hdslb.com/mock",
            }]

        def fetch_subtitle(self, url, bvid):
            return [
                {"from": 1.0, "to": 5.0, "content": "某芯片性能提升了十倍"},
                {"from": 5.0, "to": 9.0, "content": "并且完全零发热"},
            ]

        def polite_sleep(self):
            pass

    monkeypatch.setattr(mcp_server, "load_credentials", lambda: True)
    monkeypatch.setattr(mcp_server, "get_client", Client)

    response = asyncio.run(mcp_server.mcp.call_tool(
        "build_audit_package",
        {
            "url": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "strictness": "strict",
            "focus_note": "重点核查性能与功耗声明",
        },
    ))
    payload = json.loads(response[0].text)
    assert payload["strictness"] == "strict"
    assert "<untrusted_video_content>" in payload["content"]
    assert "</untrusted_video_content>" in payload["content"]
    assert "重点核查性能与功耗声明" in payload["content"]
    assert "某芯片性能提升了十倍" in payload["content"]
    assert payload["video"]["bvid"] == "BV11gYd6UEPv"
    assert payload["char_count"] == len(payload["content"])


def test_list_audit_history_respects_limit_and_query(tmp_path, monkeypatch):
    from biliscribe.lie_detector import AuditHistoryStore

    store = AuditHistoryStore(tmp_path)
    for idx, title in enumerate(["AI 芯片评测", "能源市场分析", "AI 大模型基准"], start=1):
        store.save({
            "id": f"rep_20270101_00000{idx}",
            "created_at": 1000 + idx,
            "meta": {"title": title, "bvid": f"BV100000000{idx}", "engine_id": "codex"},
            "overview": {"risk_level": "low", "verdict_title": "整体可信"},
            "claims": [],
            "counts": {"total": 0},
        })
    monkeypatch.setattr(mcp_server, "_get_history_store", lambda: store)

    res_limited = json.loads(asyncio.run(mcp_server.mcp.call_tool(
        "list_audit_history", {"limit": 2}
    ))[0].text)
    assert res_limited["total"] == 3
    assert res_limited["returned"] == 2
    assert len(res_limited["items"]) == 2
    assert res_limited["items"][0]["id"] == "rep_20270101_000003"

    res_query = json.loads(asyncio.run(mcp_server.mcp.call_tool(
        "list_audit_history", {"limit": 10, "query": "能源"}
    ))[0].text)
    assert res_query["total"] == 1
    assert res_query["items"][0]["title"] == "能源市场分析"


def test_get_audit_report_defaults_to_omit_transcript_and_validates_id(tmp_path, monkeypatch):
    from biliscribe import lie_detector as ld
    from biliscribe.lie_detector import AuditHistoryStore

    store = AuditHistoryStore(tmp_path)
    big_transcript = [
        {"from": i, "to": i + 1, "timestamp": f"00:{i:02d}", "content": "测试字幕内容" * 20}
        for i in range(120)
    ]
    store.save({
        "id": "rep_20270101_120000",
        "created_at": 2000,
        "meta": {
            "title": "长视频核查报告",
            "bvid": "BV19x2SzhEdG",
            "trace": {"stages": [{"stage": "engine_execution", "duration_ms": 1200}]},
        },
        "overview": {"risk_level": "low", "verdict_title": "整体可信"},
        "claims": [{"claim_text": "示例主张", "verdict": "credible", "evidence": []}],
        "transcript": big_transcript,
    })
    monkeypatch.setattr(mcp_server, "_get_history_store", lambda: store)
    monkeypatch.setattr(
        ld,
        "_resolve_report_redirect_urls",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("MCP get_audit_report 不得触发外链重探")),
    )

    compact_text = asyncio.run(mcp_server.mcp.call_tool(
        "get_audit_report", {"report_id": "rep_20270101_120000"}
    ))[0].text
    compact = json.loads(compact_text)
    assert compact["transcript_omitted"] is True
    assert compact["transcript_count"] == 120
    assert "transcript" not in compact
    assert compact["meta"]["trace"]["stages"][0]["stage"] == "engine_execution"
    assert len(compact["claims"]) == 1

    full_text = asyncio.run(mcp_server.mcp.call_tool(
        "get_audit_report", {"report_id": "rep_20270101_120000", "include_transcript": True}
    ))[0].text
    full = json.loads(full_text)
    assert full["transcript_omitted"] is False
    assert len(full["transcript"]) == 120
    assert len(compact_text) < len(full_text) / 3

    for bad_id in ("../secret", "bad/id", "x"):
        with pytest.raises(Exception, match="invalid report_id"):
            asyncio.run(mcp_server.mcp.call_tool(
                "get_audit_report", {"report_id": bad_id}
            ))

    with pytest.raises(Exception, match="未找到核查报告"):
        asyncio.run(mcp_server.mcp.call_tool(
            "get_audit_report", {"report_id": "rep_missing_9999"}
        ))
