"""Original Web app with isolated audit-only task/auth dependencies."""
import sys
import tempfile
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import uvicorn
import biliscribe.service as service
import biliscribe.web.server as web
from contextlib import contextmanager

TEMP = tempfile.TemporaryDirectory(prefix="biliscribe-ui-audit-")
web.OUTPUT_DIR = Path(TEMP.name)
service.OUTPUT_DIR = web.OUTPUT_DIR
web.cleanup_cache = lambda: None
web.load_credentials = lambda: {"cookies": {}}
web.login_status = lambda: {"logged_in": True, "uname": "AUDIT-MOCK", "expires": None}

class Client:
    def nav(self): return {"isLogin": True, "uname": "AUDIT-MOCK"}

@contextmanager
def client(): yield Client()
service.get_client = client

def extract(client, url, fmts, pages, langs, out, log, *, on_progress=None, **kwargs):
    log("AUDIT: task payload is mocked; browser and job manager are original.")
    on_progress(.42, "model", "AUDIT：模拟模型加载", True)
    time.sleep(2)
    target = out / "audit-fixture.txt"
    target.write_text("mock subtitle", encoding="utf-8")
    partial = "p=2" in url
    return {"status": "partial" if partial else "ok", "url": url,
            "title": "AUDIT 部分成功" if partial else "AUDIT 正常结果",
            "owner": "mock", "bvid": "BV11gYd6UEPv", "pages_total": 2 if partial else 1,
            "tracks": 1, "files": [str(target)], "sources": ["asr"],
            "asr_errors": ["P2: AUDIT simulated failure"] if partial else []}
service.extract_one = extract
if __name__ == "__main__":
    uvicorn.run(web.create_app(), host="127.0.0.1", port=8877, log_level="warning")
