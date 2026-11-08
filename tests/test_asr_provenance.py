# -*- coding: utf-8 -*-
import asyncio
import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from biliscribe.asr import Segment
from biliscribe.exports import write_asr_exports
from biliscribe.service import extract_one


class AsrClient:
    def resolve(self, url):
        return url

    def get_video_info(self, **kwargs):
        return {
            "bvid": "BV11gYd6UEPv",
            "aid": 123,
            "title": "测试视频",
            "owner": "测试UP",
            "pages": [{"page": 1, "cid": 101, "part": "正片"}],
        }

    def get_subtitle_list(self, *args, **kwargs):
        return []

    def polite_sleep(self):
        pass


class StaticEngine:
    model_id = "fixture-paraformer"
    requested_device = "auto"
    device = "cuda"

    def transcribe(self, *args, **kwargs):
        return [Segment(
            1.0, 2.0, "确定性机器转写",
            source="asr",
            model_id=self.model_id,
            timestamp_source="fixture_sentence_info",
        )]


class StaticAudioSource:
    def __init__(self, directory):
        self.directory = Path(directory)

    @contextmanager
    def open_audio(self, **kwargs):
        yield self.directory / "fixture.wav"


def run_bilibili_asr(tmp_path, formats):
    return extract_one(
        AsrClient(),
        "https://www.bilibili.com/video/BV11gYd6UEPv/",
        formats,
        "all",
        ["zh"],
        tmp_path,
        lambda message: None,
        asr_engine=StaticEngine(),
        audio_source=StaticAudioSource(tmp_path),
    )


def test_bilibili_asr_result_and_json_export_share_versioned_provenance(tmp_path):
    result = run_bilibili_asr(tmp_path, ["json"])

    expected = {
        "schema": "biliscribe.asr-provenance",
        "schema_version": 1,
        "kind": "machine_transcription",
        "identifier": "bilibili:BV11gYd6UEPv:p1",
        "source_type": "bilibili_audio",
        "source": {
            "platform": "bilibili",
            "bvid": "BV11gYd6UEPv",
            "aid": 123,
            "page": 1,
            "part": "正片",
        },
        "model_id": "fixture-paraformer",
        "requested_device": "auto",
        "actual_device": "cuda",
        "timestamp_source": "fixture_sentence_info",
    }
    track_result = result["track_results"][0]
    exported = json.loads(Path(result["files"][0]).read_text(encoding="utf-8"))

    assert track_result["source"] == "asr"
    assert track_result["provenance"] == expected
    assert exported["provenance"] == expected
    assert track_result["artifacts"] == [{
        "format": "json",
        "path": result["files"][0],
        "provenance_mode": "embedded",
        "provenance_path": None,
    }]


def test_text_exports_get_collision_safe_provenance_companions(tmp_path):
    first = run_bilibili_asr(tmp_path, ["srt", "vtt", "txt"])
    first_track = first["track_results"][0]
    first_companions = [
        Path(artifact["provenance_path"])
        for artifact in first_track["artifacts"]
    ]
    original_subtitles = {
        Path(artifact["path"]): Path(artifact["path"]).read_bytes()
        for artifact in first_track["artifacts"]
    }
    original_companions = {
        path: path.read_bytes() for path in first_companions
    }

    second = run_bilibili_asr(tmp_path, ["srt", "vtt", "txt"])
    second_track = second["track_results"][0]

    assert {artifact["provenance_mode"] for artifact in first_track["artifacts"]} == {
        "companion"
    }
    for artifact in first_track["artifacts"]:
        subtitle = Path(artifact["path"]).read_text(
            encoding="utf-8-sig" if artifact["format"] == "srt" else "utf-8"
        )
        companion = Path(artifact["provenance_path"])
        assert companion.is_file()
        assert json.loads(companion.read_text(encoding="utf-8")) == (
            first_track["provenance"]
        )
        for internal_value in (
            "fixture-paraformer", "cuda", "fixture_sentence_info",
            "biliscribe.asr-provenance",
        ):
            assert internal_value not in subtitle

    assert {
        Path(artifact["path"]) for artifact in first_track["artifacts"]
    }.isdisjoint({
        Path(artifact["path"]) for artifact in second_track["artifacts"]
    })
    assert {
        Path(artifact["provenance_path"])
        for artifact in first_track["artifacts"]
    }.isdisjoint({
        Path(artifact["provenance_path"])
        for artifact in second_track["artifacts"]
    })
    assert all(
        Path(path).read_bytes() == value
        for path, value in original_subtitles.items()
    )
    assert all(
        path.read_bytes() == value
        for path, value in original_companions.items()
    )
    assert all(
        Path(path).is_file()
        for track in (first_track, second_track)
        for path in track["files"]
    )


def test_markdown_marks_machine_transcription_without_polluting_body_lines(
        tmp_path):
    result = run_bilibili_asr(tmp_path, ["md"])
    track = result["track_results"][0]
    artifact = track["artifacts"][0]
    markdown = Path(artifact["path"]).read_text(encoding="utf-8")

    assert artifact["provenance_mode"] == "visible"
    assert artifact["provenance_path"] is None
    assert "机器转写" in markdown
    for value in (
        "fixture-paraformer",
        "auto",
        "cuda",
        "fixture_sentence_info",
        "bilibili:BV11gYd6UEPv:p1",
    ):
        assert value in markdown
    subtitle_line = next(
        line for line in markdown.splitlines() if "确定性机器转写" in line
    )
    assert subtitle_line == "**[0:01]** 确定性机器转写"


def test_mcp_direct_response_and_optional_export_share_provenance(
        tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from biliscribe import mcp_server

    source = tmp_path / "meeting.mp3"
    source.write_bytes(b"fixture audio")

    class McpEngine:
        model_id = "mcp-fixture-paraformer"
        requested_device = "auto"
        device = "cpu"

        def transcribe(self, *args, **kwargs):
            return [Segment(
                2.0, 3.5, "MCP 确定性转写",
                model_id=self.model_id,
                timestamp_source="mcp_fixture_sentence_info",
            )]

    monkeypatch.setattr(mcp_server, "ASR_ENABLED", True)
    monkeypatch.setattr(mcp_server, "_audio_path", lambda value: source)
    monkeypatch.setattr(mcp_server, "_probe_duration", lambda value: 42.0)
    monkeypatch.setattr(mcp_server, "_to_wav", lambda value, target: None)
    monkeypatch.setattr(mcp_server, "_get_engine", McpEngine)
    monkeypatch.setenv("BILISCRIBE_MCP_OUTPUT_DIR", str(tmp_path / "output"))

    direct_response = asyncio.run(mcp_server.mcp.call_tool(
        "transcribe_local_audio", {"audio_path": str(source)},
    ))
    direct = json.loads(direct_response[0].text)
    exported_response = asyncio.run(mcp_server.mcp.call_tool(
        "transcribe_local_audio",
        {"audio_path": str(source), "output_format": "srt"},
    ))
    exported = json.loads(exported_response[0].text)
    exported_again_response = asyncio.run(mcp_server.mcp.call_tool(
        "transcribe_local_audio",
        {"audio_path": str(source), "output_format": "srt"},
    ))
    exported_again = json.loads(exported_again_response[0].text)

    expected_keys = {
        "schema", "schema_version", "kind", "identifier", "source_type",
        "source", "model_id", "requested_device", "actual_device",
        "timestamp_source",
    }
    provenance = direct["provenance"]
    assert provenance == exported["provenance"]
    assert set(provenance) == expected_keys
    assert provenance["schema"] == "biliscribe.asr-provenance"
    assert provenance["schema_version"] == 1
    assert provenance["kind"] == "machine_transcription"
    assert provenance["identifier"].startswith("local-audio:")
    assert provenance["source_type"] == "local_audio"
    assert provenance["source"] == {
        "platform": "local", "filename": "meeting.mp3",
    }
    assert provenance["model_id"] == "mcp-fixture-paraformer"
    assert provenance["requested_device"] == "auto"
    assert provenance["actual_device"] == "cpu"
    assert provenance["timestamp_source"] == "mcp_fixture_sentence_info"
    assert str(tmp_path) not in json.dumps(provenance, ensure_ascii=False)

    artifact = exported["artifacts"][0]
    second_artifact = exported_again["artifacts"][0]
    companion = Path(artifact["provenance_path"])
    second_companion = Path(second_artifact["provenance_path"])
    subtitle_text = Path(artifact["path"]).read_text(encoding="utf-8-sig")
    assert artifact["provenance_mode"] == "companion"
    assert json.loads(companion.read_text(encoding="utf-8")) == provenance
    assert "mcp-fixture-paraformer" not in subtitle_text
    assert direct["segments"] == exported["segments"]
    assert artifact["path"] != second_artifact["path"]
    assert artifact["provenance_path"] != second_artifact["provenance_path"]
    assert companion.is_file() and second_companion.is_file()
    assert exported_again["provenance"] == provenance


def test_mcp_long_source_filename_keeps_asr_suffix(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from biliscribe import mcp_server

    source = tmp_path / (("long-meeting-name-" * 6) + ".mp3")
    source.write_bytes(b"fixture audio")

    class McpEngine:
        model_id = "long-name-model"
        requested_device = "auto"
        device = "cpu"

        def transcribe(self, *args, **kwargs):
            return [Segment(1.0, 2.0, "长文件名 MCP 转写")]

    monkeypatch.setattr(mcp_server, "ASR_ENABLED", True)
    monkeypatch.setattr(mcp_server, "_audio_path", lambda value: source)
    monkeypatch.setattr(mcp_server, "_probe_duration", lambda value: 42.0)
    monkeypatch.setattr(mcp_server, "_to_wav", lambda value, target: None)
    monkeypatch.setattr(mcp_server, "_get_engine", McpEngine)
    monkeypatch.setenv("BILISCRIBE_MCP_OUTPUT_DIR", str(tmp_path / "output"))

    response = asyncio.run(mcp_server.mcp.call_tool(
        "transcribe_local_audio",
        {"audio_path": str(source), "output_format": "srt"},
    ))
    payload = json.loads(response[0].text)
    artifact = payload["artifacts"][0]

    assert Path(artifact["path"]).name.endswith(".asr.srt")
    assert Path(artifact["provenance_path"]).name.endswith(
        ".asr.srt.provenance.json"
    )


def test_all_five_formats_use_the_appropriate_provenance_carrier(tmp_path):
    result = run_bilibili_asr(tmp_path, ["srt", "vtt", "txt", "json", "md"])
    track = result["track_results"][0]
    by_format = {
        artifact["format"]: artifact
        for artifact in track["artifacts"]
    }

    assert set(by_format) == {"srt", "vtt", "txt", "json", "md"}
    assert {
        fmt: artifact["provenance_mode"]
        for fmt, artifact in by_format.items()
    } == {
        "srt": "companion",
        "vtt": "companion",
        "txt": "companion",
        "json": "embedded",
        "md": "visible",
    }
    for fmt in ("srt", "vtt", "txt"):
        assert Path(by_format[fmt]["provenance_path"]).is_file()
    assert by_format["json"]["provenance_path"] is None
    assert by_format["md"]["provenance_path"] is None
    assert json.loads(
        Path(by_format["json"]["path"]).read_text(encoding="utf-8")
    )["provenance"] == track["provenance"]


def test_long_asr_stem_keeps_suffix_and_collision_safe_companion(tmp_path):
    long_stem = ("very-long-source-name-" * 6) + ".asr"
    provenance = {
        "schema": "biliscribe.asr-provenance",
        "schema_version": 1,
        "kind": "machine_transcription",
    }
    body = [{"from": 1.0, "to": 2.0, "content": "长文件名转写"}]

    artifacts = write_asr_exports(
        tmp_path,
        long_stem,
        ["srt", "json"],
        body,
        {"title": "long"},
        provenance,
    )

    by_format = {artifact["format"]: artifact for artifact in artifacts}
    srt_name = Path(by_format["srt"]["path"]).name
    json_name = Path(by_format["json"]["path"]).name
    companion_name = Path(by_format["srt"]["provenance_path"]).name
    assert srt_name.endswith(".asr.srt")
    assert json_name.endswith(".asr.json")
    assert companion_name == f"{srt_name}.provenance.json"


def test_non_asr_exports_keep_their_existing_shape_and_have_no_companions(
        tmp_path):
    class SubtitleClient(AsrClient):
        def get_subtitle_list(self, *args, **kwargs):
            return [{
                "lan": "ai-zh",
                "lan_doc": "中文",
                "subtitle_url": (
                    "https://aisubtitle.hdslb.com/fixture"
                    "?token=fixture-signed-value"
                ),
            }]

        def fetch_subtitle(self, url, bvid):
            return [{"from": 1.0, "to": 2.0, "content": "已有字幕"}]

    result = extract_one(
        SubtitleClient(),
        "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["srt", "vtt", "txt", "json", "md"],
        "all",
        ["zh"],
        tmp_path,
        lambda message: None,
    )
    track = result["track_results"][0]
    json_path = next(Path(path) for path in result["files"]
                     if path.endswith(".json"))
    markdown_path = next(Path(path) for path in result["files"]
                         if path.endswith(".md"))

    assert len(result["files"]) == 5
    assert "provenance" not in track
    assert "provenance" not in json.loads(json_path.read_text(encoding="utf-8"))
    assert "机器转写" not in markdown_path.read_text(encoding="utf-8")
    assert not list(tmp_path.glob("*.provenance.json"))


def test_mcp_extract_subtitles_remains_subtitle_only(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from biliscribe import mcp_server

    class SubtitleClient(AsrClient):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def nav(self):
            return {"isLogin": True}

        def get_subtitle_list(self, *args, **kwargs):
            return [{
                "lan": "ai-zh",
                "lan_doc": "中文",
                "subtitle_url": "https://aisubtitle.hdslb.com/subtitle-only",
            }]

        def fetch_subtitle(self, url, bvid):
            return [{"from": 0.0, "to": 1.0, "content": "仅已有字幕"}]

    monkeypatch.setattr(mcp_server, "load_credentials", lambda: True)
    monkeypatch.setattr(mcp_server, "get_client", SubtitleClient)
    response = asyncio.run(mcp_server.mcp.call_tool(
        "extract_subtitles",
        {
            "url": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "formats": ["json"],
            "output_dir": str(tmp_path),
        },
    ))
    payload = json.loads(response[0].text)["result"]
    exported = json.loads(
        Path(payload["files"][0]).read_text(encoding="utf-8")
    )

    assert payload["sources"] == ["ai_subtitle"]
    assert "provenance" not in payload["track_results"][0]
    assert "provenance" not in exported
