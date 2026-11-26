"""CrossFoot 交付前强制校验：事实库结构 / 数字溯源专检 / 结果一致性 / 报告完整性。

数字溯源专检是本 Skill 的合规闸门核心：每个提取数字必须逐字出现在其原文引用中，
篡改或幻觉数字在交付前被强制拦截。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import fin_numbers
import schema

SEVERITIES = {"break", "high", "medium", "info"}


def check_facts(data_dir: Path):
    issues = []
    facts_dir = data_dir / "facts"
    files = sorted(facts_dir.glob("*.json")) if facts_dir.exists() else []
    if not files:
        return [{"code": "no_facts", "message": "facts/ 为空，先运行 facts_write.py"}]
    for p in files:
        f = common.read_json(p)
        if not f:
            issues.append({"code": "bad_facts", "message": f"{p.name} 解析失败"})
            continue
        for fact in f.get("facts") or []:
            if fact.get("role") not in schema.ROLES:
                issues.append({"code": "bad_role", "message": f"{p.name}:{fact.get('label')} 非法 role"})
            # 数字溯源专检：value 必须逐字在 quote 中 + 可解析 + 单位合法
            if not fin_numbers.number_in_quote(fact.get("value_text"), fact.get("quote")):
                issues.append({"code": "number_not_in_quote",
                               "message": f"{p.name}:{fact.get('label')} 数值未逐字出现在原文引用中（防幻觉底线）"})
            if fin_numbers.to_yuan(fact.get("value_text"), fact.get("unit")) is None:
                issues.append({"code": "bad_number",
                               "message": f"{p.name}:{fact.get('label')} 数值或单位不可解析"})
        roles = [x.get("role") for x in f.get("facts") or []]
        if len(roles) != len(set(roles)):
            issues.append({"code": "dup_role", "message": f"{p.name} 存在重复科目"})
    return issues


def check_result(data_dir: Path):
    issues = []
    result = common.read_json(data_dir / "checks" / "latest.json")
    if not result:
        return [{"code": "no_result", "message": "checks/latest.json 不存在，先运行 verify_statements.py"}]
    counts = result.get("counts") or {}
    real = {"break": 0, "high": 0, "medium": 0, "info": 0}
    for f in result.get("findings") or []:
        if f.get("severity") not in SEVERITIES:
            issues.append({"code": "bad_severity", "message": f"{f.get('id')} 非法 severity"})
            continue
        if not f.get("evidence"):
            issues.append({"code": "no_evidence", "message": f"{f.get('id')} 缺原文证据"})
        real[f["severity"]] += 1
    if counts != real:
        issues.append({"code": "counts_mismatch",
                       "message": f"counts 与 findings 不一致: 声称 {counts} 实际 {real}"})
    if real["break"] > 0 and "BREAK" not in (result.get("verdict") or ""):
        issues.append({"code": "verdict_mismatch", "message": "存在 break 项但 verdict 未标 BREAK"})
    if real["break"] == 0 and real["high"] > 0 and "RISK" not in (result.get("verdict") or ""):
        issues.append({"code": "verdict_mismatch", "message": "存在 high 项但 verdict 未标 RISK"})
    return issues


def check_report(data_dir: Path):
    issues = []
    rep_dir = data_dir / "reports"
    files = sorted(rep_dir.glob("crossfoot_*.html")) if rep_dir.exists() else []
    if not files:
        return [{"code": "no_report", "message": "reports/ 下没有核验报告，先运行 render_report.py"}]
    text = files[-1].read_text(encoding="utf-8")
    for marker in ("核心比率", "勾稽与信号", "免责与口径说明"):
        if marker not in text:
            issues.append({"code": "bad_report", "message": f"报告缺少『{marker}』板块"})
    if "不构成投资建议" not in text:
        issues.append({"code": "no_disclaimer", "message": "报告缺少免责声明（金融合规硬要求）"})
    return issues


def main():
    ap = argparse.ArgumentParser(description="CrossFoot 交付前强制校验")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    try:
        data_dir = common.resolve_data_dir(args.data_dir)
        checks = []
        for name, fn in (("facts", check_facts), ("result", check_result), ("report", check_report)):
            issues = fn(data_dir)
            checks.append({"check": name, "ok": not issues, "issues": issues or None})
        ok = all(c["ok"] for c in checks)
        common.emit(ok=ok, data={"checks": checks,
                                 "verdict": "PASS 可以交付" if ok else "FAIL 禁止交付，先修复上述问题"},
                    exit_code=common.EXIT_OK if ok else common.EXIT_VALIDATION,
                    pretty=args.pretty)
    except SystemExit:
        raise
    except Exception as e:
        common.fail([{"code": "runtime_error", "message": f"{type(e).__name__}: {e}"}],
                    exit_code=common.EXIT_RUNTIME)


if __name__ == "__main__":
    main()
