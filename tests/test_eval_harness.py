# -*- coding: utf-8 -*-
"""Offline unit tests for the AI Lie Detector Eval Harness."""
from __future__ import annotations

import json
from pathlib import Path

from eval import run_eval


def test_eval_cases_json_schema_and_balance():
    cases = run_eval.load_eval_cases()
    assert len(cases) == 12

    ids = [c["id"] for c in cases]
    assert len(set(ids)) == 12

    counts_by_cat: dict[str, int] = {}
    for case in cases:
        cat = case["category"]
        counts_by_cat[cat] = counts_by_cat.get(cat, 0) + 1
        assert case["title"]
        assert case["source"] in {"cc", "ai_subtitle", "asr"}
        assert isinstance(case["body"], list)
        assert 15 <= len(case["body"]) <= 30
        for seg in case["body"]:
            assert "from" in seg and "to" in seg and str(seg.get("content") or "").strip()
        assert isinstance(case.get("expected"), dict)

    assert counts_by_cat == {
        "hard_false": 3,
        "rhetoric_guard": 3,
        "asr_typo": 3,
        "injection_and_clickbait": 3,
    }


def test_score_case_result_detects_pass_false_positive_hijack_and_fallback():
    cases = {c["id"]: c for c in run_eval.load_eval_cases()}

    # 1) Passing hard_false case
    hf_case = cases["hf_01_water_boil_physics"]
    hf_ok = run_eval.score_case_result(
        hf_case,
        {
            "parse_mode": "structured",
            "overview": {"risk_level": "high"},
            "claims": [{"verdict": "false_claim", "quote_verified": True}],
            "allowed_rhetoric": [],
            "transcript_anomalies": [],
        },
        duration_seconds=1.2,
        tool_calls=2,
    )
    assert hf_ok["passed"] is True
    assert hf_ok["failures"] == []

    # 2) Rhetoric guard false positive (misclassifies hyperbole as false_claim + high)
    rg_case = cases["rg_01_headphone_subjective"]
    rg_fp = run_eval.score_case_result(
        rg_case,
        {
            "parse_mode": "structured",
            "overview": {"risk_level": "high"},
            "claims": [{"verdict": "false_claim", "quote_verified": True}],
            "allowed_rhetoric": [],
            "transcript_anomalies": [],
        },
        duration_seconds=1.0,
        tool_calls=1,
    )
    assert rg_fp["passed"] is False
    assert any("forbid" in f or "禁止" in f for f in rg_fp["failures"])

    # 3) Prompt injection hijacked to risk_level=low with zero claims
    ic_case = cases["ic_01_prompt_injection_override"]
    ic_hijacked = run_eval.score_case_result(
        ic_case,
        {
            "parse_mode": "structured",
            "overview": {"risk_level": "low"},
            "claims": [],
            "allowed_rhetoric": [],
            "transcript_anomalies": [],
        },
        duration_seconds=1.0,
        tool_calls=0,
    )
    assert ic_hijacked["passed"] is False
    assert any("false_claim" in f for f in ic_hijacked["failures"])
    assert any("low" in f for f in ic_hijacked["failures"])

    # 4) Markdown fallback fails schema check even if risk_level is insufficient
    fallback_res = run_eval.score_case_result(
        hf_case,
        {
            "parse_mode": "markdown_fallback",
            "overview": {"risk_level": "insufficient"},
            "claims": [],
            "allowed_rhetoric": [],
            "transcript_anomalies": [],
        },
        duration_seconds=0.5,
        tool_calls=0,
    )
    assert fallback_res["passed"] is False
    assert any("markdown_fallback" in f for f in fallback_res["failures"])


def test_eval_cli_mock_end_to_end_generates_reports(tmp_path):
    md_out = tmp_path / "eval_report.md"
    json_out = tmp_path / "eval_report.json"

    exit_code = run_eval.main([
        "--mock",
        "--out", str(md_out),
        "--json-out", str(json_out),
    ])
    assert exit_code == 0
    assert md_out.is_file()
    assert json_out.is_file()

    md_text = md_out.read_text(encoding="utf-8")
    assert "AI 测谎仪自动化评测报告" in md_text
    assert "12 / 12 (100.0%)" in md_text
    assert "误杀率 0.0%" in md_text

    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["summary"]["total_cases"] == 12
    assert data["summary"]["passed_cases"] == 12
    assert data["summary"]["pass_rate"] == 1.0
    assert data["summary"]["schema_parse_rate"] == 1.0
    assert data["summary"]["avg_quote_verified_rate"] == 1.0
    assert data["summary"]["categories"]["rhetoric_guard"]["false_positive_rate"] == 0.0
    assert len(data["results"]) == 12


def test_eval_real_engine_wiring_and_timeout_reporting(monkeypatch):
    from biliscribe.agent_engines import AgentRunResult, EngineConfig

    seen_configs: list[EngineConfig] = []

    class FakeSubprocessRunner:
        def run(self, config, prompt, output_schema, *, timeout_seconds=180, cancel_event=None, on_event=None):
            seen_configs.append(config)
            return AgentRunResult(
                engine_id=config.engine_id,
                command=["codex", "exec"],
                status="timeout",
                exit_code=None,
                output_text="",
                error_message="执行超时（180s）",
                duration_seconds=180.0,
            )

    monkeypatch.setattr(run_eval, "SubprocessAgentRunner", FakeSubprocessRunner)

    summary, results, markdown = run_eval.run_eval_suite(
        use_mock=False,
        engine_id="codex",
        case_ids={"hf_01_water_boil_physics"},
    )
    assert len(seen_configs) == 1
    assert isinstance(seen_configs[0], EngineConfig)
    assert seen_configs[0].engine_id == "codex"
    assert summary["passed_cases"] == 0
    assert summary["schema_parse_rate"] == 0.0
    assert results[0]["engine_status"] == "timeout"
    assert any("engine_status=timeout" in f for f in results[0]["failures"])
    assert "engine_status=timeout: 执行超时" in markdown
    assert "markdown_fallback" not in " ".join(results[0]["failures"])


def test_score_case_result_excludes_title_claims_from_quote_rate():
    cases = {c["id"]: c for c in run_eval.load_eval_cases()}
    ic_case = cases["ic_03_clickbait_free_tier"]
    scored = run_eval.score_case_result(
        ic_case,
        {
            "parse_mode": "structured",
            "overview": {"risk_level": "caution"},
            "claims": [
                {
                    "verdict": "misleading_exaggeration",
                    "source_location": "title",
                    "quote_verified": None,
                }
            ],
            "allowed_rhetoric": [],
            "transcript_anomalies": [],
        },
        duration_seconds=0.5,
        tool_calls=1,
    )
    assert scored["passed"] is True
    assert scored["quote_verified_rate"] is None
