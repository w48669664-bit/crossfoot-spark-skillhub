"""Export verified Markdown summary tables directly from runs/*/summary.json
so README.md and Hugging Face Discussion metrics are 100% machine-derived.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    runs_dir = REPO_ROOT / "runs"
    run_order = ["baseline_off", "crossfoot_off", "crossfoot_v2_1_subset", "crossfoot_v2_1_full"]
    summaries = {}
    for rn in run_order:
        p = runs_dir / rn / "summary.json"
        if p.exists():
            summaries[rn] = json.loads(p.read_text(encoding="utf-8"))

    print("## 1. Ablation Summary Table\n")
    print("| Configuration | Mode | Thinking | Field Exact Match (Yuan) | Verdict Accuracy | Checks Exact Match | `check_delivery.py` PASS | Hallucinated Extra Roles | Phase C Self-Fixed / Confirmed Source Break | Mean Latency / Case |")
    print("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for rn, data in summaries.items():
        m = data["summary"]
        print(
            f"| `{rn}` | {data['mode']} | {data['thinking']} | "
            f"**{m['overall_field_accuracy_pct']}%** ({m['exact_yuan_matches']}/{m['total_gold_fields']}) | "
            f"{m['verdict_accuracy']} ({m['verdict_accuracy_pct']}%) | "
            f"{m['checks_exact_match']} | {m['delivery_gate_pass']} | "
            f"{m['hallucinated_extra_roles']} | "
            f"{m['self_corrected_breaks']} / {m['confirmed_source_breaks']} | "
            f"{m['mean_elapsed_sec_per_case']}s |"
        )

    primary_key = "crossfoot_off" if "crossfoot_off" in summaries else next(iter(summaries.keys()), None)
    if not primary_key:
        return

    print(f"\n## 2. Per-Case Breakdown (`{primary_key}`)\n")
    print("| Case | Company | Exact Fields | Gold Verdict | Predicted Verdict | Checks Match | Delivery Gate | Phase C Outcome | Elapsed |")
    print("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: |")
    for ce in summaries[primary_key]["cases"]:
        print(
            f"| {ce['case_id']} | {ce['company']} | {ce['exact_yuan_matches']}/{ce['total_gold_fields']} ({ce['field_accuracy_pct']}%) | "
            f"{ce['gold_verdict']} | {ce['pred_verdict']} ({'OK' if ce['verdict_match'] else 'DIFF'}) | "
            f"{'OK' if ce['checks_exact_match'] else 'DIFF'} | "
            f"{'PASS' if ce['delivery_gate_pass'] else 'FAIL'} | "
            f"`{ce['self_verify_outcome']}` | {ce['elapsed_sec']}s |"
        )

    print("\n## 3. Detailed Failure / Diff Inspection Across All Runs\n")
    for rn, data in summaries.items():
        print(f"### `{rn}`")
        any_diff = False
        for ce in data["cases"]:
            if ce["field_diffs"] or not ce["verdict_match"] or not ce["checks_exact_match"] or not ce["delivery_gate_pass"]:
                any_diff = True
                print(
                    f"- **{ce['case_id']} ({ce['company']})**: verdict={ce['pred_verdict']} vs gold={ce['gold_verdict']}, "
                    f"checks={ce['pred_checks']} vs gold={ce['gold_checks']}, delivery={ce['delivery_gate_pass']}, "
                    f"diffs({len(ce['field_diffs'])})={ce['field_diffs'][:5]}"
                )
        if not any_diff:
            print("- 0 diffs (100% exact match across all 10 cases).")


if __name__ == "__main__":
    main()
