"""Pre-committed gold-label evaluator for CrossFoot-Local ablation benchmarks."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "vendor" / "crossfoot" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import fin_numbers  # noqa: E402


def _verdict_tag(verdict_str: str | None) -> str:
    s = str(verdict_str or "")
    for tag in ("BREAK", "RISK", "WATCH", "PASS"):
        if s.startswith(tag):
            return tag
    return "NONE"


def evaluate_trace(trace: dict[str, Any], gold_case: dict[str, Any]) -> dict[str, Any]:
    """Compare one executed pipeline trace against pre-committed gold labels."""
    gold_periods: dict[str, dict[str, Any]] = gold_case["periods"]
    final_facts: dict[str, dict[str, Any]] = trace.get("final_facts") or {}

    total_gold_fields = 0
    exact_yuan_matches = 0
    missing_fields = 0
    wrong_value_or_unit = 0
    hallucinated_extra_roles = 0
    field_diffs: list[dict[str, Any]] = []

    for plabel, g_period in gold_periods.items():
        g_roles: dict[str, dict[str, str]] = g_period["roles"]
        pred_draft = final_facts.get(plabel) or {}
        pred_map = {f["role"]: f for f in (pred_draft.get("facts") or []) if isinstance(f, dict) and f.get("role")}

        # Check forbidden / absent roles (e.g. goodwill absent in C08)
        for p_role, p_fact in pred_map.items():
            if p_role not in g_roles:
                hallucinated_extra_roles += 1
                field_diffs.append({
                    "period": plabel,
                    "role": p_role,
                    "kind": "hallucinated_extra_role",
                    "predicted": p_fact.get("value_text"),
                    "gold": None,
                })

        for role, g_spec in g_roles.items():
            total_gold_fields += 1
            g_yuan = fin_numbers.to_yuan(g_spec["value_text"], g_spec["unit"])
            p_fact = pred_map.get(role)
            if not p_fact:
                missing_fields += 1
                field_diffs.append({
                    "period": plabel,
                    "role": role,
                    "kind": "missing",
                    "predicted": None,
                    "gold": f"{g_spec['value_text']} {g_spec['unit']}",
                })
                continue
            p_yuan = fin_numbers.to_yuan(p_fact.get("value_text"), p_fact.get("unit"))
            if p_yuan is not None and g_yuan is not None and p_yuan == g_yuan:
                # Also verify disclosed_yoy if gold requires it
                g_yoy = g_spec.get("disclosed_yoy")
                if g_yoy is not None:
                    p_yoy = p_fact.get("disclosed_yoy")
                    if p_yoy is None or fin_numbers.parse_pct(str(p_yoy)) != fin_numbers.parse_pct(str(g_yoy)):
                        wrong_value_or_unit += 1
                        field_diffs.append({
                            "period": plabel,
                            "role": role,
                            "kind": "disclosed_yoy_mismatch",
                            "predicted": p_yoy,
                            "gold": g_yoy,
                        })
                        continue
                exact_yuan_matches += 1
            else:
                wrong_value_or_unit += 1
                field_diffs.append({
                    "period": plabel,
                    "role": role,
                    "kind": "value_or_unit_mismatch",
                    "predicted": f"{p_fact.get('value_text')} {p_fact.get('unit')}",
                    "gold": f"{g_spec['value_text']} {g_spec['unit']}",
                })

    # Verdicts & checks
    vf_data = ((trace.get("verify_final") or {}).get("output") or {}).get("data") or {}
    pred_verdict = _verdict_tag(vf_data.get("verdict"))
    gold_verdict = gold_case["expected_verdict"]

    pred_checks = sorted({f["check"] for f in (vf_data.get("findings") or [])})
    gold_checks = sorted(gold_case["expected_checks"])
    delivery_pass = bool((trace.get("check_delivery") or {}).get("ok"))

    r1_rejected = sum(
        (p.get("source_gate") or {}).get("rejected_count", 0)
        for p in (trace.get("round1") or {}).values()
    )

    return {
        "case_id": trace["case_id"],
        "company": trace["company"],
        "mode": trace["mode"],
        "thinking": trace["thinking"],
        "total_gold_fields": total_gold_fields,
        "exact_yuan_matches": exact_yuan_matches,
        "field_accuracy_pct": round(100.0 * exact_yuan_matches / max(total_gold_fields, 1), 2),
        "missing_fields": missing_fields,
        "wrong_value_or_unit": wrong_value_or_unit,
        "hallucinated_extra_roles": hallucinated_extra_roles,
        "source_gate_rejections": r1_rejected,
        "gold_verdict": gold_verdict,
        "pred_verdict": pred_verdict,
        "verdict_match": pred_verdict == gold_verdict,
        "gold_checks": gold_checks,
        "pred_checks": pred_checks,
        "checks_exact_match": pred_checks == gold_checks,
        "delivery_gate_pass": delivery_pass,
        "self_verify_outcome": trace.get("self_verify_outcome"),
        "elapsed_sec": trace.get("total_elapsed_sec", 0.0),
        "field_diffs": field_diffs,
    }


def summarize_suite(case_evals: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(case_evals)
    tot_fields = sum(e["total_gold_fields"] for e in case_evals)
    tot_match = sum(e["exact_yuan_matches"] for e in case_evals)
    tot_halluc = sum(e["hallucinated_extra_roles"] for e in case_evals)
    tot_verdict_ok = sum(1 for e in case_evals if e["verdict_match"])
    tot_checks_ok = sum(1 for e in case_evals if e["checks_exact_match"])
    tot_delivery_ok = sum(1 for e in case_evals if e["delivery_gate_pass"])
    tot_self_fixed = sum(1 for e in case_evals if e["self_verify_outcome"] == "self_corrected_break_resolved")
    tot_confirmed_breaks = sum(1 for e in case_evals if e["self_verify_outcome"] == "confirmed_source_break_needs_human_review")
    avg_sec = round(sum(e["elapsed_sec"] for e in case_evals) / max(n, 1), 2)
    return {
        "cases": n,
        "total_gold_fields": tot_fields,
        "exact_yuan_matches": tot_match,
        "overall_field_accuracy_pct": round(100.0 * tot_match / max(tot_fields, 1), 2),
        "hallucinated_extra_roles": tot_halluc,
        "verdict_accuracy": f"{tot_verdict_ok}/{n}",
        "verdict_accuracy_pct": round(100.0 * tot_verdict_ok / max(n, 1), 1),
        "checks_exact_match": f"{tot_checks_ok}/{n}",
        "delivery_gate_pass": f"{tot_delivery_ok}/{n}",
        "self_corrected_breaks": tot_self_fixed,
        "confirmed_source_breaks": tot_confirmed_breaks,
        "mean_elapsed_sec_per_case": avg_sec,
    }
