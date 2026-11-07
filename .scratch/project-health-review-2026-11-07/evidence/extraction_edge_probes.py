"""Standalone mock repros for audit findings. Does not modify product code."""
import json
import sys
import tempfile
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from audit_checks import Client
from biliscribe.api import BiliError, BiliClient
import biliscribe.api as api
import biliscribe.service as service
from biliscribe.audio import BilibiliAudioSource
from biliscribe.subtitles import render

class Tracks(Client):
    def __init__(self, same_language=False, fail_second=False, malformed=False):
        self.same_language, self.fail_second, self.malformed = same_language, fail_second, malformed
    def get_subtitle_list(self, *args, **kwargs):
        return [{"lan": "ai-zh", "subtitle_url": "https://example.invalid/A"},
                {"lan": "ai-zh" if self.same_language else "ai-en", "subtitle_url": "https://example.invalid/B"}]
    def fetch_subtitle(self, url, bvid):
        if self.fail_second and url.endswith("B"):
            raise BiliError(-1, "AUDIT second track failed", reason="network_error")
        return {"unexpected": "object"} if self.malformed else [{"from": 0, "to": 1, "content": "TRACK-" + url[-1]}]

def main():
    results = {}
    with tempfile.TemporaryDirectory(prefix="biliscribe-edges-") as temp:
        base = Path(temp)
        out = base / "duplicates"
        r = service.extract_one(Tracks(same_language=True), "https://www.bilibili.com/video/BV11gYd6UEPv/",
                                ["txt"], "all", ["all"], out, lambda _: None)
        results["same_language_tracks"] = {"tracks":r["tracks"], "file_references":len(r["files"]),
            "unique_paths":len(set(r["files"])), "contents":[Path(p).read_text(encoding="utf-8") for p in r["files"]]}
        out = base / "partial"
        @contextmanager
        def partial_client(): yield Tracks(fail_second=True)
        mgr = service.JobManager(); mgr._ensure_worker = lambda: None
        with patch.object(service, "get_client", partial_client):
            jid = mgr.create("https://www.bilibili.com/video/BV11gYd6UEPv/", fmts=["txt"], langs=["all"], out_dir=str(out))
            mgr._run(*mgr._q.get_nowait())
        j = mgr.get(jid)
        results["hidden_partial_files"] = {"job_status":j["status"], "result_status":j["results"][0]["status"],
            "reported_files":j["results"][0]["files"], "actual_files":[p.name for p in out.glob("*.txt")]}
        out = base / "malformed"
        r = service.extract_one(Tracks(malformed=True), "https://www.bilibili.com/video/BV11gYd6UEPv/",
                                ["json"], "all", ["zh"], out, lambda _: None)
        results["malformed_body_export"] = {"status":r["status"], "body_type":type(json.loads(Path(r["files"][0]).read_text(encoding="utf-8"))["body"]).__name__}
        class Response:
            status_code = 200
            def raise_for_status(self): pass
            def json(self): return {"body": {"unexpected": "object"}}
        with patch.object(api, "CACHE_DIR", base / "cache"):
            c = BiliClient(setup_fingerprint=False)
            c.client.get = lambda *a, **k: Response()
            first = c.fetch_subtitle("https://aisubtitle.hdslb.com/bfs/ai_subtitle/prod/123101abcdef", "BV11gYd6UEPv")
            second = c.fetch_subtitle("https://aisubtitle.hdslb.com/bfs/ai_subtitle/prod/123101abcdef", "BV11gYd6UEPv")
            c.close()
            results["malformed_body_cache"] = {"first_type":type(first).__name__, "second_type":type(second).__name__}
        class Source:
            @contextmanager
            def open_audio(self, **kwargs): yield base / "mock.wav"
        class Engine:
            def transcribe(self, *a, **k): return []
        class ForceClient(Client):
            def get_subtitle_list(self, *a, **k): raise AssertionError("force queried tracks")
        r = service.extract_one(ForceClient(), "https://www.bilibili.com/video/BV11gYd6UEPv/", ["txt"], "all", ["zh"],
                                base / "force", lambda _: None, asr_engine=Engine(), audio_source=Source(), force_asr=True)
        results["force_empty"] = {k:r.get(k) for k in ("status", "reason", "subtitle_absent_pages")}
        class YDL:
            def __init__(self, opts): self.opts = opts
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def extract_info(self, *a, **k):
                Path(self.opts["outtmpl"].replace("%(ext)s", "m4a")).write_bytes(b"mock")
                return {"id":"BV11gYd6UEPv_p1", "webpage_url":"https://www.bilibili.com/video/BV11gYd6UEPv/?p=1", "duration":7300}
        src = BilibiliAudioSource(cookies={}, max_duration_seconds=7200, temp_dir=base, ydl_factory=YDL)
        with patch.object(BilibiliAudioSource, "_to_wav", side_effect=lambda a,b:b.write_bytes(b"mock wav")):
            with src.open_audio(bvid="BV11gYd6UEPv", aid=123, page={"page":1,"duration":7200}) as wav:
                results["duration_limit"] = {"limit":7200,"download_duration":7300,"accepted":wav.is_file()}
        body = [{"from":0,"to":1,"content":"mock transcription"}]
        meta = {"title":"audit", "lan_doc":"machine transcription", "subtitle_source":"asr",
                "asr_model":"paraformer-zh", "asr_device":"cuda", "asr_timestamp_source":"paraformer_sentence_info"}
        markers = ["machine transcription", "paraformer-zh", "cuda", "paraformer_sentence_info"]
        results["export_provenance"] = {fmt:[m for m in markers if m in render(fmt,body,meta)] for fmt in ("srt","vtt","txt","json","md")}
    (Path(__file__).parent / "extraction-edge-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
