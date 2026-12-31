# -*- coding: utf-8 -*-
import re
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from biliscribe.api import BiliError, extract_urls, parse_video_url
from biliscribe.cli import build_parser, main
from biliscribe.service import _pick_tracks, extract_one, parse_pages_spec
from biliscribe.service import JobManager
from biliscribe.asr import LocalAudioSource, Segment, segments_to_body
from biliscribe.web.server import ExtractReq
from biliscribe.subtitles import (_hms, safe_filename, to_md, to_srt, to_txt,
                                  to_vtt)

BODY = [
    {"from": 1.21, "to": 3.85, "content": "你好"},
    {"from": 3.9, "to": 6.1, "content": "世界"},
]


def test_srt():
    s = to_srt(BODY)
    assert s.startswith("1\n00:00:01,210 --> 00:00:03,850\n你好")
    assert "2\n00:00:03,900 --> 00:00:06,100\n世界" in s


def test_vtt():
    assert to_vtt(BODY).startswith("WEBVTT")
    assert "00:00:01.210 --> 00:00:03.850" in to_vtt(BODY)


def test_txt():
    assert to_txt(BODY) == "你好\n世界"


def test_safe_filename():
    assert safe_filename('a/b:c*d?e"f<g>h|i') == "a_b_c_d_e_f_g_h_i"
    assert safe_filename("") == "untitled"


def test_parse_url():
    bvid, aid, page = parse_video_url(
        "https://www.bilibili.com/video/BV11gYd6UEPv/?p=3&x=1")
    assert bvid == "BV11gYd6UEPv" and page == 3
    bvid2, _, page2 = parse_video_url("https://b23.tv/abc123")
    assert bvid2 is None and page2 == 1  # 短链需 resolve 后再解析


def test_pages_spec():
    assert parse_pages_spec("all", 5) == [1, 2, 3, 4, 5]
    assert parse_pages_spec("1,3,5-7", 10) == [1, 3, 5, 6, 7]
    assert parse_pages_spec("8,99", 6) == []


def test_hms_carry():
    # 毫秒四舍五入到 1000 时必须进位, 不得出现 ,1000
    assert _hms(59.9996) == "00:01:00,000"
    assert _hms(3599.9995) == "01:00:00,000"
    assert _hms(1.21) == "00:00:01,210"
    assert _hms(1.21, False) == "00:00:01.210"
    assert _hms(-5) == "00:00:00,000"


def test_missing_fields_tolerant():
    # 单条缺 content / 时间字段不应 KeyError, 空文本条目跳过
    body = [{"from": 1, "to": 2}, {"from": 2, "to": 3, "content": "保留"}]
    s = to_srt(body)
    assert s == "1\n00:00:02,000 --> 00:00:03,000\n保留\n"
    assert to_vtt(body).startswith("WEBVTT")
    assert to_txt(body) == "保留"


def test_md_timestamp_hour():
    md = to_md([{"from": 3723, "to": 3725, "content": "长视频"}],
               {"title": "t"})
    assert "**[1:02:03]**" in md


def test_pick_tracks_lang_family():
    tracks = [{"lan": "ai-zh", "lan_doc": "中文"},
              {"lan": "zh-CN", "lan_doc": "中文(简体)"},
              {"lan": "ai-en", "lan_doc": "English"},
              {"lan": "ai-es", "lan_doc": "Español"}]
    picked = _pick_tracks(tracks, ["zh"])
    assert {t["lan"] for t in picked} == {"ai-zh", "zh-CN"}
    assert {t["lan"] for t in _pick_tracks(tracks, ["en"])} == {"ai-en"}
    assert len(_pick_tracks(tracks, ["all"])) == 4
    # 指定语言不存在时不得导出其他语言
    assert _pick_tracks(tracks, ["ja"]) == []
    assert _pick_tracks([{"lan": "cmn", "lan_doc": "中文"}], ["zh"])[0]["lan"] == "cmn"


def test_linked_page_and_language_filter():
    import tempfile

    class Client:
        def __init__(self):
            self.cids = []

        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "一"},
                        {"page": 2, "cid": 102, "part": "二"}]}

        def get_subtitle_list(self, bvid, aid, cid, on_log=None):
            self.cids.append(cid)
            return [{"lan": "ai-en", "lan_doc": "English",
                     "subtitle_url": "https://example.com/subtitle"}]

        def fetch_subtitle(self, url, bvid):
            raise AssertionError("不应下载未选语言")

    with tempfile.TemporaryDirectory() as temp:
        client = Client()
        result = extract_one(client,
            "https://www.bilibili.com/video/BV11gYd6UEPv/?p=2",
            ["txt"], "all", ["zh"], Path(temp), lambda msg: None)
        assert client.cids == [102]
        assert result["status"] == "no_subtitle"
        assert result["no_subtitle_pages"] == [2]


@pytest.mark.parametrize("formats", [[], ["md", "wat"], ["md", ""], ["md", "SRT", "bogus"]])
def test_extract_rejects_invalid_formats_before_network(tmp_path, formats):
    class Client:
        def resolve(self, url):
            raise AssertionError("非法格式不得开始网络处理")

    with pytest.raises(ValueError) as raised:
        extract_one(
            Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
            formats, "all", ["zh"], tmp_path, lambda msg: None,
        )

    assert getattr(raised.value, "reason", None) == "invalid_format"


def test_web_rejects_invalid_formats_before_login_check(monkeypatch):
    from fastapi.testclient import TestClient
    import biliscribe.web.server as server

    monkeypatch.setattr(
        server, "load_credentials",
        lambda: (_ for _ in ()).throw(AssertionError("非法格式不得检查登录状态")),
    )
    response = TestClient(server.create_app()).post(
        "/api/extract",
        json={"urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
              "fmts": ["md", "bogus"]},
    )

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_format"


def test_web_job_status_exposes_partial_outcome(monkeypatch):
    from fastapi.testclient import TestClient
    import biliscribe.web.server as server

    class FakeJobs:
        def get(self, job_id):
            return {
                "id": job_id, "status": "partial",
                "logs": ["已保留成功产物"],
                "results": [{
                    "status": "partial", "files": ["ok.md"],
                    "message": "部分字幕轨提取失败，已保留成功产物。",
                }],
                "percent": 100, "out_dir": "C:/output",
                "stage": "partial",
                "stage_label": "部分完成，已保留成功产物",
                "progress_mode": "stopped",
                "created_at": 1, "started_at": 1, "updated_at": 2,
                "finished_at": 2, "elapsed_seconds": 1,
            }

    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    response = TestClient(server.create_app()).get("/api/jobs/mock")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "partial"
    assert payload["stage"] == "partial"
    assert payload["results"][0]["files"] == ["ok.md"]


def test_web_index_describes_local_asr_boundary():
    from fastapi.testclient import TestClient
    import biliscribe.web.server as server

    response = TestClient(server.create_app()).get("/")

    assert response.status_code == 200
    text = response.text
    assert "优先提取视频已有的 CC / AI 字幕" in text
    assert "成功确认无字幕轨且已启用" in text
    assert "需可选依赖的本地 ASR" in text
    assert "云端服务仍只提取已有字幕" in text


def test_readme_does_not_promise_asr_for_subtitle_errors():
    text = (Path(__file__).resolve().parent.parent / "README.md").read_text(
        encoding="utf-8"
    )

    assert "包括确认返回其他视频的字幕轨" not in text
    assert "归属校验" in text and "不会启动 ASR" in text
    assert "网络、登录、限流、解析和字幕归属错误会保留为错误" in text


def test_work_package_ticket_statuses_use_allowed_vocabulary():
    issues = (
        Path(__file__).resolve().parent.parent
        / ".scratch"
        / "bugfix-health-2026-11-07"
        / "issues"
    )
    allowed = {
        "needs-triage", "needs-info", "ready-for-agent",
        "ready-for-human", "wontfix",
    }
    observed = {}
    for path in issues.glob("*.md"):
        match = re.search(r"^\*\*Status:\*\*\s+([^\s—（(]+)", path.read_text(
            encoding="utf-8"
        ), re.MULTILINE)
        assert match, f"missing Status line: {path.name}"
        observed[path.name] = match.group(1)

    assert observed
    assert set(observed.values()) <= allowed


def test_cli_rejects_invalid_formats_before_login_check(monkeypatch, capsys):
    import biliscribe.cli as cli

    monkeypatch.setattr(
        cli, "load_credentials",
        lambda: (_ for _ in ()).throw(AssertionError("非法格式不得检查登录状态")),
    )

    code = main([
        "extract", "https://www.bilibili.com/video/BV11gYd6UEPv/",
        "--fmts", "md,bogus",
    ])

    assert code == 2
    assert "invalid_format" in capsys.readouterr().out


def test_extract_writes_selected_language():
    import tempfile

    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, bvid, aid, cid, on_log=None):
            return [{"lan": "ai-zh", "lan_doc": "中文",
                     "subtitle_url": "https://example.com/subtitle"}]

        def invalidate_subtitle_cache(self, bvid, aid, cid):
            pass

        def fetch_subtitle(self, url, bvid):
            return BODY

        def polite_sleep(self):
            pass

    with tempfile.TemporaryDirectory() as temp:
        result = extract_one(Client(),
            "https://www.bilibili.com/video/BV11gYd6UEPv/",
            ["srt", "txt"], "all", ["zh"], Path(temp), lambda msg: None)
        assert result["status"] == "ok"
        assert len(result["files"]) == 2
        srt = next(Path(f) for f in result["files"] if f.endswith(".srt"))
        assert srt.read_bytes().startswith(b"\xef\xbb\xbf")
        assert "你好" in srt.read_text(encoding="utf-8-sig")


def test_extract_preserves_distinct_same_language_track_exports(tmp_path):
    bodies = {
        "https://example.com/track-a": [
            {"from": 1, "to": 2, "content": "轨道甲"},
        ],
        "https://example.com/track-b": [
            {"from": 3, "to": 4, "content": "轨道乙"},
        ],
    }

    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, *args, **kwargs):
            return [
                {"lan": "ai-zh", "lan_doc": "中文 A",
                 "subtitle_url": "https://example.com/track-a"},
                {"lan": "ai-zh", "lan_doc": "中文 B",
                 "subtitle_url": "https://example.com/track-b"},
            ]

        def fetch_subtitle(self, url, bvid):
            return bodies[url]

        def polite_sleep(self):
            pass

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )

    assert result["status"] == "ok"
    assert result["tracks"] == 2
    assert len(result["files"]) == 2
    assert len(set(result["files"])) == 2
    tracks = result["track_results"]
    assert [track["body"][0]["content"] for track in tracks] == [
        "轨道甲", "轨道乙",
    ]
    for track in tracks:
        assert [Path(path).read_text(encoding="utf-8")
                for path in track["files"]] == [track["body"][0]["content"]]
    assert set(result["files"]) == {
        path for track in tracks for path in track["files"]
    }
    stable_result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path / "stable", lambda message: None,
    )
    assert {Path(path).name for path in stable_result["files"]} == {
        Path(path).name for path in result["files"]
    }


def test_extract_keeps_successful_track_when_later_track_fails(tmp_path):
    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, *args, **kwargs):
            return [
                {"lan": "ai-zh", "lan_doc": "成功轨道",
                 "subtitle_url": "https://example.com/success"},
                {"lan": "ai-zh", "lan_doc": "失败轨道",
                 "subtitle_url": "https://example.com/failure"},
            ]

        def fetch_subtitle(self, url, bvid):
            if url.endswith("/failure"):
                raise BiliError(
                    -1, "字幕正文解析失败", reason="subtitle_parse_error",
                )
            return [{"from": 1, "to": 2, "content": "已成功正文"}]

        def polite_sleep(self):
            pass

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )

    assert result["status"] == "partial"
    assert result["tracks"] == 1
    assert len(result["files"]) == 1
    assert Path(result["files"][0]).read_text(encoding="utf-8") == "已成功正文"
    assert [track["body"][0]["content"]
            for track in result["track_results"]] == ["已成功正文"]
    assert result["track_errors"] == [{
        "status": "error",
        "page": 1,
        "lan": "ai-zh",
        "reason": "subtitle_parse_error",
        "message": "[-1] 字幕正文解析失败",
        "files": [],
    }]


def test_extract_continues_after_track_failure_when_later_track_succeeds(
        tmp_path):
    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, *args, **kwargs):
            return [
                {"lan": "ai-zh", "lan_doc": "失败轨道",
                 "subtitle_url": "https://example.com/failure"},
                {"lan": "ai-zh", "lan_doc": "成功轨道",
                 "subtitle_url": "https://example.com/success"},
            ]

        def fetch_subtitle(self, url, bvid):
            if url.endswith("/failure"):
                raise BiliError(
                    -1, "字幕归属无法确认", reason="ownership_unverified",
                )
            return [{"from": 1, "to": 2, "content": "后续成功正文"}]

        def polite_sleep(self):
            pass

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )

    assert result["status"] == "partial"
    assert len(result["files"]) == 1
    assert Path(result["files"][0]).read_text(encoding="utf-8") == "后续成功正文"
    assert result["track_errors"][0]["reason"] == "ownership_unverified"
    assert result["track_results"][0]["body"][0]["content"] == "后续成功正文"


def test_extract_keeps_previous_page_when_later_track_discovery_fails(tmp_path):
    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "第一段"},
                        {"page": 2, "cid": 102, "part": "第二段"}]}

        def get_subtitle_list(self, bvid, aid, cid, **kwargs):
            if cid == 102:
                raise BiliError(-1, "字幕接口断网", reason="network_error")
            return [{"lan": "ai-zh", "lan_doc": "中文",
                     "subtitle_url": "https://example.com/page-one"}]

        def fetch_subtitle(self, url, bvid):
            return [{"from": 1, "to": 2, "content": "第一段正文"}]

        def polite_sleep(self):
            pass

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )

    assert result["status"] == "partial"
    assert len(result["files"]) == 1
    assert Path(result["files"][0]).read_text(encoding="utf-8") == "第一段正文"
    assert result["track_results"][0]["page"] == 1
    assert result["track_errors"][0]["page"] == 2
    assert result["track_errors"][0]["reason"] == "network_error"


def test_extract_marks_partial_when_one_page_has_no_subtitle(tmp_path):
    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                "owner": "UP",
                "pages": [
                    {"page": 1, "cid": 101, "part": "第一段"},
                    {"page": 2, "cid": 102, "part": "第二段"},
                ],
            }

        def get_subtitle_list(self, bvid, aid, cid, **kwargs):
            if cid == 102:
                return []
            return [{
                "lan": "ai-zh", "lan_doc": "中文",
                "subtitle_url": "https://example.com/page-one",
            }]

        def fetch_subtitle(self, url, bvid):
            return [{"from": 1, "to": 2, "content": "第一段正文"}]

        def polite_sleep(self):
            pass

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )

    assert result["status"] == "partial"
    assert result["no_subtitle_pages"] == [2]
    assert result["subtitle_absent_pages"] == [2]
    assert result["message"] == "部分分P未找到可导出的字幕，已保留成功产物。"
    assert len(result["files"]) == 1
    assert Path(result["files"][0]).read_text(encoding="utf-8") == "第一段正文"


def test_repeated_subtitle_export_does_not_replace_existing_file(tmp_path):
    class Client:
        def __init__(self):
            self.fetches = 0

        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, *args, **kwargs):
            return [{"lan": "ai-zh", "lan_doc": "中文",
                     "subtitle_url": "https://example.com/track"}]

        def fetch_subtitle(self, url, bvid):
            self.fetches += 1
            return [{"from": 1, "to": 2, "content": f"第{self.fetches}次"}]

        def polite_sleep(self):
            pass

    client = Client()
    args = (
        client, "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )
    first = extract_one(*args)
    second = extract_one(*args)

    first_path = Path(first["files"][0])
    second_path = Path(second["files"][0])
    assert first_path != second_path
    assert first_path.read_text(encoding="utf-8") == "第1次"
    assert second_path.read_text(encoding="utf-8") == "第2次"


def test_repeated_asr_export_does_not_replace_existing_file(tmp_path):
    class Engine:
        model_id = "mock-model"
        device = "cpu"

        def __init__(self):
            self.calls = 0

        def transcribe(self, *args, **kwargs):
            self.calls += 1
            return [Segment(1, 2, f"转写{self.calls}")]

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, *args, **kwargs):
            return []

    engine = Engine()
    args = (
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda message: None,
    )
    kwargs = {"asr_engine": engine, "audio_source": Source()}
    first = extract_one(*args, **kwargs)
    second = extract_one(*args, **kwargs)

    first_path = Path(first["files"][0])
    second_path = Path(second["files"][0])
    assert first_path != second_path
    assert first_path.read_text(encoding="utf-8") == "转写1"
    assert second_path.read_text(encoding="utf-8") == "转写2"


def test_extract_reports_empty_body_separately():
    import tempfile

    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, bvid, aid, cid, on_log=None, force_refresh=False):
            return [{"lan": "ai-zh", "lan_doc": "中文",
                     "subtitle_url": "https://example.com/subtitle"}]

        def invalidate_subtitle_cache(self, bvid, aid, cid):
            pass

        def fetch_subtitle(self, url, bvid):
            return []

        def polite_sleep(self):
            pass

    with tempfile.TemporaryDirectory() as temp:
        result = extract_one(Client(),
            "https://www.bilibili.com/video/BV11gYd6UEPv/",
            ["txt"], "all", ["zh"], Path(temp), lambda msg: None)
        assert result["status"] == "no_subtitle"
        assert result["no_subtitle_pages"] == []
        assert result["empty_body_pages"] == [1]
        assert "正文接口" in result["message"]


def test_extract_refreshes_tracks_after_empty_body():
    import tempfile

    class Client:
        def __init__(self):
            self.refreshed = False
            self.fetches = []

        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}

        def get_subtitle_list(self, bvid, aid, cid, on_log=None, force_refresh=False):
            url = "https://example.com/new-subtitle" if self.refreshed else "https://example.com/expired-subtitle"
            return [{"lan": "ai-zh", "lan_doc": "中文", "subtitle_url": url}]

        def invalidate_subtitle_cache(self, bvid, aid, cid):
            self.refreshed = True

        def fetch_subtitle(self, url, bvid):
            self.fetches.append(url)
            return BODY if self.refreshed else []

        def polite_sleep(self):
            pass

    with tempfile.TemporaryDirectory() as temp:
        client = Client()
        result = extract_one(client,
            "https://www.bilibili.com/video/BV11gYd6UEPv/",
            ["txt"], "all", ["zh"], Path(temp), lambda msg: None)
        assert result["status"] == "ok"
        assert len(result["files"]) == 1
        assert client.fetches == ["https://example.com/expired-subtitle",
                                  "https://example.com/new-subtitle"]
def test_asr_segments_to_body_filters_invalid_segments():
    segments = [
        Segment(2, 3, "保留"),
        Segment(-1, 1, "负数跳过"),
        Segment(4, 4, "零长度跳过"),
        Segment(5, 6, "  "),
    ]
    assert segments_to_body(segments) == [
        {"from": 2, "to": 3, "content": "保留"}
    ]


def test_local_audio_source_supports_page_mapping(tmp_path):
    p1 = tmp_path / "p1.wav"
    p1.write_bytes(b"wav")
    source = LocalAudioSource({1: p1})
    with source.open_audio(bvid="BV1", aid=1, page={"page": 1}) as audio:
        assert audio == p1


def test_extract_uses_asr_only_when_no_tracks(tmp_path):
    class Engine:
        model_id = "mock-paraformer"
        device = "cpu"

        def __init__(self):
            self.calls = []

        def transcribe(self, audio_path, *, language="zh", offset_seconds=0):
            self.calls.append((audio_path, language, offset_seconds))
            return [Segment(1, 2, "机器转写")]

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"},
                        {"page": 2, "cid": 102, "part": "片尾"}]}
        def get_subtitle_list(self, bvid, aid, cid, on_log=None):
            return [] if cid == 101 else [{"lan": "ai-zh", "lan_doc": "中文",
                                           "subtitle_url": "https://example.com/sub"}]
        def fetch_subtitle(self, url, bvid): return BODY
        def polite_sleep(self): pass

    engine = Engine()
    result = extract_one(Client(),
        "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=engine, audio_source=Source())
    assert engine.calls and result["sources"] == ["asr", "ai_subtitle"]
    assert result["subtitle_absent_pages"] == [1]
    assert result["status"] == "ok"


def test_extract_preserves_foreign_error_without_asr(tmp_path):
    from biliscribe.api import ForeignSubtitleError

    class Source:
        def open_audio(self, **kwargs):
            raise AssertionError("归属冲突不得下载音频")

    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "owner_mid": 456,
                    "pages": [{"page": 1, "cid": 101, "part": "正片"}]}
        def get_subtitle_list(self, *args, **kwargs):
            raise ForeignSubtitleError()

    with pytest.raises(ForeignSubtitleError) as raised:
        extract_one(Client(),
            "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
            "all", ["zh"], tmp_path, lambda msg: None,
            asr_engine=object(), audio_source=Source())
    assert raised.value.reason == "ownership_conflict"


def test_extract_asr_failure_is_recorded_per_page(tmp_path):
    class Engine:
        model_id = "mock"
        def transcribe(self, *args, **kwargs): raise RuntimeError("mock failure")
    class Source:
        @contextmanager
        def open_audio(self, **kwargs): yield tmp_path / "mock.wav"
    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [{"page": 1, "cid": 101, "part": "正片"}]}
        def get_subtitle_list(self, *args, **kwargs): return []
    result = extract_one(Client(),
        "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=Engine(), audio_source=Source())
    assert result["status"] == "asr_error"
    assert "P1: mock failure" in result["asr_errors"]


def test_force_asr_empty_result_is_not_subtitle_absence(tmp_path):
    class Engine:
        model_id = "mock"

        def transcribe(self, *args, **kwargs):
            return []

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url): return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                "owner": "UP",
                "pages": [{"page": 1, "cid": 101, "part": "正片"}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            raise AssertionError("force ASR 不应查询字幕轨")

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=Engine(), audio_source=Source(), force_asr=True,
    )

    assert result["status"] == "asr_empty"
    assert result["reason"] == "asr_empty"
    assert result["asr_empty_pages"] == [1]
    assert result["subtitle_absent_pages"] == []
    assert result["files"] == []


def test_fallback_asr_empty_keeps_confirmed_subtitle_absence(tmp_path):
    class Engine:
        model_id = "mock"

        def transcribe(self, *args, **kwargs):
            return []

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url): return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                "owner": "UP",
                "pages": [{"page": 1, "cid": 101, "part": "正片"}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            return []

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=Engine(), audio_source=Source(), force_asr=False,
    )

    assert result["status"] == "asr_empty"
    assert result["reason"] == "asr_empty"
    assert result["subtitle_absent_pages"] == [1]
    assert result["no_subtitle_pages"] == []
    assert result["asr_empty_pages"] == [1]


def test_force_asr_log_and_asr_error_progress_and_multip_part(tmp_path):
    class FailingEngine:
        model_id = "mock"

        def transcribe(self, *args, **kwargs):
            raise RuntimeError("boom")

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url): return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                "owner": "UP",
                "pages": [{"page": 1, "cid": 101, "part": "第一幕"}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            return []

    logs = []
    progress_events = []
    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, logs.append,
        asr_engine=FailingEngine(), audio_source=Source(), force_asr=True,
        on_progress=lambda *ev: progress_events.append(ev),
    )

    assert result["status"] == "asr_error"
    assert any("已强制启用本地 ASR" in line for line in logs)
    assert not any("未发现可用字幕" in line for line in logs)
    assert not any(ev[2] == "视频处理完成" for ev in progress_events)
    assert progress_events[-1][0] < 1.0

    # Multi-P track_results include part titles for both CC and ASR tracks
    class OkEngine:
        model_id = "mock"
        requested_device = "auto"
        device = "cpu"

        def transcribe(self, *args, **kwargs):
            return [Segment(0.5, 1.5, "分P转写")]

    class MultiPClient:
        def resolve(self, url): return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 123, "title": "合集",
                "owner": "UP",
                "pages": [
                    {"page": 1, "cid": 101, "part": "开篇原理"},
                    {"page": 2, "cid": 102, "part": "实测对比"},
                ],
            }

        def get_subtitle_list(self, bvid, aid, cid, **kwargs):
            if cid == 101:
                return [{"lan": "ai-zh", "lan_doc": "中文", "subtitle_url": "https://example.com/p1"}]
            return []

        def fetch_subtitle(self, url, bvid):
            return [{"from": 0.0, "to": 2.0, "content": "开篇内容"}]

        def polite_sleep(self):
            pass

    multi_res = extract_one(
        MultiPClient(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path / "multip", lambda msg: None,
        asr_engine=OkEngine(), audio_source=Source(),
    )
    assert multi_res["status"] == "ok"
    assert [t["part"] for t in multi_res["track_results"]] == ["开篇原理", "实测对比"]


def test_extract_reports_monotonic_asr_progress(tmp_path):
    class Engine:
        model_id = "mock"
        device = "cpu"

        def transcribe(self, audio_path, *, language="zh", offset_seconds=0,
                       progress_callback=None):
            assert progress_callback is not None
            progress_callback("transcribe", None, "正在转写音频")
            return [Segment(1, 2, "机器转写")]

    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            callback = kwargs.get("progress_callback")
            callback(None, "正在下载 P1 音频")
            callback(1.0, "P1 音频下载完成")
            yield tmp_path / "mock.wav"

    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [
                        {"page": 1, "cid": 101, "part": "正片"}]}
        def get_subtitle_list(self, *args, **kwargs): return []

    events = []
    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
        ["txt"], "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=Engine(), audio_source=Source(),
        on_progress=lambda *event: events.append(event),
    )

    assert result["status"] == "ok"
    assert events[0][1] == "video_info" and events[0][0] == 0.0
    assert events[-1][1] == "done" and events[-1][0] == 1.0
    stages = {event[1] for event in events}
    assert {"audio", "model", "transcribe", "export", "done"} <= stages
    fractions = [event[0] for event in events]
    assert fractions == sorted(fractions)
    assert any(event[3] for event in events)
    assert any("正在转写音频" in event[2] for event in events)


def test_paraformer_engine_reports_model_and_batch_progress(tmp_path, monkeypatch):
    import types

    import biliscribe.asr as asr_module

    class FakeAutoModel:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def generate(self, **kwargs):
            kwargs["progress_callback"](1, 2)
            kwargs["progress_callback"](2, 2)
            return [{"sentence_info": [
                {"text": "你好", "start": 100, "end": 2000},
            ]}]

    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: True)
    fake_funasr = types.ModuleType("funasr")
    fake_funasr.AutoModel = FakeAutoModel
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "funasr", fake_funasr)

    events = []
    engine = asr_module.ParaformerEngine()
    segments = engine.transcribe(
        tmp_path / "audio.wav",
        progress_callback=lambda *event: events.append(event),
    )

    assert engine.device == "cuda"
    assert engine._model.kwargs["device"] == "cuda"
    assert engine._model.kwargs["disable_update"] is True
    assert segments[0].text == "你好"
    model_events = [event for event in events if event[0] == "model"]
    assert model_events[0][1] is None
    assert model_events[-1][1] == 1.0
    assert any("已处理" in event[2] for event in events
               if event[0] == "transcribe")
    assert events[-1][0] == "transcribe" and events[-1][1] == 1.0


def test_paraformer_engine_handles_legacy_automodel_without_disable_update(tmp_path, monkeypatch):
    import types
    import biliscribe.asr as asr_module

    class LegacyAutoModel:
        def __init__(self, model, vad_model, punc_model, device):
            self.device = device

        def generate(self, **kwargs):
            return [{"sentence_info": [{"text": "兼容旧版", "start": 0, "end": 1000}]}]

    fake_torch = types.ModuleType("torch")
    fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
    fake_funasr = types.ModuleType("funasr")
    fake_funasr.AutoModel = LegacyAutoModel
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "funasr", fake_funasr)

    engine = asr_module.ParaformerEngine()
    segs = engine.transcribe(tmp_path / "audio.wav")
    assert len(segs) == 1 and segs[0].text == "兼容旧版"


def test_job_manager_reuses_paraformer_engine_across_asr_jobs(tmp_path, monkeypatch):
    import biliscribe.service as service

    monkeypatch.setenv("BILISCRIBE_ASR_ENABLED", "true")
    created_engines = []

    class DummyEngine:
        def __init__(self, *, device="auto", model_id="paraformer-zh"):
            self.device = device
            self.model_id = model_id
            created_engines.append(self)

    monkeypatch.setattr(service, "ParaformerEngine", DummyEngine)
    mgr = JobManager()
    mgr._ensure_worker = lambda: None

    mgr.create("https://www.bilibili.com/video/BV11gYd6UEPv/", out_dir=str(tmp_path), asr_enabled=True)
    mgr.create("https://www.bilibili.com/video/BV1xx411c7mD/", out_dir=str(tmp_path), asr_enabled=True)

    first_item = mgr._q.get_nowait()
    second_item = mgr._q.get_nowait()
    assert len(created_engines) == 1
    assert first_item[7] is second_item[7]


def test_job_manager_exposes_fractional_progress_before_link_finishes(
        tmp_path, monkeypatch):
    import biliscribe.service as service

    class Client:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def nav(self):
            return {"isLogin": True, "uname": "tester"}

    monkeypatch.setattr(service, "get_client", lambda: Client())
    mgr = JobManager()
    mgr._ensure_worker = lambda: None
    job_id = mgr.create(
        "https://www.bilibili.com/video/BV11gYd6UEPv/", out_dir=str(tmp_path),
    )
    observed = []

    def fake_extract(client, url, fmts, pages, langs, out, log, *,
                     on_progress=None, **kwargs):
        on_progress(0.45, "model", "正在加载本地识别模型", True)
        observed.append(mgr.get(job_id))
        return {"status": "ok", "files": ["mock.txt"]}

    monkeypatch.setattr(service, "extract_one", fake_extract)
    mgr._run(*mgr._q.get_nowait())

    assert observed[0]["percent"] == 45
    assert observed[0]["stage"] == "model"
    assert observed[0]["stage_label"] == "正在加载本地识别模型"
    assert observed[0]["progress_mode"] == "indeterminate"
    final = mgr.get(job_id)
    assert final["status"] == "done"
    assert final["percent"] == 100
    assert final["stage"] == "done"


def test_job_manager_marks_mixed_child_outcomes_partial(tmp_path, monkeypatch):
    import biliscribe.service as service

    class Client:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def nav(self):
            return {"isLogin": True, "uname": "tester"}

    monkeypatch.setattr(service, "get_client", lambda: Client())
    mgr = JobManager()
    mgr._ensure_worker = lambda: None
    job_id = mgr.create(
        "\n".join([
            "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "https://www.bilibili.com/video/BV1xx411c7mD/",
        ]),
        out_dir=str(tmp_path),
    )
    child_results = iter([
        {"status": "ok", "files": ["ok.txt"], "tracks": 1},
        {"status": "partial", "files": ["partial.txt"], "tracks": 1,
         "message": "部分字幕轨提取失败，已保留成功产物。"},
    ])

    def fake_extract(client, url, fmts, pages, langs, out, log, **kwargs):
        return next(child_results)

    monkeypatch.setattr(service, "extract_one", fake_extract)
    mgr._run(*mgr._q.get_nowait())

    final = mgr.get(job_id)
    assert final["status"] == "partial"
    assert final["stage"] == "partial"
    assert final["stage_label"] == "部分完成，已保留成功产物"
    assert final["progress_mode"] == "stopped"
    assert [result["status"] for result in final["results"]] == ["ok", "partial"]
    assert final["results"][1]["files"] == ["partial.txt"]
    assert final["finished_at"] is not None


@pytest.mark.parametrize(
    ("child_status", "expected_job_status"),
    [
        ("no_subtitle", "no_subtitle"),
        ("asr_empty", "asr_empty"),
        ("asr_error", "asr_error"),
        ("error", "error"),
    ],
)
def test_job_manager_preserves_no_usable_result_category(
        tmp_path, monkeypatch, child_status, expected_job_status):
    import biliscribe.service as service

    class Client:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def nav(self):
            return {"isLogin": True, "uname": "tester"}

    monkeypatch.setattr(service, "get_client", lambda: Client())

    def fake_extract(*args, **kwargs):
        return {"status": child_status, "files": []}

    monkeypatch.setattr(service, "extract_one", fake_extract)
    mgr = JobManager()
    mgr._ensure_worker = lambda: None
    job_id = mgr.create(
        "https://www.bilibili.com/video/BV11gYd6UEPv/",
        out_dir=str(tmp_path),
    )
    mgr._run(*mgr._q.get_nowait())

    final = mgr.get(job_id)
    assert final["status"] == expected_job_status
    assert final["progress_mode"] == "stopped"
    assert final["results"][0]["status"] == child_status


def test_language_filter_does_not_trigger_asr_when_other_track_exists(tmp_path):
    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            raise AssertionError("已有字幕轨时不应下载音频")
            yield  # pragma: no cover

    class Engine:
        model_id = "mock"
        def transcribe(self, *args, **kwargs):
            raise AssertionError("已有字幕轨时不应加载 ASR")

    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [{"page": 1, "cid": 101, "part": "正片"}]}
        def get_subtitle_list(self, *args, **kwargs):
            return [{"lan": "ai-en", "lan_doc": "English",
                     "subtitle_url": "https://example.com/sub"}]
        def fetch_subtitle(self, url, bvid):
            return BODY
        def polite_sleep(self): pass

    result = extract_one(Client(),
        "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda msg: None,
        asr_engine=Engine(), audio_source=Source())
    assert result["status"] == "no_subtitle"
    assert result["subtitle_absent_pages"] == []
    assert result["no_subtitle_pages"] == [1]


def test_subtitle_api_error_does_not_trigger_asr(tmp_path):
    class Source:
        @contextmanager
        def open_audio(self, **kwargs):
            raise AssertionError("字幕接口异常时不应下载音频")
            yield  # pragma: no cover

    class Client:
        def resolve(self, url): return url
        def get_video_info(self, **kwargs):
            return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "测试",
                    "owner": "UP", "pages": [{"page": 1, "cid": 101, "part": "正片"}]}
        def get_subtitle_list(self, *args, **kwargs):
            from biliscribe.api import BiliError
            raise BiliError(-412, "限流")

    with pytest.raises(BiliError, match="限流"):
        extract_one(Client(),
            "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
            "all", ["zh"], tmp_path, lambda msg: None,
            asr_engine=object(), audio_source=Source())


def test_default_markdown_chinese():
    import tempfile

    args = build_parser().parse_args(["extract", "https://www.bilibili.com/video/BV11gYd6UEPv/"])
    assert args.fmts == "md" and args.langs == "zh"
    assert args.asr == "off"
    req = ExtractReq(urls="https://www.bilibili.com/video/BV11gYd6UEPv/")
    assert req.fmts == ["md"] and req.langs == ["zh"]
    assert req.asr_local is False

    with tempfile.TemporaryDirectory() as temp:
        mgr = JobManager()
        mgr._ensure_worker = lambda: None
        job_id = mgr.create(req.urls, out_dir=temp)
        queued = mgr._q.get_nowait()
        assert queued[2] == ["md"] and queued[4] == ["zh"]
        job = mgr.get(job_id)
        assert job["stage"] == "queued"
        assert job["progress_mode"] == "waiting"
        assert job["elapsed_seconds"] >= 0


def test_job_manager_rejects_invalid_formats_before_asr_creation(
        tmp_path, monkeypatch):
    import biliscribe.service as service

    monkeypatch.setenv("BILISCRIBE_ASR_ENABLED", "true")
    monkeypatch.setattr(
        service, "ParaformerEngine",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("非法格式不得创建 ASR 模型")
        ),
    )
    manager = JobManager()

    with pytest.raises(ValueError) as raised:
        manager.create(
            "https://www.bilibili.com/video/BV11gYd6UEPv/",
            fmts=["md", "bogus"], out_dir=str(tmp_path),
            asr_enabled=True,
        )

    assert getattr(raised.value, "reason", None) == "invalid_format"
    assert manager.jobs == {}


def test_expired_credentials_are_reported():
    import tempfile
    import time
    import biliscribe.auth as auth
    old_file = auth.CRED_FILE
    with tempfile.TemporaryDirectory() as temp:
        auth.CRED_FILE = Path(temp) / "cookies.json"
        auth.CRED_FILE.write_text('{"cookies": {}, "uname": "old", "expires": 1}', encoding="utf-8")
        status = auth.login_status()
        assert status["expired"] is True
        assert status["logged_in"] is False
    auth.CRED_FILE = old_file


def test_pages_spec_garbage():
    assert parse_pages_spec("1,a,3,xx", 5) == [1, 3]
    assert parse_pages_spec("a-b,2", 5) == [2]


def test_extract_urls_tail_punct():
    text = "看看这个 https://b23.tv/abc123。还有 https://www.bilibili.com/video/BV11gYd6UEPv/）"
    urls = extract_urls(text)
    assert urls == ["https://b23.tv/abc123",
                    "https://www.bilibili.com/video/BV11gYd6UEPv/"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("all tests passed")
