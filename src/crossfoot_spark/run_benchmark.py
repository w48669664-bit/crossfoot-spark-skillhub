"""CLI runner for executing local Spark-X2.6-4B ablation suites against pre-committed gold labels."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from crossfoot_spark.evaluator import evaluate_trace, summarize_suite  # noqa: E402
from crossfoot_spark.pipeline import run_case  # noqa: E402
from crossfoot_spark.source_gate import verify_skill_integrity  # noqa: E402
from crossfoot_spark.spark_client import LocalSparkClient  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Run CrossFoot-Local benchmark against local Spark-X2.6-4B")
    ap.add_argument("--base-url", default="http://127.0.0.1:8088")
    ap.add_argument("--model", default="Spark-X2.6-4B-Q4_K_M")
    ap.add_argument("--mode", choices=["baseline", "crossfoot"], required=True)
    ap.add_argument("--thinking", choices=["off", "low", "high"], default="off")
    ap.add_argument("--no-self-verify", action="store_true")
    ap.add_argument("--cases", default="all", help="Comma-separated case IDs (e.g. C01,C02) or 'all'")
    ap.add_argument("--run-name", required=True, help="Output folder name under runs/")
    ap.add_argument("--copy-reports", action="store_true", help="Copy official crossfoot HTML reports into demo/reports/")
    ap.add_argument("--max-tokens", type=int, default=3072)
    args = ap.parse_args()

    integrity = verify_skill_integrity()
    assert integrity["ok"], f"SkillHub crossfoot integrity check failed: {integrity}"
    print(f"[SkillHub Integrity OK] {integrity['slug']} v{integrity['version']} ({integrity['files_checked']}/{integrity['total_files']} SHA-256 verified)")

    cases = json.loads((REPO_ROOT / "data" / "cases.json").read_text(encoding="utf-8"))
    gold = json.loads((REPO_ROOT / "data" / "gold_labels.json").read_text(encoding="utf-8"))

    if args.cases != "all":
        wanted = {c.strip() for c in args.cases.split(",") if c.strip()}
        cases = [c for c in cases if c["case_id"] in wanted]

    client = LocalSparkClient(base_url=args.base_url, model=args.model)
    print("[Health]", client.health())

    run_dir = REPO_ROOT / "runs" / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    work_dir = REPO_ROOT / "tmp_work" / args.run_name
    work_dir.mkdir(parents=True, exist_ok=True)

    evals = []
    for case in cases:
        cid = case["case_id"]
        print(f"Running {cid} ({case['company']}) [mode={args.mode}, thinking={args.thinking}]...", flush=True)
        trace = run_case(
            case=case,
            client=client,
            work_dir=work_dir,
            mode=args.mode,
            thinking=args.thinking,
            enable_self_verify=not args.no_self_verify,
            max_tokens=args.max_tokens,
        )
        ev = evaluate_trace(trace, gold[cid])
        evals.append(ev)

        (run_dir / f"{cid}_trace.json").write_text(
            json.dumps({"trace": trace, "evaluation": ev}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if args.copy_reports:
            rep_src = ((trace.get("render_report") or {}).get("output") or {}).get("data", {}).get("path")
            if rep_src and Path(rep_src).exists():
                dest = REPO_ROOT / "demo" / "reports" / f"{cid}_{Path(rep_src).name}"
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(rep_src, dest)

        print(
            f"  -> {cid}: fields={ev['exact_yuan_matches']}/{ev['total_gold_fields']} ({ev['field_accuracy_pct']}%), "
            f"verdict={ev['pred_verdict']} (gold={ev['gold_verdict']}, ok={ev['verdict_match']}), "
            f"checks_ok={ev['checks_exact_match']}, delivery={ev['delivery_gate_pass']}, "
            f"sv={ev['self_verify_outcome']}, t={ev['elapsed_sec']}s",
            flush=True,
        )

    summary = {
        "run_name": args.run_name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": args.mode,
        "thinking": args.thinking,
        "enable_self_verify": not args.no_self_verify and args.mode == "crossfoot",
        "skill_integrity": integrity,
        "summary": summarize_suite(evals),
        "cases": evals,
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== SUITE SUMMARY ===")
    print(json.dumps(summary["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
