"""Repeat existing mock benchmark; no claims about real network latency."""
import importlib.util
import json
import statistics
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("audit_existing_benchmark", ROOT / "tests/benchmark_mock.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
rows = []
for hit in (False, True):
    for pages in (1, 5):
        runs = [bench.run(pages=pages, cache_hit=hit) for _ in range(3)]
        rows.append({"cache_hit": hit, "pages_per_video": pages, "runs": runs,
                     "median_elapsed_ms": statistics.median(x["elapsed_ms"] for x in runs)})
report = {"scope": "10 videos, 3 languages, mocked network and sleeps; filesystem cache cost, not live Bilibili speed", "groups": rows}
(Path(__file__).parent / "cache-benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
for row in rows:
    print(json.dumps({k:v for k,v in row.items() if k != "runs"} | {"request_counts": [x["request_count"] for x in row["runs"]]}))
