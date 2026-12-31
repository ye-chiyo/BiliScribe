# -*- coding: utf-8 -*-
"""Optional local ASR boundary.

The module deliberately does not import FunASR at module import time.  Users
who only export existing Bilibili subtitles keep the lightweight dependency
path and never construct an ASR model.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import inspect
from pathlib import Path
import time
from typing import Callable, Iterator, Mapping, Optional, Protocol


AsrProgressCallback = Callable[[str, Optional[float], str], None]
AudioProgressCallback = Callable[[Optional[float], str], None]


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    source: str = "asr"
    model_id: str = "paraformer-zh"
    timestamp_source: str = "paraformer_sentence_info"


class AsrEngine(Protocol):
    model_id: str

    def transcribe(self, audio_path: Path, *, language: str = "zh",
                   offset_seconds: float = 0.0,
                   progress_callback: AsrProgressCallback | None = None) -> list[Segment]: ...


class AudioSource(Protocol):
    def open_audio(self, *, bvid: str, aid: int,
                   page: Mapping,
                   progress_callback: AudioProgressCallback | None = None) -> Iterator[Path]: ...


class LocalAudioSource:
    """A local-file source used by P2 integration and tests.

    A mapping can provide one file per page number.  A single path is useful
    for a one-page mock job and is intentionally not a Bilibili downloader.
    """

    def __init__(self, audio: Path | str | Mapping[int, Path | str]):
        self._audio = audio

    @contextmanager
    def open_audio(self, *, bvid: str, aid: int,
                   page: Mapping,
                   progress_callback: AudioProgressCallback | None = None) -> Iterator[Path]:
        del bvid, aid
        audio = self._audio
        if isinstance(audio, Mapping):
            try:
                audio = audio[int(page["page"])]
            except (KeyError, TypeError, ValueError) as exc:
                raise FileNotFoundError(f"未提供 P{page.get('page')} 的本地音频") from exc
        path = Path(audio).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"本地音频不存在: {path}")
        if progress_callback:
            progress_callback(1.0, "本地音频已就绪")
        yield path


class ParaformerEngine:
    """Lazy FunASR Paraformer engine with explicit CUDA error semantics."""

    def __init__(self, *, device: str = "auto", model_id: str = "paraformer-zh"):
        self.requested_device = device
        self.model_id = model_id
        self.device: str | None = None
        self._model = None

    @staticmethod
    def _emit(progress_callback: AsrProgressCallback | None,
              stage: str, detail: str,
              fraction: float | None = None) -> None:
        if progress_callback:
            progress_callback(stage, fraction, detail)

    def _ensure_model(self, progress_callback: AsrProgressCallback | None = None):
        if self._model is not None:
            self._emit(progress_callback, "model", "复用已加载的本地识别模型", 1.0)
            return self._model
        self._emit(progress_callback, "model", "正在检查本地语音识别依赖")
        # Optional dependencies are loaded only when the ASR path is used.
        try:
            import torch
            from funasr import AutoModel
        except ImportError as exc:
            raise RuntimeError(
                "本地 ASR 依赖未安装，请按 requirements-asr.txt 安装 funasr/torch"
            ) from exc

        requested = self.requested_device.lower().strip()
        if requested not in {"auto", "cpu", "cuda"}:
            raise ValueError(f"不支持的 ASR 设备: {self.requested_device}")
        if requested == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("已指定 device='cuda'，但当前 PyTorch CUDA 不可用")
        self.device = ("cuda" if requested == "auto" and torch.cuda.is_available()
                       else requested if requested != "auto" else "cpu")
        self._emit(
            progress_callback, "model",
            f"正在加载本地识别模型（{self.device.upper()}，首次运行可能需要下载）",
        )
        auto_model_kwargs = {
            "model": self.model_id,
            "vad_model": "fsmn-vad",
            "punc_model": "ct-punc",
            "device": self.device,
        }
        try:
            sig = inspect.signature(AutoModel)
            accepts_disable_update = any(
                p.name == "disable_update" or p.kind is inspect.Parameter.VAR_KEYWORD
                for p in sig.parameters.values()
            )
        except (TypeError, ValueError):
            accepts_disable_update = True
        if accepts_disable_update:
            auto_model_kwargs["disable_update"] = True
        try:
            self._model = AutoModel(**auto_model_kwargs)
        except TypeError:
            if "disable_update" not in auto_model_kwargs:
                raise
            auto_model_kwargs.pop("disable_update", None)
            self._model = AutoModel(**auto_model_kwargs)
        self._emit(progress_callback, "model", "本地识别模型已就绪", 1.0)
        return self._model

    def transcribe(self, audio_path: Path, *, language: str = "zh",
                   offset_seconds: float = 0.0,
                   progress_callback: AsrProgressCallback | None = None) -> list[Segment]:
        if language != "zh":
            raise ValueError("Paraformer-zh 本地接口只接受 language='zh'")
        model = self._ensure_model(progress_callback)
        self._emit(progress_callback, "transcribe", "正在预处理音频并执行本地转写")
        state = {"batches": 0, "last_emit": float("-inf")}

        def report_batches(_current: int, _total: int) -> None:
            state["batches"] += 1
            now = time.monotonic()
            if now - state["last_emit"] < 0.4:
                return
            state["last_emit"] = now
            self._emit(
                progress_callback, "transcribe",
                f"正在转写音频（已处理 {state['batches']} 批语音）",
            )

        result = model.generate(
            input=str(audio_path), batch_size_s=300, sentence_timestamp=True,
            progress_callback=report_batches,
        ) or []
        self._emit(progress_callback, "transcribe", "音频转写完成，正在整理时间轴", 1.0)
        segments: list[Segment] = []
        for item in result:
            for sentence in item.get("sentence_info", []) or []:
                text = str(sentence.get("text", "")).strip()
                start = float(sentence.get("start", 0) or 0) / 1000 + offset_seconds
                end = float(sentence.get("end", 0) or 0) / 1000 + offset_seconds
                if text and end > start and start >= 0:
                    segments.append(Segment(start, end, text,
                                            model_id=self.model_id,
                                            timestamp_source="paraformer_sentence_info"))
        return sorted(segments, key=lambda segment: (segment.start, segment.end))


def segments_to_body(segments: list[Segment]) -> list[dict]:
    return [{"from": segment.start, "to": segment.end, "content": segment.text}
            for segment in segments
            if segment.text.strip() and segment.end > segment.start and segment.start >= 0]
