"""Audit-only probes; no real Bilibili calls or credentials. Not product tests."""
from __future__ import annotations
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent


class Client:
    def resolve(self, url): return url
    def nav(self): return {"isLogin": True, "uname": "AUDIT-MOCK"}
    def get_video_info(self, **kwargs):
        return {"bvid": "BV11gYd6UEPv", "aid": 123, "title": "audit fixture",
                "owner": "mock", "pages": [{"page": 1, "cid": 101, "part": "one"}]}
    def get_subtitle_list(self, *args, **kwargs):
        return [{"lan": "ai-zh", "subtitle_url": "https://example.invalid/mock"}]
    def fetch_subtitle(self, *args):
        return [{"from": 1, "to": 2, "content": "mock subtitle"}]
    def polite_sleep(self): pass


@contextmanager
def mock_client(): yield Client()


def main():
    from fastapi.testclient import TestClient
    import biliscribe.service as service
    import biliscribe.web.server as web
    observations = {}
    with tempfile.TemporaryDirectory(prefix="biliscribe-health-") as temp:
        out = Path(temp) / "out"
        out.mkdir()
        with patch.object(web, "cleanup_cache"), patch.object(web, "OUTPUT_DIR", out), \
             patch.object(web, "load_credentials", return_value={"cookies": {}}), \
             patch.object(web, "login_status", return_value={"logged_in": True, "uname": "AUDIT-MOCK"}), \
             patch.object(service, "get_client", mock_client):
            app = web.create_app()
            with TestClient(app) as http:
                for label, fmts in [("valid_format", ["txt"]), ("invalid_format", ["nonsense"])]:
                    submitted = http.post("/api/extract", json={"urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
                                          "fmts": fmts, "out_dir": str(out)})
                    job = None
                    for _ in range(100):
                        if submitted.status_code != 200: break
                        job = http.get("/api/jobs/" + submitted.json()["job_id"]).json()
                        if job["status"] not in ("queued", "running"): break
                        time.sleep(.01)
                    observations[label] = {"submit_status": submitted.status_code, "job": job}
                custom = Path(temp) / "custom-output"
                custom.mkdir()
                result = service.extract_one(Client(), "https://www.bilibili.com/video/BV11gYd6UEPv/",
                                             ["txt"], "all", ["zh"], custom, lambda _: None)
                response = http.get("/api/download", params={"path": result["files"][0]})
                observations["custom_output_download"] = {"export_status": result["status"],
                    "file_exists": Path(result["files"][0]).is_file(), "http_status": response.status_code,
                    "body": response.text}
                observations["unknown_job"] = http.get("/api/jobs/not-existing").json()
        mgr = service.JobManager()
        mgr._ensure_worker = lambda: None
        with patch.object(service, "get_client", mock_client), \
             patch.object(service, "extract_one", return_value={"status": "partial", "files": ["one.txt"],
                 "asr_errors": ["P2: failed"], "tracks": 1}):
            jid = mgr.create("https://www.bilibili.com/video/BV11gYd6UEPv/", out_dir=str(out))
            mgr._run(*mgr._q.get_nowait())
            observations["partial_job"] = mgr.get(jid)
        with tempfile.TemporaryDirectory(prefix="biliscribe-build-") as buildtemp:
            target = Path(buildtemp)
            for name in ["build.mjs", "worker.mjs", "client.js", "index.html", "package.json"]:
                shutil.copy2(ROOT / "site" / name, target / name)
            qr = target / "node_modules/qrcode-generator"
            qr.mkdir(parents=True)
            shutil.copy2(ROOT / "site/node_modules/qrcode-generator/qrcode.js", qr / "qrcode.js")
            build = subprocess.run(["node", "build.mjs"], cwd=target, capture_output=True, text=True)
            check = subprocess.run(["node", "--check", "dist/server/index.js"], cwd=target, capture_output=True, text=True)
            observations["cloud_build"] = {"build_exit": build.returncode, "syntax_exit": check.returncode,
                "stderr": build.stderr + check.stderr, "bytes": (target / "dist/server/index.js").stat().st_size}
    # Temporary absolute paths describe discarded audit data, never user output.
    (HERE / "backend-probes.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2), encoding="utf-8")
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    hashes = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in tracked
              if p and (p.startswith(("biliscribe/", "tests/", "site/")) or p in ("AGENTS.md", "README.md"))
              and (ROOT / p).is_file()}
    (HERE / "product-hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    print(json.dumps({k: v if k in ("custom_output_download", "cloud_build", "unknown_job") else {
        "status": (v.get("job") or v).get("status"),
        "results": (v.get("job") or v).get("results")} for k, v in observations.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__": main()
