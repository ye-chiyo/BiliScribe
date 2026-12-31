# -*- coding: utf-8 -*-
"""本地 AI Agent CLI 适配器与受限沙箱执行器。

支持驱动用户本机已安装的深度研究 Agent CLI:
- dsh: DeepSeek Harness (`dsh --profile headless --json`)
- gemini: Gemini CLI (`gemini -p ... --output-format stream-json`)
- codex: OpenAI Codex CLI (`codex exec --json --output-schema ... -s read-only --search -`)
- custom: 用户自定义本地 CLI 模板(禁止 shell=True, 安全参数拆分)

每次执行均在全新空临时目录运行、剥离 BiliScribe 敏感环境变量、绝不传入 B 站凭证,
并支持实时 JSONL 事件流解析、超时硬停与子进程树强杀取消。
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol


BUILTIN_ENGINES: dict[str, dict[str, Any]] = {
    "agy": {
        "id": "agy",
        "name": "Antigravity CLI",
        "short_name": "Antigravity (agy)",
        "command": "agy",
        "description": "Google Antigravity CLI，支持 stream-json 实时事件流、内置联网搜索与 `--json-schema` 强约束结构化输出。",
        "install_hint": "请先安装并登录 Antigravity CLI（Windows：`irm https://antigravity.google/cli/install.ps1 | iex`），确保 `agy` 可用。",
        "supports_schema_flag": True,
        "supports_sandbox_flag": True,
        "supports_model_flag": True,
        "sandbox_mode": "optional_flag",
    },
    "dsh": {
        "id": "dsh",
        "name": "DeepSeek Harness",
        "short_name": "DeepSeek (dsh)",
        "command": "dsh",
        "description": "DeepSeek 开源 Agent Harness，通过无头 JSON 流模式完成深度检索与事实核查。",
        "install_hint": "请先在本机安装并登录 DeepSeek Harness，确保 `dsh` 可在命令行运行。",
        "supports_schema_flag": False,
        "supports_sandbox_flag": False,
        "supports_model_flag": False,
        "sandbox_mode": "forced_read_only",
    },
    "gemini": {
        "id": "gemini",
        "name": "Gemini CLI",
        "short_name": "Gemini CLI",
        "command": "gemini",
        "description": "Google Gemini CLI，支持 stream-json 实时事件流与内置联网检索。",
        "install_hint": "请先安装并登录 Gemini CLI（`npm i -g @google/gemini-cli`），确保 `gemini` 可用。",
        "supports_schema_flag": False,
        "supports_sandbox_flag": True,
        "supports_model_flag": True,
        "sandbox_mode": "optional_flag",
    },
    "codex": {
        "id": "codex",
        "name": "Codex CLI",
        "short_name": "Codex CLI",
        "command": "codex",
        "description": "OpenAI Codex CLI，支持只读沙箱、JSON Schema 强约束输出与 `--search` 联网核查。",
        "install_hint": "请先安装并登录 Codex CLI（`npm i -g @openai/codex`），确保 `codex` 可用。",
        "supports_schema_flag": True,
        "supports_sandbox_flag": True,
        "supports_model_flag": True,
        "sandbox_mode": "forced_read_only",
    },
    "custom": {
        "id": "custom",
        "name": "自定义本地 CLI",
        "short_name": "自定义 CLI",
        "command": "",
        "description": "填入任意支持非交互输出的本地 Agent CLI 命令模板（如 Claude Code / OpenCode）。",
        "install_hint": "支持 `{prompt_file}`、`{schema_file}`、`{work_dir}` 占位符；未写 `{prompt_file}` 时通过标准输入传入。",
        "supports_schema_flag": False,
        "supports_sandbox_flag": False,
        "supports_model_flag": False,
        "sandbox_mode": "none",
    },
}


@dataclass(frozen=True)
class EngineConfig:
    """单个本地引擎的运行配置。"""

    engine_id: str
    executable: str = ""
    model: str = ""
    extra_args: str = ""
    profile: str = "headless"
    enable_sandbox: bool = False
    custom_command: str = ""


@dataclass(frozen=True)
class AgentEvent:
    """运行过程中从本地 Agent 流式提取的进度事件。"""

    kind: str  # "stage" | "tool" | "message" | "error" | "log"
    stage: str
    message: str
    tool_name: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentRunResult:
    """本地 Agent 单次运行的完整结果。"""

    engine_id: str
    command: list[str]
    status: str  # "ok" | "error" | "cancelled" | "timeout"
    exit_code: int | None
    output_text: str
    stderr_text: str = ""
    error_message: str = ""
    tool_calls: int = 0
    tool_errors: int = 0
    events_count: int = 0
    duration_seconds: float = 0.0


EventCallback = Callable[[AgentEvent], None]


class AgentRunner(Protocol):
    """本地 Agent 执行接口，便于单元测试注入可控替身。"""

    def run(
        self,
        config: EngineConfig,
        prompt: str,
        output_schema: dict[str, Any],
        *,
        timeout_seconds: int = 300,
        cancel_event: threading.Event | None = None,
        on_event: EventCallback | None = None,
    ) -> AgentRunResult: ...


def _windows_candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    for env_key, sub in (
        ("APPDATA", "npm"),
        ("USERPROFILE", str(Path(".local") / "bin")),
        ("USERPROFILE", str(Path(".cargo") / "bin")),
        ("LOCALAPPDATA", "Programs"),
    ):
        base = os.environ.get(env_key, "").strip()
        if base:
            candidate = Path(base) / sub
            if candidate.is_dir():
                dirs.append(candidate)
    return dirs


def _windows_app_bundled_candidates(command_name: str) -> list[Path]:
    """在 Windows 上自动探测常见桌面版 AI 客户端内置的 CLI 路径。"""
    if os.name != "nt":
        return []
    key = command_name.lower()
    candidates: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA", "").strip()

    if key in ("agy", "agy.exe"):
        if local_app:
            agy_exe = Path(local_app) / "agy" / "bin" / "agy.exe"
            if agy_exe.is_file():
                candidates.append(agy_exe)

    if key in ("codex", "codex.exe"):
        if local_app:
            codex_bin_root = Path(local_app) / "OpenAI" / "Codex" / "bin"
            if codex_bin_root.is_dir():
                found = list(codex_bin_root.glob("*/codex.exe"))
                found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                candidates.extend(found)

    if key in ("dsh", "dsh.cmd", "dsh.exe"):
        try:
            import winreg

            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                subkey_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
                try:
                    root_key = winreg.OpenKey(hive, subkey_path)
                except OSError:
                    continue
                with root_key:
                    index = 0
                    while True:
                        try:
                            child_name = winreg.EnumKey(root_key, index)
                        except OSError:
                            break
                        index += 1
                        try:
                            with winreg.OpenKey(root_key, child_name) as item_key:
                                display, _ = winreg.QueryValueEx(item_key, "DisplayName")
                                if "deepseek harness" not in str(display).lower():
                                    continue
                                loc, _ = winreg.QueryValueEx(item_key, "InstallLocation")
                                loc_str = str(loc or "").strip().strip('"')
                                if loc_str:
                                    for rel in (
                                        Path("resources") / "runtime" / "cli" / "bin" / "dsh.cmd",
                                        Path("resources") / "runtime" / "cli" / "bin" / "dsh.exe",
                                    ):
                                        cand = Path(loc_str) / rel
                                        if cand.is_file():
                                            candidates.append(cand)
                        except OSError:
                            continue
        except Exception:
            pass
        if local_app:
            for base in (
                Path(local_app) / "Programs" / "DeepSeek Harness",
                Path(local_app) / "DeepSeek Harness",
            ):
                cand = base / "resources" / "runtime" / "cli" / "bin" / "dsh.cmd"
                if cand.is_file():
                    candidates.append(cand)

    return candidates


def resolve_executable(command_or_path: str) -> str | None:
    """解析本地可执行文件路径(兼容 PATH、Windows 用户目录及桌面版内置 CLI)。"""
    raw = (command_or_path or "").strip().strip('"').strip("'")
    if not raw:
        return None
    direct = Path(raw).expanduser()
    if direct.is_file():
        return str(direct.resolve())
    found = shutil.which(raw)
    if found:
        return found
    if os.name == "nt":
        exts = (".exe", ".cmd", ".bat")
        for directory in _windows_candidate_dirs():
            for ext in ("", *exts):
                candidate = directory / f"{raw}{ext}"
                if candidate.is_file():
                    return str(candidate.resolve())
        for bundled in _windows_app_bundled_candidates(raw):
            if bundled.is_file():
                return str(bundled.resolve())
    return None


def detect_engine(engine_id: str, config: EngineConfig | None = None) -> dict[str, Any]:
    """探测单个本地 AI 引擎是否已就绪。"""
    meta = BUILTIN_ENGINES.get(engine_id)
    if not meta:
        raise ValueError(f"未知本地 AI 引擎: {engine_id}")

    if engine_id == "custom":
        template = (config.custom_command if config else "").strip()
        try:
            tokens = _split_args(template)
        except ValueError as exc:
            return {
                **meta,
                "installed": False,
                "executable": "",
                "configured": bool(template),
                "parse_error": str(exc),
            }
        exe = resolve_executable(tokens[0]) if tokens else None
        return {
            **meta,
            "installed": bool(exe),
            "executable": exe or (tokens[0] if tokens else ""),
            "configured": bool(template),
        }

    preferred = (config.executable if config else "").strip() or meta["command"]
    resolved = resolve_executable(preferred)
    return {
        **meta,
        "installed": bool(resolved),
        "executable": resolved or "",
        "configured_executable": (config.executable if config else "").strip(),
    }


def detect_all_engines(
    overrides: dict[str, EngineConfig] | None = None,
) -> list[dict[str, Any]]:
    """探测所有内置与自定义引擎状态。"""
    overrides = overrides or {}
    return [
        detect_engine(engine_id, overrides.get(engine_id))
        for engine_id in ("agy", "dsh", "gemini", "codex", "custom")
    ]


def _split_args(raw: str) -> list[str]:
    text = (raw or "").strip()
    if not text:
        return []
    is_posix = os.name != "nt"
    tokens = shlex.split(text, posix=is_posix)
    if is_posix:
        return tokens
    cleaned: list[str] = []
    for tok in tokens:
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'"):
            tok = tok[1:-1]
        cleaned.append(tok)
    return cleaned


def _sanitized_env(engine_id: str | None = None) -> dict[str, str]:
    """构造子进程环境变量: 移除 BiliScribe 自身配置, 保持 UTF-8 无彩色输出, 并对 dsh 强制只读沙箱。"""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith("BILISCRIBE_")
    }
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["NO_COLOR"] = "1"
    env["CI"] = "1"
    if engine_id == "dsh":
        env["DSH_PERMISSION_MODE"] = "read-only"
    return env


def build_command(
    config: EngineConfig,
    *,
    prompt_file: Path,
    schema_file: Path,
    work_dir: Path,
) -> tuple[list[str], bool]:
    """构造安全的无 shell 命令数组, 返回 (argv, send_prompt_via_stdin)。"""
    engine_id = config.engine_id
    extra = _split_args(config.extra_args)

    if engine_id == "custom":
        tokens = _split_args(config.custom_command)
        if not tokens:
            raise ValueError("尚未配置自定义本地 CLI 命令模板")
        exe = resolve_executable(tokens[0])
        if not exe:
            raise FileNotFoundError(f"未找到自定义 CLI 可执行文件: {tokens[0]}")
        replacements = {
            "{prompt_file}": str(prompt_file),
            "{schema_file}": str(schema_file),
            "{work_dir}": str(work_dir),
        }
        uses_prompt_file = any("{prompt_file}" in tok for tok in tokens)
        argv = [exe]
        for tok in tokens[1:]:
            replaced = tok
            for k, v in replacements.items():
                replaced = replaced.replace(k, v)
            argv.append(replaced)
        argv.extend(extra)
        return argv, (not uses_prompt_file)

    meta = BUILTIN_ENGINES.get(engine_id)
    if not meta:
        raise ValueError(f"不支持的本地 AI 引擎: {engine_id}")
    exe_query = config.executable.strip() or meta["command"]
    exe = resolve_executable(exe_query)
    if not exe:
        raise FileNotFoundError(
            f"未在本机找到 {meta['name']}（`{exe_query}`）。{meta['install_hint']}"
        )

    if engine_id == "agy":
        argv = [
            exe,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--json-schema",
            str(schema_file),
            "--disable-slash-commands",
        ]
        if config.enable_sandbox:
            argv.append("--sandbox")
        if config.model.strip():
            argv.extend(["--model", config.model.strip()])
        argv.extend(extra)
        return argv, True

    if engine_id == "dsh":
        profile = (config.profile or "headless").strip() or "headless"
        argv = [exe, "--profile", profile, *extra, "--json", "-"]
        return argv, True

    if engine_id == "gemini":
        argv = [
            exe,
            "-p",
            "请严格按照标准输入中的 BiliScribe AI 测谎仪任务说明执行联网核查，并仅输出符合要求的 JSON 报告。",
            "--output-format",
            "stream-json",
        ]
        if config.enable_sandbox:
            argv.append("--sandbox")
        if config.model.strip():
            argv.extend(["-m", config.model.strip()])
        argv.extend(extra)
        return argv, True

    if engine_id == "codex":
        argv = [
            exe,
            "--search",
            "exec",
            "--json",
            "--output-schema",
            str(schema_file),
            "-s",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
        ]
        if config.model.strip():
            argv.extend(["-m", config.model.strip()])
        argv.extend(extra)
        argv.append("-")
        return argv, True

    raise ValueError(f"未实现的引擎: {engine_id}")


def probe_engine_connection(config: EngineConfig, timeout_seconds: int = 10) -> dict[str, Any]:
    """轻量校验本地引擎可执行文件是否可正常启动。"""
    engine_id = config.engine_id
    if config.extra_args and config.extra_args.strip():
        try:
            _split_args(config.extra_args)
        except ValueError as exc:
            return {
                "ok": False,
                "engine_id": engine_id,
                "message": f"附加 CLI 参数引号语法有误：{exc}",
            }
    if engine_id == "custom":
        try:
            tokens = _split_args(config.custom_command)
        except ValueError as exc:
            return {
                "ok": False,
                "engine_id": engine_id,
                "message": f"自定义命令引号语法有误：{exc}",
            }
        if not tokens:
            return {"ok": False, "engine_id": engine_id, "message": "请先填写自定义命令模板。"}
        exe = resolve_executable(tokens[0])
        if not exe:
            return {
                "ok": False,
                "engine_id": engine_id,
                "message": f"未找到可执行文件：{tokens[0]}",
            }
        probe = [exe, "--version"]
    else:
        meta = BUILTIN_ENGINES.get(engine_id)
        if not meta:
            return {"ok": False, "engine_id": engine_id, "message": f"未知引擎：{engine_id}"}
        exe_query = config.executable.strip() or meta["command"]
        exe = resolve_executable(exe_query)
        if not exe:
            return {
                "ok": False,
                "engine_id": engine_id,
                "message": f"未检测到 `{exe_query}`。{meta['install_hint']}",
            }
        probe = [exe, "--version"]

    try:
        completed = subprocess.run(
            probe,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            env=_sanitized_env(config.engine_id),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        detail = (completed.stdout or completed.stderr or "").strip().splitlines()
        first_line = detail[0][:160] if detail else "命令可正常响应"
        if completed.returncode == 0:
            return {
                "ok": True,
                "engine_id": engine_id,
                "executable": exe,
                "version": first_line,
                "message": f"CLI 可执行（版本 {first_line}；仅校验启动，未消耗额度测试模型鉴权）",
            }
        return {
            "ok": False,
            "engine_id": engine_id,
            "executable": exe,
            "message": f"可执行文件已找到，但版本检查返回码 {completed.returncode}：{first_line}",
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "engine_id": engine_id,
            "executable": exe,
            "message": f"引擎版本检查超时（{timeout_seconds}s）。",
        }
    except OSError as exc:
        return {
            "ok": False,
            "engine_id": engine_id,
            "executable": exe,
            "message": f"启动失败：{exc}",
        }


class StreamEventParser:
    """将 dsh / gemini / codex / custom 的 stdout 流解析为统一进度事件与最终正文。"""

    def __init__(self, engine_id: str):
        self.engine_id = engine_id
        self.tool_calls = 0
        self.tool_errors = 0
        self.events_count = 0
        self.last_error = ""
        self._assistant_chunks: list[str] = []
        self._final_response: str | None = None
        self._plain_lines: list[str] = []
        self._started_tool_ids: set[str] = set()
        self._synthesizing_emitted = False

    def feed_line(self, raw_line: str) -> list[AgentEvent]:
        line = raw_line.strip()
        if not line:
            return []
        self.events_count += 1
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            self._plain_lines.append(raw_line.rstrip("\r\n"))
            return []

        if not isinstance(obj, dict):
            self._plain_lines.append(line)
            return []

        events: list[AgentEvent] = []
        ev_type = str(obj.get("type") or obj.get("event") or "").lower()

        # 1) Codex CLI JSONL events
        if ev_type == "thread.started":
            events.append(AgentEvent("stage", "analyzing", "Codex 会话已启动，正在通读字幕与元信息"))
        elif ev_type == "item.started":
            item = obj.get("item") if isinstance(obj.get("item"), dict) else {}
            item_type = str(item.get("type") or "").lower()
            if item_type in ("web_search", "mcp_tool_call", "command_execution", "tool_call"):
                self.tool_calls += 1
                item_id = str(item.get("id") or "").strip()
                if item_id:
                    self._started_tool_ids.add(item_id)
                query = str(item.get("query") or item.get("command") or item.get("name") or "").strip()
                msg = (
                    f"联网/工具查证 #{self.tool_calls}：{query[:90]}"
                    if query
                    else f"发起联网/工具查证 #{self.tool_calls}（{item_type}）"
                )
                events.append(AgentEvent(
                    "tool",
                    "researching",
                    msg,
                    tool_name=item_type,
                ))
        elif ev_type == "item.completed":
            item = obj.get("item") if isinstance(obj.get("item"), dict) else {}
            item_type = str(item.get("type") or "").lower()
            if item_type in ("agent_message", "assistant_message", "message"):
                text = _extract_text_field(item)
                if text:
                    self._final_response = text
                    if _looks_like_json_report(text):
                        self._synthesizing_emitted = True
                        events.append(AgentEvent("stage", "synthesizing", "已生成结构化测谎报告，正在校验输出"))
                    else:
                        cur_stage = "researching" if self.tool_calls > 0 else "analyzing"
                        brief = " ".join(text.split())[:100]
                        events.append(AgentEvent("log", cur_stage, f"阶段进展：{brief}"))
            elif item_type == "web_search":
                query = str(item.get("query") or "").strip()
                item_id = str(item.get("id") or "").strip()
                already_counted = (
                    (item_id in self._started_tool_ids) if item_id else (self.tool_calls > 0)
                )
                if not already_counted:
                    self.tool_calls += 1
                    msg = (
                        f"已完成联网检索 #{self.tool_calls}：{query[:90]}"
                        if query
                        else f"已完成联网检索 #{self.tool_calls}"
                    )
                    events.append(AgentEvent(
                        "tool",
                        "researching",
                        msg,
                        tool_name="web_search",
                    ))
                elif query:
                    events.append(AgentEvent(
                        "log",
                        "researching",
                        f"联网检索词：{query[:90]}",
                        tool_name="web_search",
                    ))
            elif item_type == "error":
                err = _extract_error_message(item)
                self.last_error = err[:300]
                events.append(AgentEvent("error", "error", f"引擎返回错误：{err[:160]}"))
        elif ev_type == "turn.completed":
            self._synthesizing_emitted = True
            events.append(AgentEvent("stage", "synthesizing", "本轮深度核查已完成"))
        elif ev_type == "turn.failed":
            err = _extract_error_message(obj)
            self.last_error = err[:300]
            events.append(AgentEvent("error", "error", f"引擎执行失败：{err[:160]}"))

        # 2) dsh JSONL events
        elif ev_type == "session":
            if self.tool_calls == 0:
                events.append(AgentEvent("stage", "analyzing", "DeepSeek Harness 会话已建立，正在通读字幕"))
        elif ev_type == "status":
            st = str(obj.get("status") or obj.get("state") or obj.get("phase") or "").strip().lower()
            if st in ("turn_start", "thinking", "running", "start"):
                if self.tool_calls == 0:
                    events.append(AgentEvent("stage", "analyzing", "正在通读字幕、识别待核查主张与修辞边界"))
                else:
                    events.append(AgentEvent("log", "researching", "继续下一步联网查证与交叉比对"))
            elif st == "step_start":
                if self.tool_calls == 0:
                    events.append(AgentEvent("log", "analyzing", "进入新一轮字幕分析与主张拆解步骤"))
                else:
                    events.append(AgentEvent("log", "researching", "进入新一轮查证与交叉比对步骤"))
            elif st in ("turn_end", "completed", "done"):
                has_output = bool(
                    (self._final_response and self._final_response.strip())
                    or "".join(self._assistant_chunks).strip()
                )
                if self.last_error or not has_output:
                    cur_stage = "researching" if self.tool_calls > 0 else "analyzing"
                    events.append(AgentEvent("log", cur_stage, "当前轮次已结束，正在检查引擎返回状态"))
                else:
                    self._synthesizing_emitted = True
                    events.append(AgentEvent("stage", "synthesizing", "本轮深度核查已完成"))
        elif ev_type == "thinking":
            thought = _extract_text_field(obj)
            brief = " ".join(thought.split())[:100]
            if brief:
                cur_stage = "researching" if self.tool_calls > 0 else "analyzing"
                events.append(AgentEvent("log", cur_stage, f"推理分析：{brief}"))
        elif ev_type == "text":
            raw_chunk = obj.get("text")
            if not isinstance(raw_chunk, str):
                raw_chunk = obj.get("delta") if isinstance(obj.get("delta"), str) else _extract_text_field(obj)
            if raw_chunk:
                self._assistant_chunks.append(raw_chunk)
                if not self._synthesizing_emitted and _looks_like_json_report("".join(self._assistant_chunks)):
                    self._synthesizing_emitted = True
                    events.append(AgentEvent("stage", "synthesizing", "正在输出结构化测谎报告"))

        # 3) Antigravity CLI (`agy`) & Gemini CLI stream-json & shared tool events
        elif ev_type == "init":
            if self.engine_id == "agy":
                events.append(AgentEvent("stage", "analyzing", "Antigravity CLI 已初始化，正在通读字幕与元信息"))
            else:
                events.append(AgentEvent("stage", "analyzing", "Gemini CLI 已初始化，正在解析字幕"))
        elif ev_type == "step_update":
            su = obj.get("step_update") if isinstance(obj.get("step_update"), dict) else {}
            step_type = str(su.get("step_type") or "").lower()
            state = str(su.get("state") or "").upper()
            step_idx = su.get("step_index")
            step_key = f"agy_step_{step_idx}" if step_idx is not None else ""
            if step_type == "tool":
                tool_info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                name = str(su.get("tool_name") or tool_info.get("name") or "tool")
                params = tool_info.get("parameters") or tool_info.get("arguments") or tool_info.get("input") or ""
                if state == "ACTIVE":
                    if not step_key or step_key not in self._started_tool_ids:
                        if step_key:
                            self._started_tool_ids.add(step_key)
                        self.tool_calls += 1
                        hint = _brief_args(params)
                        msg = f"调用工具 #{self.tool_calls}（{name}）" + (f"：{hint}" if hint else "")
                        events.append(AgentEvent("tool", "researching", msg, tool_name=name))
                elif state == "ERROR":
                    if step_key and step_key not in self._started_tool_ids:
                        self._started_tool_ids.add(step_key)
                        self.tool_calls += 1
                    self.tool_errors += 1
                    err_raw = tool_info.get("error") or su.get("error") or {}
                    err_hint = (
                        _extract_error_message(err_raw)
                        if isinstance(err_raw, dict)
                        else str(err_raw or "工具执行失败")
                    )
                    events.append(AgentEvent(
                        "log",
                        "researching",
                        f"外部查证工具调用失败（{name}）（第 {self.tool_errors} 次）：{err_hint[:120]}",
                        tool_name=name,
                    ))
                elif state == "DONE":
                    if step_key and step_key not in self._started_tool_ids:
                        self._started_tool_ids.add(step_key)
                        self.tool_calls += 1
                        hint = _brief_args(params)
                        msg = f"调用工具 #{self.tool_calls}（{name}）" + (f"：{hint}" if hint else "")
                        events.append(AgentEvent("tool", "researching", msg, tool_name=name))
                    else:
                        events.append(AgentEvent(
                            "log",
                            "researching",
                            f"已完成外部查证（{name}），继续交叉比对",
                            tool_name=name,
                        ))
            elif step_type == "agent_response":
                delta = su.get("text_delta")
                if isinstance(delta, str) and delta:
                    self._assistant_chunks.append(delta)
                    if not self._synthesizing_emitted and _looks_like_json_report("".join(self._assistant_chunks)):
                        self._synthesizing_emitted = True
                        events.append(AgentEvent("stage", "synthesizing", "正在生成结构化测谎报告"))
                elif state == "DONE" and self.tool_calls == 0:
                    events.append(AgentEvent("log", "analyzing", "正在梳理核心主张与查证方向"))
            elif step_type == "finish" and state == "DONE":
                self._synthesizing_emitted = True
                events.append(AgentEvent("stage", "synthesizing", "本轮深度核查已完成，正在汇总结果"))
        elif ev_type in ("tool_use", "tool_call"):
            self.tool_calls += 1
            name = str(obj.get("tool_name") or obj.get("name") or obj.get("tool") or "tool")
            args = obj.get("parameters") or obj.get("arguments") or obj.get("input") or ""
            hint = _brief_args(args)
            msg = f"调用工具 #{self.tool_calls}（{name}）" + (f"：{hint}" if hint else "")
            events.append(AgentEvent("tool", "researching", msg, tool_name=name))
        elif ev_type == "tool_result":
            status_val = str(obj.get("status") or "").strip().lower()
            is_err = (
                status_val == "error"
                or obj.get("is_error") is True
                or obj.get("ok") is False
            )
            name = str(obj.get("tool_name") or obj.get("name") or obj.get("tool") or "").strip()
            if is_err:
                self.tool_errors += 1
                err_hint = _extract_error_message(obj)
                label = f"（{name}）" if name else ""
                events.append(AgentEvent(
                    "log",
                    "researching",
                    f"外部查证工具调用失败{label}（第 {self.tool_errors} 次）：{err_hint[:120]}",
                    tool_name=name,
                ))
            else:
                events.append(AgentEvent(
                    "log",
                    "researching",
                    "已获取一条外部查证结果，继续交叉比对",
                    tool_name=name,
                ))
        elif ev_type == "message":
            role = str(obj.get("role") or "").lower()
            content = _extract_text_field(obj)
            if role in ("assistant", "model", "") and content:
                if obj.get("delta"):
                    self._assistant_chunks.append(content)
                else:
                    self._assistant_chunks = [content]
        elif ev_type in ("result", "final", "done", "assistant"):
            res_obj = obj.get("result")
            if isinstance(res_obj, dict):
                res_status = str(res_obj.get("status") or "").strip().upper()
                if res_status in ("ERROR", "FAILED"):
                    err = _extract_error_message(res_obj)
                    self.last_error = err[:300]
                    events.append(AgentEvent("error", "error", f"引擎返回错误：{err[:160]}"))
                else:
                    structured = res_obj.get("structured_output")
                    if isinstance(structured, dict) and structured:
                        text = json.dumps(structured, ensure_ascii=False)
                    else:
                        text = _extract_text_field(res_obj)
                    if text:
                        self._final_response = text
                        self._synthesizing_emitted = True
                        events.append(AgentEvent("stage", "synthesizing", "已收到最终核查结果"))
            else:
                text = _extract_text_field(obj)
                if text:
                    self._final_response = text
                    self._synthesizing_emitted = True
                    events.append(AgentEvent("stage", "synthesizing", "已收到最终核查结果"))
        elif ev_type == "error":
            err = _extract_error_message(obj)
            self.last_error = err[:300]
            events.append(AgentEvent("error", "error", f"引擎返回错误：{err[:160]}"))
        else:
            # Handle single-JSON-object output (e.g. `gemini --output-format json` or raw report JSON)
            if "overview" in obj and "claims" in obj:
                self._final_response = line
            elif "response" in obj and isinstance(obj["response"], str):
                self._final_response = obj["response"]
            elif "output" in obj and isinstance(obj["output"], str):
                self._final_response = obj["output"]
            elif "content" in obj and isinstance(obj["content"], str) and not ev_type:
                self._assistant_chunks.append(obj["content"])

        return events

    def final_text(self) -> str:
        if self._final_response is not None and self._final_response.strip():
            return self._final_response.strip()
        if self._assistant_chunks:
            joined = "".join(self._assistant_chunks).strip()
            if joined:
                return joined
        return "\n".join(self._plain_lines).strip()


def _looks_like_json_report(text: str) -> bool:
    stripped = (text or "").strip()
    if not stripped:
        return False
    if "```json" in stripped.lower():
        return True
    if stripped.startswith("{") and ('"overview"' in stripped or '"claims"' in stripped):
        return True
    return False


def _extract_nested_json_error(raw: str) -> str:
    """从包含嵌套 JSON 的报错文本（如 HTTP 403 {"error":{"message":"..."}}）提取简洁摘要。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        prefix = text[:start].strip().rstrip(":：- ")
        candidate = text[start:end + 1]
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            extracted = ""
            err_node = parsed.get("error")
            if isinstance(err_node, dict):
                for key in ("message", "detail", "reason", "code"):
                    val = err_node.get(key)
                    if isinstance(val, str) and val.strip():
                        extracted = val.strip()
                        break
            if not extracted:
                for key in ("message", "detail", "reason", "error"):
                    val = parsed.get(key)
                    if isinstance(val, str) and val.strip():
                        extracted = val.strip()
                        break
            if extracted:
                return f"{prefix}: {extracted}" if prefix else extracted
    return text


def _extract_error_message(obj: dict[str, Any]) -> str:
    msg = obj.get("message")
    if isinstance(msg, str) and msg.strip():
        return _extract_nested_json_error(msg)
    err = obj.get("error")
    if isinstance(err, dict):
        nested = err.get("message") or err.get("detail") or err.get("reason") or err.get("code")
        if isinstance(nested, str) and nested.strip():
            return _extract_nested_json_error(nested)
        if isinstance(err.get("error"), dict):
            deep = err["error"].get("message") or err["error"].get("detail")
            if isinstance(deep, str) and deep.strip():
                return _extract_nested_json_error(deep)
    elif isinstance(err, str) and err.strip():
        return _extract_nested_json_error(err)
    detail = obj.get("detail")
    if isinstance(detail, str) and detail.strip():
        return _extract_nested_json_error(detail)
    res = obj.get("result")
    if isinstance(res, str) and res.strip():
        return _extract_nested_json_error(res)
    return _extract_nested_json_error(json.dumps(obj, ensure_ascii=False))


def _extract_text_field(obj: dict[str, Any]) -> str:
    for key in ("text", "response", "result", "content", "output", "message"):
        val = obj.get(key)
        if isinstance(val, str) and val.strip():
            return val
        if isinstance(val, list):
            parts = []
            for part in val:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
            if parts:
                return "".join(parts)
    return ""


def _brief_args(args: Any) -> str:
    if isinstance(args, dict):
        for key in ("query", "q", "url", "search_query", "prompt", "keyword"):
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()[:80]
        for key in ("queries", "urls", "keywords"):
            val = args.get(key)
            if isinstance(val, list):
                items = [str(item).strip() for item in val if isinstance(item, str) and item.strip()]
                if items:
                    return " / ".join(items)[:80]
        raw = json.dumps(args, ensure_ascii=False)
        return raw[:80]
    text = str(args or "").strip()
    return text[:80]


def _pick_stderr_hint(stderr_lines: list[str]) -> str:
    """从 stderr 中优先提取真实报错行，跳过 Node.js 版本尾行与堆栈帧。"""
    if not stderr_lines:
        return ""
    for line in stderr_lines:
        stripped = line.strip()
        if stripped.startswith(("Error:", "TypeError:", "SyntaxError:", "dsh:", "codex:")):
            return _extract_nested_json_error(stripped)
    for line in reversed(stderr_lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("at ", "Node.js v")):
            continue
        return _extract_nested_json_error(stripped)
    return _extract_nested_json_error(stderr_lines[-1].strip())


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    """跨平台终止子进程树, 防止 CLI 衍生的子进程残留。"""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass


class SubprocessAgentRunner:
    """在隔离临时目录中启动本地 Agent CLI 并流式采集事件。"""

    def run(
        self,
        config: EngineConfig,
        prompt: str,
        output_schema: dict[str, Any],
        *,
        timeout_seconds: int = 300,
        cancel_event: threading.Event | None = None,
        on_event: EventCallback | None = None,
    ) -> AgentRunResult:
        started = time.monotonic()
        cancel_event = cancel_event or threading.Event()
        timeout_seconds = max(15, int(timeout_seconds or 300))

        def emit(event: AgentEvent) -> None:
            if on_event:
                try:
                    on_event(event)
                except Exception:
                    pass

        with tempfile.TemporaryDirectory(
            prefix="biliscribe-audit-",
            ignore_cleanup_errors=True,
        ) as tmp_dir:
            work_dir = Path(tmp_dir)
            prompt_file = work_dir / "audit_prompt.md"
            schema_file = work_dir / "audit_schema.json"
            prompt_file.write_text(prompt, encoding="utf-8")
            schema_file.write_text(
                json.dumps(output_schema, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            try:
                argv, use_stdin = build_command(
                    config,
                    prompt_file=prompt_file,
                    schema_file=schema_file,
                    work_dir=work_dir,
                )
            except (FileNotFoundError, ValueError) as exc:
                return AgentRunResult(
                    engine_id=config.engine_id,
                    command=[],
                    status="error",
                    exit_code=None,
                    output_text="",
                    error_message=str(exc),
                    duration_seconds=round(time.monotonic() - started, 2),
                )

            if cancel_event.is_set():
                return AgentRunResult(
                    engine_id=config.engine_id,
                    command=argv,
                    status="cancelled",
                    exit_code=None,
                    output_text="",
                    error_message="用户已取消核查。",
                    duration_seconds=round(time.monotonic() - started, 2),
                )

            emit(AgentEvent(
                "stage",
                "launching",
                f"正在隔离沙箱中启动本地引擎 {BUILTIN_ENGINES.get(config.engine_id, {}).get('name', config.engine_id)}",
            ))

            popen_kwargs: dict[str, Any] = {
                "cwd": str(work_dir),
                "env": _sanitized_env(config.engine_id),
                "stdin": subprocess.PIPE if use_stdin else subprocess.DEVNULL,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.PIPE,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "bufsize": 1,
            }
            if os.name == "nt":
                popen_kwargs["creationflags"] = (
                    getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                )
            else:
                popen_kwargs["start_new_session"] = True

            try:
                proc = subprocess.Popen(argv, **popen_kwargs)
            except OSError as exc:
                return AgentRunResult(
                    engine_id=config.engine_id,
                    command=argv,
                    status="error",
                    exit_code=None,
                    output_text="",
                    error_message=f"无法启动本地引擎：{exc}",
                    duration_seconds=round(time.monotonic() - started, 2),
                )

            parser = StreamEventParser(config.engine_id)
            stderr_lines: list[str] = []

            def feed_stdin() -> None:
                if not use_stdin or proc.stdin is None:
                    return
                try:
                    if config.engine_id == "agy":
                        payload = json.dumps(
                            {"event": "user", "message": {"content": prompt}},
                            ensure_ascii=False,
                        ) + "\n"
                        proc.stdin.write(payload)
                    else:
                        proc.stdin.write(prompt)
                    proc.stdin.flush()
                except OSError:
                    pass
                finally:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass

            def read_stdout() -> None:
                if proc.stdout is None:
                    return
                try:
                    for line in proc.stdout:
                        for event in parser.feed_line(line):
                            emit(event)
                except OSError:
                    pass

            def read_stderr() -> None:
                if proc.stderr is None:
                    return
                try:
                    for line in proc.stderr:
                        cleaned = line.rstrip("\r\n")
                        if cleaned:
                            stderr_lines.append(cleaned)
                            if len(stderr_lines) > 120:
                                del stderr_lines[:-120]
                            if "reasoning:" in cleaned.lower():
                                cur_stage = (
                                    "synthesizing"
                                    if parser._synthesizing_emitted
                                    else ("researching" if parser.tool_calls > 0 else "analyzing")
                                )
                                emit(AgentEvent("log", cur_stage, cleaned[:120]))
                except OSError:
                    pass

            t_in = threading.Thread(target=feed_stdin, daemon=True)
            t_out = threading.Thread(target=read_stdout, daemon=True)
            t_err = threading.Thread(target=read_stderr, daemon=True)
            t_in.start()
            t_out.start()
            t_err.start()

            status = "ok"
            error_message = ""
            while proc.poll() is None:
                if cancel_event.is_set():
                    status = "cancelled"
                    error_message = "用户已取消核查。"
                    _terminate_process_tree(proc)
                    break
                if time.monotonic() - started >= timeout_seconds:
                    status = "timeout"
                    error_message = f"本地 AI 引擎核查超过 {timeout_seconds} 秒已自动停止，可重试或调大超时上限。"
                    _terminate_process_tree(proc)
                    break
                time.sleep(0.1)

            t_in.join(timeout=2)
            t_out.join(timeout=3)
            t_err.join(timeout=2)

            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                _terminate_process_tree(proc)
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass

            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass

            exit_code = proc.poll()
            output_text = parser.final_text()
            stderr_text = "\n".join(stderr_lines).strip()
            duration = round(time.monotonic() - started, 2)

            if status == "ok":
                if exit_code != 0:
                    status = "error"
                    hint = (
                        parser.last_error
                        or _pick_stderr_hint(stderr_lines)
                        or f"进程退出码 {exit_code}"
                    )
                    error_message = f"本地引擎执行失败（退出码 {exit_code}）：{hint[:220]}"
                elif not output_text:
                    status = "error"
                    if parser.last_error:
                        error_message = f"本地引擎未返回核查正文：{parser.last_error[:220]}"
                    else:
                        error_message = "本地引擎已完成运行，但未返回任何核查正文。"

            return AgentRunResult(
                engine_id=config.engine_id,
                command=argv,
                status=status,
                exit_code=exit_code,
                output_text=output_text,
                stderr_text=stderr_text,
                error_message=error_message,
                tool_calls=parser.tool_calls,
                tool_errors=parser.tool_errors,
                events_count=parser.events_count,
                duration_seconds=duration,
            )
