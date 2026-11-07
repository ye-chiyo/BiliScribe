#!/usr/bin/env python3
"""Synthetic MCP contract repros; no Bilibili, credential, model, or GPU access."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from biliscribe import mcp_server  # noqa: E402
from biliscribe.asr import Segment  # noqa: E402


class MockClient:
    def __init__(self):
        self.body = "first synthetic subtitle"
        self.fetch_count = 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def nav(self):
        return {"isLogin": True, "uname": "synthetic"}

    def resolve(self, url):
        return url

    def get_video_info(self, **_kwargs):
        return {
            "bvid": "BV11gYd6UEPv",
            "aid": 123,
            "title": "synthetic",
            "owner": "owner",
            "owner_mid": 42,
            "pages": [{"page": 1, "cid": 101, "part": "page", "duration": 10}],
        }

    def get_subtitle_list(self, *_args, **_kwargs):
        return [{
            "lan": "zh",
            "lan_doc": "Chinese",
            "subtitle_url": (
                "https://aisubtitle.hdslb.com/bfs/subtitle/prod/"
                "123101abc.json?auth_key=synthetic"
            ),
        }]

    def fetch_track(self, *_args, **_kwargs):
        self.fetch_count += 1
        return [{"from": 0.0, "to": 1.0, "content": self.body}]

    def polite_sleep(self):
        pass


class MockEngine:
    model_id = "synthetic-model"
    device = "cpu"

    def transcribe(self, *_args, **_kwargs):
        return [Segment(0.0, 1.0, "synthetic ASR", model_id=self.model_id)]


def call_tool(name: str, arguments: dict) -> dict:
    response = asyncio.run(mcp_server.mcp.call_tool(name, arguments))
    payload = json.loads(response[0].text)
    return payload.get("result", payload)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path, help="also write the compact JSON result here")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="biliscribe-mcp-repro-") as temp:
        root = Path(temp)
        client = MockClient()
        output_dir = root / "caller-selected-output"
        mcp_server.load_credentials = lambda: {"cookies": {"SESSDATA": "synthetic"}}
        mcp_server.get_client = lambda: client

        base_args = {
            "url": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "pages": "1",
            "languages": ["zh"],
            "output_dir": str(output_dir),
        }
        invalid = call_tool("extract_subtitles", {**base_args, "formats": ["bogus"]})
        invalid_fetch_count = client.fetch_count

        client.body = "first synthetic subtitle"
        first = call_tool("extract_subtitles", {**base_args, "formats": ["txt"]})
        first_path = Path(first["files"][0])
        first_content = first_path.read_text(encoding="utf-8")
        client.body = "second synthetic subtitle"
        second = call_tool("extract_subtitles", {**base_args, "formats": ["txt"]})
        second_path = Path(second["files"][0])

        audio = root / "recording.wav"
        audio.write_bytes(b"synthetic")
        mcp_server.ASR_ENABLED = True
        mcp_server._audio_path = lambda value: Path(value)
        mcp_server._probe_duration = lambda _path: 1.0
        mcp_server._to_wav = lambda _source, target: target.write_bytes(b"synthetic")
        mcp_server._get_engine = lambda: MockEngine()
        asr = call_tool("transcribe_local_audio", {"audio_path": str(audio)})

        result = {
            "fixture": "synthetic-mocked-mcp",
            "invalidFormat": {
                "bodyFetches": invalid_fetch_count,
                "status": invalid["status"],
                "reason": invalid.get("reason"),
                "fileCount": len(invalid["files"]),
            },
            "repeatExport": {
                "callerSelectedOutputCreated": output_dir.is_dir(),
                "sameOutputPath": first_path == second_path,
                "firstContentReplaced": first_content != second_path.read_text(encoding="utf-8"),
            },
            "asrProvenance": {
                "topLevelKeys": sorted(asr),
                "segmentKeys": sorted(asr["segments"][0]),
            },
        }

    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    sys.stdout.write(output)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
