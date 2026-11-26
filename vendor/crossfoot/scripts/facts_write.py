"""CrossFoot 事实入库：一期财报草稿 → 阻断校验 → 落盘。

用法：python scripts/facts_write.py --input facts_draft.json [--data-dir DIR]
同一公司同一期次重复写入 = 覆盖（这正是自校验循环的入口：勾稽破断后重提取覆盖再验）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import schema

IDENTITY_ROLES = ["total_assets", "total_liabilities", "total_equity",
                  "ocf", "icf", "fcf", "net_increase", "cash_begin", "cash_end"]


def main():
    ap = argparse.ArgumentParser(description="CrossFoot 事实入库")
    ap.add_argument("--input", required=True, help="事实草稿 JSON（或 - 读 stdin）")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    data_dir = common.resolve_data_dir(args.data_dir)
    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        draft = json.loads(raw)
        facts, issues = schema.validate_facts(draft)
        if issues.errors:
            common.fail(issues.items)
        paths = common.ensure_workspace(data_dir)
        fname = f"{common.safe_name(facts['company'])}_{common.safe_name(facts['period_label'])}.json"
        out_path = paths["facts"] / fname
        common.write_json(out_path, facts)
        common.append_audit(data_dir, {"op": "facts_write",
                                       "company": facts["company"],
                                       "period": facts["period_label"],
                                       "facts": len(facts["facts"])})
        roles = {f["role"] for f in facts["facts"]}
        missing_key = [r for r in IDENTITY_ROLES if r not in roles]
        common.emit(ok=True, data={
            "written": True, "path": str(out_path),
            "company": facts["company"], "period_label": facts["period_label"],
            "facts": len(facts["facts"]), "roles": sorted(roles),
            "missing_key_roles": missing_key or None,
            "warnings": issues.warnings or None,
            "next": ("两期都已入库后运行 verify_statements.py 做勾稽+两期信号核验"
                     if not missing_key else
                     f"提示：缺少勾稽关键科目 {missing_key}，恒等式核验将不完整（见提取手册科目对照表）"),
        }, pretty=args.pretty)
    except json.JSONDecodeError as e:
        common.fail([{"code": "bad_json", "path": args.input,
                      "message": f"草稿不是合法 JSON: {e}"}])
    except SystemExit:
        raise
    except RuntimeError as e:
        common.fail([{"code": "asset_error", "message": str(e)}], exit_code=common.EXIT_RUNTIME)
    except Exception as e:
        common.fail([{"code": "runtime_error", "message": f"{type(e).__name__}: {e}"}],
                    exit_code=common.EXIT_RUNTIME)


if __name__ == "__main__":
    main()
