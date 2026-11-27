"""End-to-end CrossFoot-Local pipeline orchestrator with Phase C Self-Verification Loop."""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from .prompts import (
    build_baseline_messages,
    build_crossfoot_messages,
    build_self_verify_messages,
)
from .source_gate import (
    filter_and_audit_draft,
    run_check_delivery,
    run_facts_write,
    run_render_report,
    run_verify_statements,
)
from .spark_client import LocalSparkClient, SparkResponse


def _merge_reverified_facts(
    base_draft: dict[str, Any],
    reverified_facts: list[dict[str, Any]],
    source_text: str,
    suspect_roles: set[str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Replace only suspect_roles in base_draft with newly verified facts from Round 2."""
    temp_draft = {
        **base_draft,
        "facts": [f for f in reverified_facts if isinstance(f, dict) and f.get("role") in suspect_roles],
    }
    audit = filter_and_audit_draft(temp_draft, source_text)
    replacements = {f["role"]: f for f in audit["cleaned_draft"]["facts"]}

    merged_facts = []
    replaced_roles = []
    for f in base_draft.get("facts") or []:
        role = f["role"]
        if role in replacements:
            if replacements[role]["value_text"] != f["value_text"] or replacements[role]["unit"] != f["unit"]:
                replaced_roles.append(
                    {
                        "role": role,
                        "before": {"value_text": f["value_text"], "unit": f["unit"]},
                        "after": {"value_text": replacements[role]["value_text"], "unit": replacements[role]["unit"]},
                    }
                )
            merged_facts.append(replacements[role])
        else:
            merged_facts.append(f)

    existing_roles = {f["role"] for f in merged_facts}
    for role, rf in replacements.items():
        if role not in existing_roles:
            merged_facts.append(rf)
            replaced_roles.append({"role": role, "before": None, "after": {"value_text": rf["value_text"], "unit": rf["unit"]}})

    updated = {**base_draft, "facts": merged_facts}
    return updated, {"changes": replaced_roles, "round2_rejected": audit["rejected"]}


def run_case(
    case: dict[str, Any],
    client: LocalSparkClient | None,
    work_dir: Path,
    mode: str = "crossfoot",
    thinking: str = "off",
    enable_self_verify: bool = True,
    max_tokens: int = 3072,
    mock_fn: Callable[[str, str, int], SparkResponse] | None = None,
) -> dict[str, Any]:
    """Execute one full 2-period CrossFoot audit case using local Spark-X2.6-4B and SkillHub scripts.

    mode:
      - "baseline": naive prompt, no self-verification loop
      - "crossfoot": full SkillHub global/crossfoot v1.0.1 guided prompt + Phase C self-verify loop
    """
    case_id = case["case_id"]
    company = case["company"]
    doc_text = case["document_text"]
    periods = case["periods"]  # list of {"period_label", "period_end", "is_current"}

    case_dir = work_dir / case_id
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)

    trace: dict[str, Any] = {
        "case_id": case_id,
        "company": company,
        "mode": mode,
        "thinking": thinking,
        "enable_self_verify": enable_self_verify and mode == "crossfoot",
        "round1": {},
        "round2_self_verify": [],
        "verify_round1": None,
        "verify_final": None,
        "render_report": None,
        "check_delivery": None,
        "self_verify_outcome": "not_run",
        "total_elapsed_sec": 0.0,
        "total_prompt_tokens": 0,
        "total_completion_tokens": 0,
    }

    cleaned_drafts: dict[str, dict[str, Any]] = {}

    # --- Phase A: Round-1 Extraction per period ---
    for pinfo in periods:
        plabel = pinfo["period_label"]
        pend = pinfo["period_end"]
        is_cur = bool(pinfo.get("is_current"))
        if mode == "baseline":
            msgs = build_baseline_messages(company, plabel, pend, doc_text)
        else:
            msgs = build_crossfoot_messages(company, plabel, pend, doc_text, is_current_period=is_cur)

        if mock_fn is not None:
            resp = mock_fn(case_id, plabel, 1)
        else:
            assert client is not None
            resp = client.chat_json(msgs, thinking=thinking, temperature=0.0, max_tokens=max_tokens)

        trace["total_elapsed_sec"] = round(trace["total_elapsed_sec"] + resp.elapsed_sec, 3)
        trace["total_prompt_tokens"] += resp.prompt_tokens
        trace["total_completion_tokens"] += resp.completion_tokens

        period_rec: dict[str, Any] = {
            "period_label": plabel,
            "period_end": pend,
            "spark_response": asdict(resp),
            "source_gate": None,
            "facts_write": None,
        }

        if resp.parsed_json is not None:
            draft_in = dict(resp.parsed_json)
            # Ensure canonical company/period identifiers match requested period
            draft_in["company"] = company
            draft_in["period_label"] = plabel
            draft_in["period_end"] = pend
            if not draft_in.get("source"):
                draft_in["source"] = case.get("source_label", "公开财报样例")

            if mode == "baseline":
                # Baseline writes raw parsed draft directly to official facts_write.py to show how
                # SkillHub's schema & digit-in-quote gate catches naive extraction failures.
                fw = run_facts_write(draft_in, case_dir)
                audit = filter_and_audit_draft(draft_in, doc_text)
                period_rec["source_gate"] = {
                    "accepted_count": audit["accepted_count"],
                    "rejected_count": audit["rejected_count"],
                    "rejected": audit["rejected"],
                    "enforced": False,
                }
                period_rec["facts_write"] = fw
                cleaned_drafts[plabel] = draft_in if fw["ok"] else audit["cleaned_draft"]
            else:
                audit = filter_and_audit_draft(draft_in, doc_text)
                period_rec["source_gate"] = {
                    "accepted_count": audit["accepted_count"],
                    "rejected_count": audit["rejected_count"],
                    "rejected": audit["rejected"],
                    "enforced": True,
                }
                cd = audit["cleaned_draft"]
                cleaned_drafts[plabel] = cd
                if cd["facts"]:
                    period_rec["facts_write"] = run_facts_write(cd, case_dir)
                else:
                    period_rec["facts_write"] = {"ok": False, "exit_code": 2, "output": {"ok": False, "issues": [{"code": "empty_after_gate"}]}}
        trace["round1"][plabel] = period_rec

    # --- Phase B: Deterministic CrossFoot Verification ---
    v1 = run_verify_statements(company, case_dir)
    trace["verify_round1"] = v1
    v_final = v1

    if not v1["ok"]:
        trace["self_verify_outcome"] = "verify_failed_no_facts"
        trace["verify_final"] = v1
        trace["final_facts"] = cleaned_drafts
        return trace

    r1_counts = (v1["output"] or {}).get("data", {}).get("counts", {})
    r1_findings = (v1["output"] or {}).get("data", {}).get("findings", [])
    r1_breaks = [f for f in r1_findings if f.get("severity") == "break"]

    # --- Phase C: CrossFoot Self-Verification Re-Extraction Loop ---
    if not r1_breaks:
        trace["self_verify_outcome"] = "no_break_needed"
    elif mode == "crossfoot" and enable_self_verify:
        # Group breaks by period
        breaks_by_period: dict[str, list[dict[str, Any]]] = {}
        for bf in r1_breaks:
            breaks_by_period.setdefault(bf.get("period") or periods[-1]["period_label"], []).append(bf)

        any_change = False
        for plabel, bfs in breaks_by_period.items():
            suspect_roles = sorted({r for b in bfs for r in (b.get("suspect_roles") or [])})
            pinfo = next((p for p in periods if p["period_label"] == plabel), periods[-1])
            base_draft = cleaned_drafts.get(plabel)
            if not base_draft or not suspect_roles:
                continue
            sv_msgs = build_self_verify_messages(
                company=company,
                period_label=plabel,
                period_end=pinfo["period_end"],
                document_text=doc_text,
                break_findings=bfs,
                suspect_roles=suspect_roles,
                prior_facts=base_draft.get("facts") or [],
            )
            if mock_fn is not None:
                sv_resp = mock_fn(case_id, plabel, 2)
            else:
                assert client is not None
                # Give self-verification low thinking when primary was off, or keep configured thinking
                sv_thinking = "low" if thinking == "off" else thinking
                sv_resp = client.chat_json(sv_msgs, thinking=sv_thinking, temperature=0.0, max_tokens=max_tokens)

            trace["total_elapsed_sec"] = round(trace["total_elapsed_sec"] + sv_resp.elapsed_sec, 3)
            trace["total_prompt_tokens"] += sv_resp.prompt_tokens
            trace["total_completion_tokens"] += sv_resp.completion_tokens

            sv_rec: dict[str, Any] = {
                "period_label": plabel,
                "suspect_roles": suspect_roles,
                "spark_response": asdict(sv_resp),
                "merge_summary": None,
                "facts_write": None,
            }
            if sv_resp.parsed_json and isinstance(sv_resp.parsed_json.get("reverified_facts"), list):
                updated_draft, merge_info = _merge_reverified_facts(
                    base_draft,
                    sv_resp.parsed_json["reverified_facts"],
                    doc_text,
                    set(suspect_roles),
                )
                sv_rec["merge_summary"] = {
                    "model_status": sv_resp.parsed_json.get("status"),
                    "verification_note": sv_resp.parsed_json.get("verification_note"),
                    **merge_info,
                }
                if merge_info["changes"]:
                    any_change = True
                    cleaned_drafts[plabel] = updated_draft
                    sv_rec["facts_write"] = run_facts_write(updated_draft, case_dir)
            trace["round2_self_verify"].append(sv_rec)

        if any_change:
            v_final = run_verify_statements(company, case_dir)
        final_breaks = [
            f for f in ((v_final.get("output") or {}).get("data", {}).get("findings") or [])
            if f.get("severity") == "break"
        ]
        if not final_breaks:
            trace["self_verify_outcome"] = "self_corrected_break_resolved"
        else:
            trace["self_verify_outcome"] = "confirmed_source_break_needs_human_review"
    else:
        trace["self_verify_outcome"] = "break_unverified_baseline"

    trace["verify_final"] = v_final

    # --- Phase D: Official HTML Report + Delivery Gate ---
    rr = run_render_report(case_dir)
    trace["render_report"] = rr
    cd = run_check_delivery(case_dir)
    trace["check_delivery"] = cd

    # Record final accepted facts snapshot for evaluation & demo replay
    trace["final_facts"] = cleaned_drafts
    return trace
