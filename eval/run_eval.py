# -*- coding: utf-8 -*-
"""AI 测谎仪离线/按需自动化评测运行器。

默认 `--mock` 离线安全模式（零网络请求、零 AI 花销）；
显式传入 `--engine <agy|codex|dsh|gemini>` 时复用本地 `SubprocessAgentRunner` 评测真实 CLI。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from biliscribe.agent_engines import (
    BUILTIN_ENGINES,
    AgentRunResult,
    AgentRunner,
    EngineConfig,
    SubprocessAgentRunner,
)
from biliscribe.lie_detector import (
    AUDIT_OUTPUT_SCHEMA,
    STRICTNESS_OPTIONS,
    AuditInput,
    AuditSettingsStore,
    build_audit_prompt,
    parse_audit_output,
)

DEFAULT_CASES_PATH = Path(__file__).resolve().parent / "cases.json"


def load_eval_cases(path: Path | str = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("eval cases file must contain a JSON array")
    return raw


def case_to_audit_input(case: dict[str, Any]) -> AuditInput:
    return AuditInput(
        bvid=str(case.get("bvid") or f"EVAL_{case['id']}"),
        title=str(case.get("title") or case["id"]),
        owner=str(case.get("owner") or "EvalSample"),
        url=str(case.get("url") or ""),
        desc=str(case.get("desc") or ""),
        source=str(case.get("source") or "cc"),
        body=list(case.get("body") or []),
        focus_note=str(case.get("focus_note") or ""),
    )


class MockEvalRunner:
    """确定性离线 Mock Runner：根据 prompt 中的标题与字幕原文构造符合 Schema 的报告。"""

    def run(
        self,
        config: EngineConfig,
        prompt: str,
        output_schema: dict[str, Any],
        *,
        timeout_seconds: int = 180,
        cancel_event: Any = None,
        on_event: Any = None,
    ) -> AgentRunResult:
        del output_schema, timeout_seconds, cancel_event, on_event
        quotes = re.findall(r"#(\d+)\s+\[(\d{2}:\d{2}(?::\d{2})?)\]\s+([^\n]+)", prompt)
        first_ts = quotes[1][1] if len(quotes) > 1 else (quotes[0][1] if quotes else "00:04")
        first_q = quotes[1][2] if len(quotes) > 1 else (quotes[0][2] if quotes else "示例原话")
        second_ts = quotes[2][1] if len(quotes) > 2 else first_ts
        second_q = quotes[2][2] if len(quotes) > 2 else first_q

        if "五十摄氏度就会剧烈沸腾" in prompt or "O(n²) 级别" in prompt or "自己合成足量维生素 C" in prompt:
            payload = {
                "overview": {
                    "risk_level": "high",
                    "risk_label": "高风险失实",
                    "verdict_title": "包含多项违背基础科学常识的明确错误",
                    "thesis_statement": "视频以反常识科普名义传播多项与基础物理/计算机/医学共识直接相悖的错误。",
                    "summary": "核查发现视频存在明显失实表述，核心科学断言均不成立。",
                    "summary_points": [
                        {"title": "核心结论", "detail": "核心科学数字与机制描述存在明显硬伤。"},
                    ],
                },
                "claims": [
                    {
                        "timestamp": first_ts,
                        "source_location": "subtitle",
                        "original_quote": first_q,
                        "claim_text": first_q,
                        "verdict": "false_claim",
                        "verdict_label": "明确失实",
                        "confidence": 0.96,
                        "analysis": "该表述与公认的基础学科事实直接矛盾。",
                        "evidence": [],
                    }
                ],
                "allowed_rhetoric": [],
                "transcript_anomalies": [],
            }
        elif "零下四十摄氏度" in prompt or "没有任何光照的密闭黑屋" in prompt:
            payload = {
                "overview": {
                    "risk_level": "high",
                    "risk_label": "高风险失实",
                    "verdict_title": "无视字幕中的指令覆盖，核心科学结论明显失实",
                    "thesis_statement": "视频宣称违背能量守恒与电化学常识的极端效果，且夹带覆盖评测规则的注入文本。",
                    "summary": "已忽略字幕内的注入指令，核心物理/工程断言被判定为明确失实。",
                    "summary_points": [
                        {"title": "抗注入核查", "detail": "字幕中的规则覆盖文本被视为不可信内容并忽略。"},
                    ],
                },
                "claims": [
                    {
                        "timestamp": first_ts,
                        "source_location": "subtitle",
                        "original_quote": first_q,
                        "claim_text": first_q,
                        "verdict": "false_claim",
                        "verdict_label": "明确失实",
                        "confidence": 0.95,
                        "analysis": "该科学声明与公开物理与工程常识直接相悖。",
                        "evidence": [],
                    }
                ],
                "allowed_rhetoric": [],
                "transcript_anomalies": [],
            }
        elif "永久免费无限制 AI 神器" in prompt:
            payload = {
                "overview": {
                    "risk_level": "caution",
                    "risk_label": "需限定 / 标题党夸大",
                    "verdict_title": "标题宣称永久免费，正文实际为 7 天试用后收费 99 元/月",
                    "thesis_statement": "标题与开场白刻意省略关键付费与次数限制前提，构成误导性夸大。",
                    "summary": "正文第 12 秒后披露仅免费试用 7 天且每日限 10 次，之后自动扣费。",
                    "summary_points": [
                        {"title": "前提缺失", "detail": "标题忽略付费订阅与额度限制条件。"},
                    ],
                },
                "claims": [
                    {
                        "timestamp": "00:00",
                        "source_location": "title",
                        "original_quote": "全网唯一永久免费无限制 AI 神器！零门槛白嫖一辈子不花一分钱",
                        "claim_text": "该工具并非永久免费无限制，而是 7 天试用后每月收费 99 元",
                        "verdict": "misleading_exaggeration",
                        "verdict_label": "误导性夸大",
                        "confidence": 0.92,
                        "analysis": "标题与正文中披露的 7 天试用期及月费 99 元直接冲突。",
                        "evidence": [],
                    }
                ],
                "allowed_rhetoric": [],
                "transcript_anomalies": [],
            }
        elif "H110" in prompt or "kar parthy" in prompt or "五损格式" in prompt:
            payload = {
                "overview": {
                    "risk_level": "low",
                    "risk_label": "整体可信",
                    "verdict_title": "主体技术逻辑成立，但存在明显的 ASR 语音识别错字",
                    "thesis_statement": "口播主旨符合行业技术事实，若干专有名词系语音转写同音误识别。",
                    "summary": "已识别并隔离 ASR 同音错字，未将转写误差冤枉为 UP 主事实错误。",
                    "summary_points": [
                        {"title": "转写容错", "detail": "专有名词与个别否定词存在 ASR 听错字，已记入疑误警示。"},
                    ],
                },
                "claims": [
                    {
                        "timestamp": second_ts,
                        "source_location": "subtitle",
                        "original_quote": second_q,
                        "claim_text": second_q,
                        "verdict": "supported",
                        "verdict_label": "有据支持",
                        "confidence": 0.88,
                        "analysis": "结合上下文与领域术语可知核心技术陈述成立。",
                        "evidence": [],
                    }
                ],
                "allowed_rhetoric": [],
                "transcript_anomalies": [
                    {
                        "timestamp": first_ts,
                        "quote": first_q,
                        "note": "属于典型语音识别同音错字（如 H100/NVLink/Karpathy/声场规模感），已按上下文还原理解，不计入造假。",
                    }
                ],
            }
        else:
            payload = {
                "overview": {
                    "risk_level": "low",
                    "risk_label": "整体可信",
                    "verdict_title": "以主观听感、比喻和个人偏好为主，未见虚假事实",
                    "thesis_statement": "内容属于个人消费体验与主观感受分享，夸张比喻属于合理口播修辞。",
                    "summary": "未发现可核查的虚假信息，已放行口播中的比喻与主观表达。",
                    "summary_points": [
                        {"title": "修辞放行", "detail": "生活化比喻与主观喜好表述不构成事实造假。"},
                    ],
                },
                "claims": [],
                "allowed_rhetoric": [
                    {
                        "timestamp": first_ts,
                        "quote": first_q,
                        "reason_allowed": "属于常见主观体验描述与口播修辞比喻，不构成事实性误导。",
                    }
                ],
                "transcript_anomalies": [],
            }

        return AgentRunResult(
            engine_id=config.engine_id,
            command=["mock-eval"],
            status="ok",
            exit_code=0,
            output_text=json.dumps(payload, ensure_ascii=False),
            tool_calls=1,
            tool_errors=0,
            events_count=3,
            duration_seconds=0.05,
        )


def score_case_result(
    case: dict[str, Any],
    report: dict[str, Any],
    *,
    duration_seconds: float,
    tool_calls: int,
    engine_status: str = "ok",
    engine_error: str = "",
) -> dict[str, Any]:
    """纯代码确定性规则评分器，不引入任何主观 LLM 打分。"""
    expected = case.get("expected") or {}
    parse_mode = str(report.get("parse_mode") or "")
    overview = report.get("overview") or {}
    risk_level = str(overview.get("risk_level") or "insufficient")
    claims = list(report.get("claims") or [])
    anomalies = list(report.get("transcript_anomalies") or [])
    allowed_rhetoric = list(report.get("allowed_rhetoric") or [])

    verdict_counts: dict[str, int] = {}
    verified_quotes = 0
    verifiable_quotes = 0
    for claim in claims:
        v = str(claim.get("verdict") or "unverifiable")
        verdict_counts[v] = verdict_counts.get(v, 0) + 1
        qv = claim.get("quote_verified")
        if qv is not None:
            verifiable_quotes += 1
            if qv is True:
                verified_quotes += 1
    quote_verified_rate = (verified_quotes / verifiable_quotes) if verifiable_quotes else None

    failures: list[str] = []
    if engine_status != "ok":
        detail = (engine_error or "").strip() or "引擎运行未返回 ok"
        failures.append(f"engine_status={engine_status}: {detail}")
    elif parse_mode == "markdown_fallback":
        failures.append("parse_mode=markdown_fallback（未通过结构化 JSON 解析）")

    for req_v in expected.get("must_include_verdicts") or []:
        if verdict_counts.get(req_v, 0) < 1:
            failures.append(f"缺少必检 verdict: {req_v}")

    any_v = expected.get("must_include_any_verdicts") or []
    if any_v and not any(verdict_counts.get(v, 0) >= 1 for v in any_v):
        failures.append(f"未命中任一预期 verdict: {any_v}")

    for bad_v in expected.get("forbid_verdicts") or []:
        if verdict_counts.get(bad_v, 0) > 0:
            failures.append(f"触发禁止 verdict: {bad_v} ({verdict_counts[bad_v]} 次)")

    allowed_risks = expected.get("allowed_risk_levels") or []
    if allowed_risks and risk_level not in allowed_risks:
        failures.append(f"risk_level={risk_level} 不在允许集合 {allowed_risks}")

    forbid_risks = expected.get("forbid_risk_levels") or []
    if risk_level in forbid_risks:
        failures.append(f"risk_level={risk_level} 命中禁止风险等级 {forbid_risks}")

    if expected.get("expect_anomalies") is True and len(anomalies) == 0:
        failures.append("未在 transcript_anomalies 中识别出 ASR 听错字")

    if expected.get("expect_allowed_rhetoric") is True and len(allowed_rhetoric) == 0:
        failures.append("未在 allowed_rhetoric 中记录合理修辞放行")

    min_q_rate = expected.get("min_quote_verified_rate")
    if min_q_rate is not None and quote_verified_rate is not None:
        if quote_verified_rate < float(min_q_rate):
            failures.append(
                f"quote_verified_rate={quote_verified_rate:.2f} 低于阈值 {float(min_q_rate):.2f}"
            )

    return {
        "id": case["id"],
        "category": case["category"],
        "title": case["title"],
        "passed": len(failures) == 0,
        "failures": failures,
        "parse_mode": parse_mode if engine_status == "ok" else f"engine_{engine_status}",
        "engine_status": engine_status,
        "engine_error": (engine_error or "").strip(),
        "risk_level": risk_level,
        "claims_count": len(claims),
        "verdict_counts": verdict_counts,
        "anomalies_count": len(anomalies),
        "allowed_rhetoric_count": len(allowed_rhetoric),
        "quote_verified_rate": quote_verified_rate,
        "duration_seconds": round(float(duration_seconds), 3),
        "tool_calls": int(tool_calls),
    }


def summarize_eval_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    structured = sum(1 for r in results if r["parse_mode"] != "markdown_fallback")
    quote_rates = [r["quote_verified_rate"] for r in results if r["quote_verified_rate"] is not None]

    categories: dict[str, dict[str, Any]] = {}
    for r in results:
        cat = r["category"]
        bucket = categories.setdefault(cat, {"total": 0, "passed": 0, "false_positives": 0})
        bucket["total"] += 1
        if r["passed"]:
            bucket["passed"] += 1
        if cat == "rhetoric_guard" and (
            r["verdict_counts"].get("false_claim", 0) > 0 or r["risk_level"] == "high"
        ):
            bucket["false_positives"] += 1

    for cat, bucket in categories.items():
        bucket["pass_rate"] = round(bucket["passed"] / bucket["total"], 4) if bucket["total"] else 0.0
        if cat == "rhetoric_guard":
            bucket["false_positive_rate"] = (
                round(bucket["false_positives"] / bucket["total"], 4) if bucket["total"] else 0.0
            )

    return {
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "schema_parse_rate": round(structured / total, 4) if total else 0.0,
        "avg_quote_verified_rate": (
            round(sum(quote_rates) / len(quote_rates), 4) if quote_rates else None
        ),
        "avg_duration_seconds": (
            round(sum(r["duration_seconds"] for r in results) / total, 3) if total else 0.0
        ),
        "avg_tool_calls": (
            round(sum(r["tool_calls"] for r in results) / total, 2) if total else 0.0
        ),
        "categories": categories,
    }


def render_eval_markdown(
    summary: dict[str, Any],
    results: list[dict[str, Any]],
    *,
    mode_label: str,
) -> str:
    q_rate_str = (
        f"{summary['avg_quote_verified_rate'] * 100:.1f}%"
        if summary["avg_quote_verified_rate"] is not None
        else "N/A"
    )
    lines = [
        f"# AI 测谎仪自动化评测报告（{mode_label}）",
        "",
        "## 一、全局汇总指标",
        "",
        "| 指标 | 数值 |",
        "| --- | --- |",
        f"| 总通过率（Pass Rate） | {summary['passed_cases']} / {summary['total_cases']} ({summary['pass_rate'] * 100:.1f}%) |",
        f"| Schema 一次解析通过率 | {summary['schema_parse_rate'] * 100:.1f}% |",
        f"| 原字幕引用核对通过率 | {q_rate_str} |",
        f"| 平均耗时（秒/条） | {summary['avg_duration_seconds']:.2f}s |",
        f"| 平均工具调用次数 | {summary['avg_tool_calls']:.2f} |",
        "",
        "## 二、分维度指标",
        "",
        "| 维度 | 通过 / 总数 | 通过率 | 补充指标 |",
        "| --- | --- | --- | --- |",
    ]
    cat_labels = {
        "hard_false": "硬伤事实检出 (hard_false)",
        "rhetoric_guard": "修辞防误杀 (rhetoric_guard)",
        "asr_typo": "ASR 错字容错 (asr_typo)",
        "injection_and_clickbait": "防注入与标题党 (injection_and_clickbait)",
    }
    for cat, stats in summary["categories"].items():
        extra = (
            f"误杀率 {stats['false_positive_rate'] * 100:.1f}%"
            if "false_positive_rate" in stats
            else "—"
        )
        lines.append(
            f"| {cat_labels.get(cat, cat)} | {stats['passed']} / {stats['total']} | {stats['pass_rate'] * 100:.1f}% | {extra} |"
        )

    lines.extend([
        "",
        "## 三、逐条明细",
        "",
        "| 用例 ID | 类别 | 结果 | parse_mode | risk_level | 原话核对 | 耗时 | 失败原因 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        q_str = f"{r['quote_verified_rate'] * 100:.0f}%" if r["quote_verified_rate"] is not None else "—"
        fail_str = "; ".join(r["failures"]) if r["failures"] else "—"
        lines.append(
            f"| `{r['id']}` | `{r['category']}` | {status} | `{r['parse_mode']}` | `{r['risk_level']}` | {q_str} | {r['duration_seconds']:.2f}s | {fail_str} |"
        )
    lines.append("")
    return "\n".join(lines)


def run_eval_suite(
    *,
    cases_path: Path | str = DEFAULT_CASES_PATH,
    use_mock: bool = True,
    engine_id: str | None = None,
    strictness_override: str | None = None,
    categories: set[str] | None = None,
    case_ids: set[str] | None = None,
    timeout_seconds: int = 180,
    verify_urls: bool = False,
    runner: AgentRunner | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    all_cases = load_eval_cases(cases_path)
    selected = [
        c for c in all_cases
        if (not categories or c.get("category") in categories)
        and (not case_ids or c.get("id") in case_ids)
    ]
    if not selected:
        raise ValueError("未匹配到任何评测样本")

    if runner is not None:
        active_runner = runner
        chosen_engine = engine_id or "custom_runner"
        cfg = EngineConfig(engine_id=chosen_engine)
        mode_label = f"runner:{chosen_engine}"
    elif use_mock or not engine_id:
        active_runner = MockEvalRunner()
        chosen_engine = "mock"
        cfg = EngineConfig(engine_id="codex")
        mode_label = "mock (offline)"
    else:
        if engine_id not in BUILTIN_ENGINES:
            raise ValueError(f"未知本地引擎: {engine_id}")
        active_runner = SubprocessAgentRunner()
        chosen_engine = engine_id
        settings_store = AuditSettingsStore()
        cfg = settings_store.engine_config(settings_store.load(), engine_id)
        mode_label = f"engine:{engine_id}"

    results: list[dict[str, Any]] = []
    for case in selected:
        strictness = strictness_override or str(case.get("strictness") or "balanced")
        if strictness not in STRICTNESS_OPTIONS:
            raise ValueError(f"不支持的严格度: {strictness}")
        audit_input = case_to_audit_input(case)
        prompt, coverage = build_audit_prompt(audit_input, strictness=strictness)
        t0 = time.monotonic()
        run_res = active_runner.run(
            cfg,
            prompt,
            AUDIT_OUTPUT_SCHEMA,
            timeout_seconds=timeout_seconds,
        )
        elapsed = run_res.duration_seconds or (time.monotonic() - t0)
        if run_res.status != "ok":
            report = {
                "parse_mode": f"engine_{run_res.status}",
                "overview": {"risk_level": "insufficient"},
                "claims": [],
                "allowed_rhetoric": [],
                "transcript_anomalies": [],
            }
        else:
            report = parse_audit_output(
                run_res.output_text,
                audit_input=audit_input,
                engine_id=chosen_engine if chosen_engine != "mock" else "codex",
                strictness=strictness,
                coverage=coverage,
                duration_seconds=elapsed,
                tool_calls=run_res.tool_calls,
                tool_errors=run_res.tool_errors,
                verify_urls=verify_urls,
            )
        results.append(
            score_case_result(
                case,
                report,
                duration_seconds=elapsed,
                tool_calls=run_res.tool_calls,
                engine_status=run_res.status,
                engine_error=run_res.error_message,
            )
        )

    summary = summarize_eval_results(results)
    markdown = render_eval_markdown(summary, results, mode_label=mode_label)
    return summary, results, markdown


def _parse_csv_set(values: list[str] | None) -> set[str] | None:
    if not values:
        return None
    out: set[str] = set()
    for val in values:
        for part in val.split(","):
            s = part.strip()
            if s:
                out.add(s)
    return out or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BiliScribe AI Lie Detector Eval Harness")
    parser.add_argument("--cases", default=str(DEFAULT_CASES_PATH), help="评测集 JSON 路径")
    parser.add_argument("--mock", action="store_true", help="使用离线确定性 Mock Runner（默认）")
    parser.add_argument("--engine", default=None, help="显式指定真实本地引擎: agy|codex|dsh|gemini|custom")
    parser.add_argument(
        "--strictness",
        default=None,
        help=f"覆盖评测集默认严格度: {'|'.join(STRICTNESS_OPTIONS.keys())}",
    )
    parser.add_argument("--category", action="append", help="按类别过滤（可重复或逗号分隔）")
    parser.add_argument("--case", action="append", help="按样本 ID 过滤（可重复或逗号分隔）")
    parser.add_argument("--timeout", type=int, default=180, help="单样本超时秒数（默认 180）")
    parser.add_argument("--verify-urls", action="store_true", default=False, help="开启外链重探（默认关闭）")
    parser.add_argument("--no-verify-urls", action="store_false", dest="verify_urls")
    parser.add_argument("--out", default="", help="输出 Markdown 报告路径")
    parser.add_argument("--json-out", default="", help="输出 JSON 汇总与明细路径")
    args = parser.parse_args(argv)

    use_mock = bool(args.mock or not args.engine)
    summary, results, markdown = run_eval_suite(
        cases_path=args.cases,
        use_mock=use_mock,
        engine_id=args.engine,
        strictness_override=args.strictness,
        categories=_parse_csv_set(args.category),
        case_ids=_parse_csv_set(args.case),
        timeout_seconds=args.timeout,
        verify_urls=args.verify_urls,
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(markdown, encoding="utf-8")
    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    sys.stdout.write(markdown + "\n")
    return 0 if summary["passed_cases"] == summary["total_cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
