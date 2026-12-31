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
        "get_capabilities", "extract_subtitles", "transcribe_local_audio"
    }


def test_capabilities_are_available_over_mcp(monkeypatch):
    import sys

    monkeypatch.delitem(sys.modules, "torch", raising=False)
    monkeypatch.delitem(sys.modules, "funasr", raising=False)
    response = asyncio.run(mcp_server.mcp.call_tool("get_capabilities", {}))
    payload = json.loads(response[0].text)
    assert payload["bilibili_audio_download"] is False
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
