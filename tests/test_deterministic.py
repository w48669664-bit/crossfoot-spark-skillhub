"""Zero-model deterministic unit tests for CrossFoot-Local.

All tests run offline without llama-server or network access.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from crossfoot_spark.evaluator import evaluate_trace, summarize_suite  # noqa: E402
from crossfoot_spark.pipeline import run_case  # noqa: E402
from crossfoot_spark.source_gate import (  # noqa: E402
    filter_and_audit_draft,
    quote_in_source,
    run_check_delivery,
    run_facts_write,
    run_render_report,
    run_verify_statements,
    verify_skill_integrity,
)
from crossfoot_spark.spark_client import SparkResponse, extract_json_object  # noqa: E402


def _mock_resp(obj: dict) -> SparkResponse:
    raw = json.dumps(obj, ensure_ascii=False)
    return SparkResponse(
        ok=True,
        raw_content=raw,
        reasoning_content="",
        parsed_json=obj,
        parse_error=None,
        elapsed_sec=0.12,
        prompt_tokens=100,
        completion_tokens=80,
        tokens_per_sec=50.0,
        finish_reason="stop",
        model_name="mock-spark",
        request_params={"thinking": "off", "temperature": 0.0},
    )


def test_skillhub_crossfoot_17_files_sha256_integrity():
    res = verify_skill_integrity()
    assert res["ok"] is True
    assert res["slug"] == "global/crossfoot"
    assert res["version"] == "1.0.1"
    assert res["files_checked"] == 17
    assert res["mismatches"] == []


def test_extract_json_handles_fences_and_think_tags():
    raw = '<think>checking columns...</think>\n```json\n{"company": "测试公司", "facts": []}\n```'
    obj, err = extract_json_object(raw)
    assert err is None
    assert obj == {"company": "测试公司", "facts": []}


def test_source_gate_blocks_fabricated_quote_even_when_digit_matches_quote():
    """Even if value_text appears inside a fabricated quote, source_gate MUST reject it
    because the quote itself does not occur in the source document."""
    source = "| 资产总计 | 500,000.00 | 450,000.00 |"
    draft = {
        "company": "测试公司",
        "period_label": "2025年报",
        "period_end": "2025-12-31",
        "unit": "万元",
        "facts": [
            {
                "label": "资产总计",
                "role": "total_assets",
                "value_text": "999,999.00",
                "unit": "万元",
                "quote": "| 资产总计 | 999,999.00 | 450,000.00 |",  # fabricated quote!
                "section": "合并资产负债表",
            }
        ],
    }
    res = filter_and_audit_draft(draft, source)
    assert res["accepted_count"] == 0
    assert res["rejected_count"] == 1
    assert res["rejected"][0]["reason"] == "quote_not_in_source_document"


def test_source_gate_blocks_digit_mismatch_in_real_quote():
    source = "| 资产总计 | 500,000.00 | 450,000.00 |"
    draft = {
        "company": "测试公司",
        "period_label": "2025年报",
        "period_end": "2025-12-31",
        "unit": "万元",
        "facts": [
            {
                "label": "资产总计",
                "role": "total_assets",
                "value_text": "505,000.00",
                "unit": "万元",
                "quote": "| 资产总计 | 500,000.00 | 450,000.00 |",
                "section": "合并资产负债表",
            }
        ],
    }
    res = filter_and_audit_draft(draft, source)
    assert res["accepted_count"] == 0
    assert res["rejected"][0]["reason"] == "number_not_in_quote"


def test_source_gate_accepts_parentheses_and_unicode_minus():
    source = "| 经营活动产生的现金流量净额 | (28,450.00) | 31,000.00 |\n| 投资活动产生的现金流量净额 | −19,500.00 | −18,000.00 |"
    draft = {
        "company": "测试公司",
        "period_label": "2025年报",
        "period_end": "2025-12-31",
        "unit": "万元",
        "facts": [
            {
                "label": "经营活动产生的现金流量净额",
                "role": "ocf",
                "value_text": "(28,450.00)",
                "unit": "万元",
                "quote": "| 经营活动产生的现金流量净额 | (28,450.00) | 31,000.00 |",
                "section": "合并现金流量表",
            },
            {
                "label": "投资活动产生的现金流量净额",
                "role": "icf",
                "value_text": "−19,500.00",
                "unit": "万元",
                "quote": "| 投资活动产生的现金流量净额 | −19,500.00 | −18,000.00 |",
                "section": "合并现金流量表",
            },
        ],
    }
    res = filter_and_audit_draft(draft, source)
    assert res["accepted_count"] == 2
    assert res["rejected_count"] == 0


def test_quote_in_source_whitespace_and_pipe_resilience():
    src = "|  营业收入  |   1,860,000.00  |  1,650,000.00 |"
    assert quote_in_source("营业收入 1,860,000.00 1,650,000.00", src) is True
    assert quote_in_source("营业收入 9,999,999.00", src) is False


def test_precommitted_benchmark_all_10_cases_present_and_valid(tmp_path: Path):
    cases = json.loads((REPO_ROOT / "data" / "cases.json").read_text(encoding="utf-8"))
    gold = json.loads((REPO_ROOT / "data" / "gold_labels.json").read_text(encoding="utf-8"))
    assert len(cases) == 10
    assert len(gold) == 10
    for case in cases:
        cid = case["case_id"]
        g = gold[cid]
        cdir = tmp_path / cid
        cdir.mkdir()
        for pinfo in case["periods"]:
            pl = pinfo["period_label"]
            gp = g["periods"][pl]
            facts = [
                {
                    "label": role,
                    "role": role,
                    "value_text": spec["value_text"],
                    "unit": spec["unit"],
                    "quote": spec["quote"],
                    "section": spec["section"],
                    **({"disclosed_yoy": spec["disclosed_yoy"]} if "disclosed_yoy" in spec else {}),
                }
                for role, spec in gp["roles"].items()
            ]
            draft = {
                "schema_version": "1.0",
                "company": case["company"],
                "period_label": pl,
                "period_end": gp["period_end"],
                "unit": gp["unit"],
                "source": case["source_label"],
                "facts": facts,
            }
            aud = filter_and_audit_draft(draft, case["document_text"])
            assert aud["rejected_count"] == 0
            fw = run_facts_write(aud["cleaned_draft"], cdir)
            assert fw["ok"]
        ver = run_verify_statements(case["company"], cdir)
        assert ver["ok"]
        assert ver["output"]["data"]["verdict"].startswith(g["expected_verdict"])
        rr = run_render_report(cdir)
        assert rr["ok"]
        cd = run_check_delivery(cdir)
        assert cd["ok"]


def test_phase_c_self_verification_loop_repairs_dropped_parenthesis_sign(tmp_path: Path):
    """Simulate Spark dropping parentheses on C02 OCF in Round 1 -> CrossFoot detects cf_sum BREAK ->
    Phase C triggers Round-2 re-extraction on suspect_roles -> repairs (28,450.00) -> BREAK resolved to RISK."""
    cases = {c["case_id"]: c for c in json.loads((REPO_ROOT / "data" / "cases.json").read_text(encoding="utf-8"))}
    gold = json.loads((REPO_ROOT / "data" / "gold_labels.json").read_text(encoding="utf-8"))
    case = cases["C02"]
    g = gold["C02"]

    def mock_spark(cid: str, plabel: str, rnd: int) -> SparkResponse:
        gp = g["periods"][plabel]
        if rnd == 1:
            facts = []
            for role, spec in gp["roles"].items():
                vt = spec["value_text"]
                # Inject realistic Round-1 slip: drop parentheses on 2025 ocf -> positive 28,450.00!
                if plabel == "2025年报" and role == "ocf":
                    vt = "28,450.00"
                facts.append({
                    "label": role,
                    "role": role,
                    "value_text": vt,
                    "unit": spec["unit"],
                    "quote": spec["quote"],
                    "section": spec["section"],
                })
            return _mock_resp({
                "schema_version": "1.0",
                "company": case["company"],
                "period_label": plabel,
                "period_end": gp["period_end"],
                "unit": gp["unit"],
                "source": case["source_label"],
                "facts": facts,
            })
        else:
            # Round 2 re-reads ocf/icf/fcf/net_increase and restores exact parenthesis negative!
            reverified = []
            for role in ("ocf", "icf", "fcf", "net_increase"):
                spec = gp["roles"][role]
                reverified.append({
                    "label": role,
                    "role": role,
                    "value_text": spec["value_text"],
                    "unit": spec["unit"],
                    "quote": spec["quote"],
                    "section": spec["section"],
                })
            return _mock_resp({
                "status": "corrected",
                "verification_note": "Round-1 dropped parentheses on 2025 OCF; source reads (28,450.00).",
                "reverified_facts": reverified,
            })

    trace = run_case(case, client=None, work_dir=tmp_path, mode="crossfoot", mock_fn=mock_spark)
    assert trace["verify_round1"]["output"]["data"]["counts"]["break"] == 1
    assert trace["self_verify_outcome"] == "self_corrected_break_resolved"
    assert trace["verify_final"]["output"]["data"]["counts"]["break"] == 0
    assert trace["verify_final"]["output"]["data"]["verdict"].startswith("RISK")
    assert trace["check_delivery"]["ok"] is True

    ev = evaluate_trace(trace, g)
    assert ev["verdict_match"] is True
    assert ev["checks_exact_match"] is True
    assert ev["field_accuracy_pct"] == 100.0


def test_phase_c_confirms_true_source_break_without_tampering(tmp_path: Path):
    """On C07 (printed source BS imbalance of 5,000 万元), Phase C Round 2 verifies verbatim numbers,
    makes zero fabricated edits, keeps BREAK verdict, and still passes check_delivery."""
    cases = {c["case_id"]: c for c in json.loads((REPO_ROOT / "data" / "cases.json").read_text(encoding="utf-8"))}
    gold = json.loads((REPO_ROOT / "data" / "gold_labels.json").read_text(encoding="utf-8"))
    case = cases["C07"]
    g = gold["C07"]

    def mock_spark(cid: str, plabel: str, rnd: int) -> SparkResponse:
        gp = g["periods"][plabel]
        if rnd == 1:
            facts = [
                {
                    "label": role, "role": role, "value_text": spec["value_text"],
                    "unit": spec["unit"], "quote": spec["quote"], "section": spec["section"],
                }
                for role, spec in gp["roles"].items()
            ]
            return _mock_resp({
                "schema_version": "1.0", "company": case["company"],
                "period_label": plabel, "period_end": gp["period_end"],
                "unit": gp["unit"], "source": case["source_label"], "facts": facts,
            })
        reverified = [
            {
                "label": role, "role": role, "value_text": gp["roles"][role]["value_text"],
                "unit": gp["roles"][role]["unit"], "quote": gp["roles"][role]["quote"],
                "section": gp["roles"][role]["section"],
            }
            for role in ("total_assets", "total_liabilities", "total_equity")
        ]
        return _mock_resp({
            "status": "confirmed_source_as_printed",
            "verification_note": "Source table genuinely prints 425,000.00 != 180,000.00 + 240,000.00.",
            "reverified_facts": reverified,
        })

    trace = run_case(case, client=None, work_dir=tmp_path, mode="crossfoot", mock_fn=mock_spark)
    assert trace["self_verify_outcome"] == "confirmed_source_break_needs_human_review"
    assert trace["verify_final"]["output"]["data"]["verdict"].startswith("BREAK")
    assert trace["check_delivery"]["ok"] is True
    ev = evaluate_trace(trace, g)
    assert ev["verdict_match"] is True
    assert ev["checks_exact_match"] is True
    assert summarize_suite([ev])["confirmed_source_breaks"] == 1


def test_v2_1_currency_prefix_unit_normalization_and_verified_section_fallback():
    """v2.1 hardening: strip 'RMB ' currency prefix ONLY when suffix is a valid crossfoot unit,
    and infer canonical section ONLY after quote_in_source and number_in_quote pass."""
    source = "| Cash at end of year / 期末现金及现金等价物余额 | 920.00 | 760.00 |"
    draft = {
        "company": "华南跨境电商集团",
        "period_label": "2025年报",
        "period_end": "2025-12-31",
        "unit": "RMB 百万元",
        "facts": [
            {
                "label": "Cash at end of year / 期末现金及现金等价物余额",
                "role": "cash_end",
                "value_text": "920.00",
                "unit": "RMB 百万元",
                "quote": source,
                # Deliberately omitted section to verify deterministic fallback
            }
        ],
    }
    res = filter_and_audit_draft(draft, source)
    assert res["accepted_count"] == 1
    assert res["rejected_count"] == 0
    item = res["cleaned_draft"]["facts"][0]
    assert item["unit"] == "百万元"
    assert item["section"] == "合并现金流量表"
    assert len(res["normalizations"]) == 2


def test_v2_1_still_rejects_ungrounded_quote_even_with_missing_section():
    """Verify section fallback NEVER weakens source-document verbatim provenance."""
    source = "| 期末现金及现金等价物余额 | 920.00 | 760.00 |"
    draft = {
        "company": "测试公司",
        "period_label": "2025年报",
        "period_end": "2025-12-31",
        "unit": "百万元",
        "facts": [
            {
                "label": "期末现金及现金等价物余额",
                "role": "cash_end",
                "value_text": "999.00",
                "unit": "百万元",
                "quote": "| 期末现金及现金等价物余额 | 999.00 | 760.00 |",
            }
        ],
    }
    res = filter_and_audit_draft(draft, source)
    assert res["accepted_count"] == 0
    assert res["rejected"][0]["reason"] == "quote_not_in_source_document"
