# -*- coding: utf-8 -*-
from pathlib import Path

import pytest

from biliscribe.audio import BilibiliAudioSource
from biliscribe.service import extract_one


class FakeYDL:
    def __init__(self, options, calls):
        self.options = options
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def extract_info(self, url, download):
        self.calls.append((url, download, self.options))
        target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
        target.write_bytes(b"downloaded audio")
        for hook in self.options["progress_hooks"]:
            hook({"status": "downloading", "downloaded_bytes": 8,
                  "total_bytes": 16})
            hook({"status": "finished", "downloaded_bytes": target.stat().st_size})
        return {"id": "BV123_p2", "webpage_url": url,
                "duration": 30}


def test_bilibili_audio_is_downloaded_converted_and_cleaned(tmp_path, monkeypatch):
    import biliscribe.audio as audio

    calls = []
    created_wavs = []

    def fake_run(command, **kwargs):
        wav_path = Path(command[-1])
        wav_path.write_bytes(b"16khz mono wav")
        created_wavs.append(wav_path)

    monkeypatch.setattr(audio.shutil, "which", lambda name: name)
    monkeypatch.setattr(audio.subprocess, "run", fake_run)
    source = BilibiliAudioSource(
        cookies={"SESSDATA": "secret", "buvid3": "device"},
        max_audio_mb=1,
        max_duration_seconds=60,
        temp_dir=tmp_path,
        ydl_factory=lambda options: FakeYDL(options, calls),
    )
    progress = []

    with source.open_audio(
            bvid="BV123", aid=456, page={"page": 2, "duration": 30},
            progress_callback=lambda fraction, detail: progress.append(
                (fraction, detail)),
    ) as wav:
        assert wav.is_file()
        assert wav.suffix == ".wav"
        assert wav.read_bytes() == b"16khz mono wav"
        assert calls[0][0] == "https://www.bilibili.com/video/BV123/?p=2"
        options = calls[0][2]
        assert options["format"] == "bestaudio/best"
        assert options["noplaylist"] is True
        cookie_path = Path(options["cookiefile"])
        cookie_text = cookie_path.read_text(encoding="utf-8")
        assert "SESSDATA\tsecret" in cookie_text
        assert "buvid3\tdevice" in cookie_text
        assert "\tTRUE\t0\t" not in cookie_text
        assert "Chrome/" in options["http_headers"]["User-Agent"]
        assert options["http_headers"]["Origin"] == "https://www.bilibili.com"
        temp_path = wav.parent

    assert progress[0][0] == 0.5
    assert any("转换格式" in detail for _, detail in progress)
    assert progress[-1][0] == 1.0
    assert not temp_path.exists()
    assert not cookie_path.exists()
    assert not created_wavs[0].exists()


def test_wrong_video_download_is_rejected(tmp_path):
    class WrongYDL(FakeYDL):
        def extract_info(self, url, download):
            return {"id": "BV999_p2", "webpage_url": url, "duration": 30}

    source = BilibiliAudioSource(
        cookies={}, temp_dir=tmp_path,
        ydl_factory=lambda options: WrongYDL(options, []),
    )
    with pytest.raises(RuntimeError, match="归属校验失败"):
        with source.open_audio(bvid="BV123", aid=456,
                               page={"page": 2, "duration": 30}):
            pass
    assert list(tmp_path.iterdir()) == []


def test_duration_limit_rejects_before_starting_download(tmp_path):
    calls = []
    source = BilibiliAudioSource(
        cookies={}, max_duration_seconds=30, temp_dir=tmp_path,
        ydl_factory=lambda options: calls.append(options),
    )

    with pytest.raises(ValueError, match="时长超过限制"):
        with source.open_audio(bvid="BV123", aid=456,
                               page={"page": 1, "duration": 31}):
            pass

    assert calls == []
    assert list(tmp_path.iterdir()) == []


def test_actual_download_duration_over_limit_is_rejected_before_transcode(
        tmp_path, monkeypatch):
    import biliscribe.audio as audio

    class ActualDurationYDL(FakeYDL):
        def extract_info(self, url, download):
            self.calls.append((url, download, self.options))
            target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
            target.write_bytes(b"downloaded audio")
            return {"id": "BV123_p1", "webpage_url": url, "duration": 31}

    temp_dirs = []
    subprocess_calls = []

    def fake_ydl(options):
        temp_dirs.append(Path(options["cookiefile"]).parent)
        return ActualDurationYDL(options, [])

    def fake_run(*args, **kwargs):
        subprocess_calls.append((args, kwargs))

    monkeypatch.setattr(audio.subprocess, "run", fake_run)
    source = BilibiliAudioSource(
        cookies={"SESSDATA": "secret"}, max_duration_seconds=30,
        temp_dir=tmp_path, ydl_factory=fake_ydl,
    )

    with pytest.raises(
            ValueError,
            match=r"音频时长超过限制 30 秒（检测值 31\.0 秒）"):
        with source.open_audio(
                bvid="BV123", aid=456, page={"page": 1, "duration": 30}):
            pass

    assert subprocess_calls == []
    assert len(temp_dirs) == 1
    assert not temp_dirs[0].exists()
    assert list(tmp_path.iterdir()) == []


def test_ffprobe_duration_over_limit_is_rejected_before_transcode(
        tmp_path, monkeypatch):
    import json
    import biliscribe.audio as audio

    class ReportedDurationYDL(FakeYDL):
        def extract_info(self, url, download):
            self.calls.append((url, download, self.options))
            target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
            target.write_bytes(b"downloaded audio")
            return {"id": "BV123_p1", "webpage_url": url, "duration": 30}

    calls = []
    ffmpeg_calls = []

    monkeypatch.setattr(audio.shutil, "which", lambda name: name)

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if Path(command[0]).name == "ffprobe":
            return audio.subprocess.CompletedProcess(
                command, 0, stdout=json.dumps(
                    {"format": {"duration": "31.0"}}),
                stderr="",
            )
        ffmpeg_calls.append((command, kwargs))

    monkeypatch.setattr(audio.subprocess, "run", fake_run)
    source = BilibiliAudioSource(
        cookies={}, max_duration_seconds=30, temp_dir=tmp_path,
        ydl_factory=lambda options: ReportedDurationYDL(options, []),
    )

    with pytest.raises(
            ValueError,
            match=r"音频时长超过限制 30 秒（检测值 31\.0 秒）"):
        with source.open_audio(
                bvid="BV123", aid=456, page={"page": 1, "duration": 30}):
            pass

    assert len(calls) == 1
    assert Path(calls[0][0][0]).name == "ffprobe"
    assert ffmpeg_calls == []
    assert list(tmp_path.iterdir()) == []


def test_extraction_never_transcodes_or_transcribes_over_limit_audio(
        tmp_path, monkeypatch):
    import biliscribe.audio as audio

    class DurationOverYDL(FakeYDL):
        def extract_info(self, url, download):
            self.calls.append((url, download, self.options))
            target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
            target.write_bytes(b"downloaded audio")
            return {"id": "BV11gYd6UEPv_p1", "webpage_url": url,
                    "duration": 31}

    class Engine:
        model_id = "should-not-load"
        device = "cpu"

        def __init__(self):
            self.calls = []

        def transcribe(self, *args, **kwargs):
            self.calls.append((args, kwargs))
            raise AssertionError("超限音频不得进入转写")

    class Client:
        def resolve(self, url):
            return url

        def get_video_info(self, **kwargs):
            return {
                "bvid": "BV11gYd6UEPv", "aid": 456, "title": "测试",
                "owner": "UP",
                "pages": [{"page": 1, "cid": 789, "part": "正片",
                           "duration": 30}],
            }

        def get_subtitle_list(self, *args, **kwargs):
            return []

    temp_dirs = []
    subprocess_calls = []
    engine = Engine()

    def fake_ydl(options):
        temp_dirs.append(Path(options["cookiefile"]).parent)
        return DurationOverYDL(options, [])

    monkeypatch.setattr(
        audio.subprocess, "run",
        lambda *args, **kwargs: subprocess_calls.append((args, kwargs)),
    )
    source = BilibiliAudioSource(
        cookies={"SESSDATA": "secret"}, max_duration_seconds=30,
        temp_dir=tmp_path, ydl_factory=fake_ydl,
    )

    result = extract_one(
        Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"],
        "all", ["zh"], tmp_path, lambda message: None,
        asr_engine=engine, audio_source=source,
    )

    assert result["status"] == "asr_error"
    assert any("音频时长超过限制 30 秒（检测值 31.0 秒）" in error
               for error in result["asr_errors"])
    assert engine.calls == []
    assert subprocess_calls == []
    assert len(temp_dirs) == 1
    assert not temp_dirs[0].exists()


def test_unknown_actual_duration_is_rejected_before_transcode(
        tmp_path, monkeypatch):
    import biliscribe.audio as audio

    class UnknownDurationYDL(FakeYDL):
        def extract_info(self, url, download):
            self.calls.append((url, download, self.options))
            target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
            target.write_bytes(b"downloaded audio")
            return {"id": "BV123_p1", "webpage_url": url}

    subprocess_calls = []

    monkeypatch.setattr(
        audio.shutil, "which",
        lambda name: "ffmpeg" if name == "ffmpeg" else None,
    )
    monkeypatch.setattr(
        audio.subprocess, "run",
        lambda *args, **kwargs: subprocess_calls.append((args, kwargs)),
    )
    source = BilibiliAudioSource(
        cookies={}, max_duration_seconds=30, temp_dir=tmp_path,
        ydl_factory=lambda options: UnknownDurationYDL(options, []),
    )

    with pytest.raises(
            RuntimeError,
            match="无法确认下载音频实际时长，拒绝转码"):
        with source.open_audio(
                bvid="BV123", aid=456, page={"page": 1, "duration": 30}):
            pass

    assert subprocess_calls == []
    assert list(tmp_path.iterdir()) == []


def test_download_size_limit_cleans_temporary_files(tmp_path, monkeypatch):
    import biliscribe.audio as audio

    def oversized_ytdlp(options):
        class Oversized(FakeYDL):
            def extract_info(self, url, download):
                target = Path(self.options["outtmpl"].replace("%(ext)s", "m4a"))
                target.write_bytes(b"0123456789")
                hook = self.options["progress_hooks"][0]
                hook({"status": "downloading", "downloaded_bytes": 10})

        return Oversized(options, [])

    monkeypatch.setattr(audio.shutil, "which", lambda name: name)
    source = BilibiliAudioSource(
        cookies={}, max_audio_mb=0.000005, max_duration_seconds=60,
        temp_dir=tmp_path, ydl_factory=oversized_ytdlp,
    )

    with pytest.raises(ValueError, match="下载音频超过大小限制"):
        with source.open_audio(bvid="BV123", aid=456,
                               page={"page": 1, "duration": 30}):
            pass

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "error_msg",
    [
        "ERROR: unable to download video data: HTTP Error 403: Forbidden",
        "ERROR: unable to download video data: HTTP Error 567: TencentEdgeOne",
    ],
)
def test_audio_download_403_and_567_surface_friendly_hint(tmp_path, error_msg):
    class BlockedYDL(FakeYDL):
        def extract_info(self, url, download):
            raise RuntimeError(error_msg)

    source = BilibiliAudioSource(
        cookies={"SESSDATA": "secret"},
        temp_dir=tmp_path,
        ydl_factory=lambda options: BlockedYDL(options, []),
    )
    with pytest.raises(RuntimeError) as raised:
        with source.open_audio(bvid="BV123", aid=456, page={"page": 1, "duration": 30}):
            pass
    msg = str(raised.value)
    assert "bilivideo.com" in msg
    assert "国内节点" in msg
    assert list(tmp_path.iterdir()) == []
