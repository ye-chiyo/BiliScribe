"""Measure existing Paraformer engine with cached local model paths only."""
import hashlib
import json
import os
import statistics
import sys
import tempfile
import time
import wave
import unicodedata
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
CACHE = Path(r"D:\AI\BiliScribe-model-cache\models")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["MODELSCOPE_CACHE"] = str(CACHE.parent)
os.environ["HF_HOME"] = str(CACHE.parent / "huggingface")

def main():
    start = time.perf_counter()
    import torch
    import funasr
    from biliscribe.asr import ParaformerEngine
    imports = time.perf_counter() - start
    paths = {"model": CACHE / "iic--speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch/snapshots/master",
             "vad_model": CACHE / "iic--speech_fsmn_vad_zh-cn-16k-common-pytorch/snapshots/master",
             "punc_model": CACHE / "iic--punc_ct-transformer_cn-en-common-vocab471067-large/snapshots/master"}
    original = funasr.AutoModel
    def cached_model(**kwargs):
        kwargs.update({k: str(v) for k, v in paths.items()})
        kwargs.update(disable_update=True)
        return original(**kwargs)
    source = paths["model"] / "example/asr_example.wav"
    with wave.open(str(source)) as wav:
        duration = wav.getnframes() / wav.getframerate()
    engine = ParaformerEngine(device="cuda" if torch.cuda.is_available() else "cpu")
    events = []
    def progress(stage, fraction, detail): events.append({"stage": stage, "fraction": fraction, "detail": detail})
    with patch.object(funasr, "AutoModel", cached_model):
        start = time.perf_counter()
        engine._ensure_model(progress)
        loading = time.perf_counter() - start
        runs = []
        for _ in range(4):
            start = time.perf_counter()
            segments = engine.transcribe(source, progress_callback=progress)
            elapsed = time.perf_counter() - start
            runs.append({"seconds": elapsed, "rtf": elapsed / duration,
                         "segments": [{"start": s.start, "end": s.end, "text": s.text,
                                       "timestamp_source": s.timestamp_source} for s in segments]})
        with tempfile.TemporaryDirectory(prefix="biliscribe-silence-") as temp:
            silence = Path(temp) / "silence.wav"
            with wave.open(str(silence), "wb") as wav:
                wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000)
                wav.writeframes(b"\0\0" * 32000)
            start = time.perf_counter()
            silent_segments = engine.transcribe(silence)
            silent_elapsed = time.perf_counter() - start
    quality = []
    manifest = HERE / "synthetic-audio/manifest.json"
    def normalize(text):
        return "".join(c for c in text if not c.isspace() and not unicodedata.category(c).startswith("P"))
    def distance(a, b):
        row = list(range(len(b) + 1))
        for i, x in enumerate(a, 1):
            new = [i]
            for j, y in enumerate(b, 1):
                new.append(min(new[-1] + 1, row[j] + 1, row[j-1] + (x != y)))
            row = new
        return row[-1]
    if manifest.exists():
        for sample in json.loads(manifest.read_text(encoding="utf-8"))["samples"]:
            audio = manifest.parent / (sample["id"] + ".wav")
            with wave.open(str(audio)) as wav:
                seconds = wav.getnframes() / wav.getframerate()
            start = time.perf_counter()
            produced = engine.transcribe(audio)
            elapsed = time.perf_counter() - start
            text = "".join(s.text for s in produced)
            ref, hyp = normalize(sample["text"]), normalize(text)
            errors = distance(ref, hyp)
            quality.append({"id": sample["id"], "source": "synthetic Windows TTS; no natural speech quality claim",
                "sha256": hashlib.sha256(audio.read_bytes()).hexdigest(), "reference": sample["text"],
                "hypothesis": text, "normalization": "remove Unicode punctuation and whitespace only; numbers not normalized",
                "reference_chars": len(ref), "edit_distance": errors, "cer": errors / len(ref),
                "duration_seconds": seconds, "elapsed_seconds": elapsed, "rtf": elapsed / seconds,
                "segments": [{"start": s.start, "end": s.end, "text": s.text} for s in produced]})
    report = {"scope": "Local cached official sample; current engine, local model path overrides, no Bilibili. Other GPU workloads present; not a clean-device benchmark.",
              "python": sys.version, "torch": torch.__version__, "funasr": funasr.__version__,
              "device": engine.device, "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
              "sample_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "sample_seconds": duration,
              "import_seconds": imports, "load_seconds": loading, "runs": runs,
              "warm_median_seconds": statistics.median(x["seconds"] for x in runs[1:]),
              "warm_median_rtf": statistics.median(x["rtf"] for x in runs[1:]),
              "silence_seconds": silent_elapsed, "silence_segments": len(silent_segments),
              "peak_gpu_allocated_bytes": torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None,
              "quality_limit": "No independent human-checked reference. CER/WER and general quality remain unverified.",
              "synthetic_quality": quality,
              "events": events}
    (HERE / "asr-runtime.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k not in ("events", "runs")}, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
