"""CrossFoot 核验引擎：会计恒等式勾稽 + 比率 + 两期信号 + 披露YoY交叉验证。

用法：
  python scripts/verify_statistics.py --company 贵州茅台 [--data-dir DIR]
  （自动取该公司最近两期；也可 --a 2024年报 --b 2025年报 显式指定）

自校验循环（本技能的独创机制）：
  勾稽破断 finding 会列出「可疑科目清单」——先按清单重提取覆盖入库，再重跑本脚本；
  复核后仍破断才定性为数据异常。Agent 不得跳过复核直接向用户报"公司造假"。
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import fin_numbers
import schema


def load_company_periods(data_dir: Path, company: str) -> dict:
    """返回 {period_label: facts}，按 period_end 升序（dict 保序）。"""
    facts_dir = data_dir / "facts"
    if not facts_dir.exists():
        return {}
    items = []
    for p in facts_dir.glob("*.json"):
        f = common.read_json(p)
        if f and f.get("company") == company:
            items.append(f)
    items.sort(key=lambda x: str(x.get("period_end") or ""))
    return {f["period_label"]: f for f in items}


def values_map(facts: dict) -> dict:
    """role → (Decimal元, fact)。解析失败/缺失的科目不出现。"""
    out = {}
    for f in facts.get("facts") or []:
        v = fin_numbers.to_yuan(f.get("value_text"), f.get("unit"))
        if v is not None:
            out[f["role"]] = (v, f)
    return out


def ev(fact) -> str:
    return f"[{fact['id']}] {fact.get('section', '?')}｜{fact.get('label')}：{(fact.get('quote') or '')[:100]}"


def pct(v) -> Decimal:
    return (v * Decimal(100)).quantize(Decimal("0.01"))


def within_tolerance(lhs: Decimal, rhs: Decimal, rules) -> bool:
    tol_cfg = rules.get("tolerance", {})
    rel = Decimal(str(tol_cfg.get("identity_relative", 0.0001)))
    abst = Decimal(str(tol_cfg.get("identity_abs_yuan", 2)))
    diff = abs(lhs - rhs)
    base = max(abs(lhs), abs(rhs), Decimal(1))
    return diff <= abst or diff / base <= rel


def check_identities(vals: dict, rules, findings, seq, period_label):
    ids = {i["id"]: i for i in rules["identities"]}

    def add(check, sev, title, detail, evidence, suspects=None, note=None):
        findings.append({"id": f"F_{seq[0]:03d}", "check": check, "severity": sev,
                         "title": title, "detail": detail, "evidence": evidence,
                         "suspect_roles": suspects, "period": period_label,
                         **({"note": note} if note else {})})
        seq[0] += 1

    def both(role_a, role_b, op):
        a = vals.get(role_a)
        b = vals.get(role_b)
        if not a or not b:
            return None
        return op(a[0], b[0])

    # 资产 = 负债 + 权益
    ta, tl, te = vals.get("total_assets"), vals.get("total_liabilities"), vals.get("total_equity")
    if ta and tl and te:
        rhs = tl[0] + te[0]
        if not within_tolerance(ta[0], rhs, rules):
            add("bs_equation", "break", "资产 ≠ 负债 + 所有者权益",
                f"资产总计 {fin_numbers.fmt_yi(ta[0])} vs 负债+权益 {fin_numbers.fmt_yi(rhs)}，"
                f"差额 {fin_numbers.fmt_yi(abs(ta[0] - rhs))}",
                [ev(ta[1]), ev(tl[1]), ev(te[1])],
                suspects=["total_assets", "total_liabilities", "total_equity"],
                note="先按 suspect_roles 重提取覆盖入库再验（自校验循环）；复核后仍破断才属数据异常")

    # 现金流三段之和 = 净增加额
    ocf, icf, fcf, ni = (vals.get("ocf"), vals.get("icf"), vals.get("fcf"),
                         vals.get("net_increase"))
    if all(x for x in (ocf, icf, fcf, ni)):
        s = ocf[0] + icf[0] + fcf[0]
        if not within_tolerance(s, ni[0], rules):
            add("cf_sum", "break", "经营+投资+筹资净额 ≠ 现金净增加额",
                f"三段之和 {fin_numbers.fmt_yi(s)} vs 净增加额 {fin_numbers.fmt_yi(ni[0])}，"
                f"差额 {fin_numbers.fmt_yi(abs(s - ni[0]))}",
                [ev(ocf[1]), ev(icf[1]), ev(fcf[1]), ev(ni[1])],
                suspects=["ocf", "icf", "fcf", "net_increase"])

    # 期初 + 净增加 = 期末
    cb, ce = vals.get("cash_begin"), vals.get("cash_end")
    if cb and ce and ni:
        roll = cb[0] + ni[0]
        if not within_tolerance(roll, ce[0], rules):
            add("cf_roll", "break", "期初现金 + 净增加额 ≠ 期末现金",
                f"推算期末 {fin_numbers.fmt_yi(roll)} vs 表列期末 {fin_numbers.fmt_yi(ce[0])}",
                [ev(cb[1]), ev(ni[1]), ev(ce[1])],
                suspects=["cash_begin", "net_increase", "cash_end"])

    # 现金桥（口径说明，不判破断）
    cash_bs = vals.get("cash")
    if ce and cash_bs:
        if not within_tolerance(ce[0], cash_bs[0], rules):
            add("cash_bridge", "info", "期末现金与货币资金存在差异（口径说明）",
                f"现金流量表期末现金 {fin_numbers.fmt_yi(ce[0])} vs 资产负债表货币资金 "
                f"{fin_numbers.fmt_yi(cash_bs[0])}：常见原因是受限资金/法定准备金不计入现金等价物",
                [ev(ce[1]), ev(cash_bs[1])])


def compute_ratios(vals: dict, rules) -> dict:
    out = {}

    def g(role):
        v = vals.get(role)
        return v[0] if v else None

    ta, tl, te = g("total_assets"), g("total_liabilities"), g("total_equity")
    ca, cl = g("current_assets"), g("current_liabilities")
    rev, cost, np_ = g("revenue"), g("cost"), g("net_profit")
    ocf, cfs = g("ocf"), g("cash_from_sales")
    if ta and tl:
        out["debt_ratio"] = pct(tl / ta)
    if ca and cl and cl != 0:
        out["current_ratio"] = (ca / cl).quantize(Decimal("0.01"))
    if rev and cost and rev != 0:
        out["gross_margin"] = pct((rev - cost) / rev)
    if rev and np_ and rev != 0:
        out["net_margin"] = pct(np_ / rev)
    if te and np_ and te != 0:
        out["roe"] = pct(np_ / te)
    if np_ and np_ != 0 and ocf is not None:
        out["ocf_np"] = (ocf / np_).quantize(Decimal("0.01"))
    if rev and rev != 0 and cfs:
        out["cash_rev"] = (cfs / rev).quantize(Decimal("0.01"))
    return out


def growth(cur: Decimal, prev: Decimal) -> Decimal | None:
    if prev is None or cur is None or prev == 0:
        return None
    if prev < 0:  # 基期为负时增速无意义
        return None
    return pct((cur - prev) / prev)


def check_signals(cur_vals, prev_vals, cur_facts, rules, findings, seq, cur_label, prev_label):
    sig = rules["signals"]

    def add(check, sev, title, detail, evidence):
        findings.append({"id": f"F_{seq[0]:03d}", "check": check, "severity": sev,
                         "title": title, "detail": detail, "evidence": evidence,
                         "period": cur_label})
        seq[0] += 1

    def g(vals, role):
        v = vals.get(role)
        return v[0] if v else None

    rev_c, rev_p = g(cur_vals, "revenue"), g(prev_vals, "revenue")
    np_c, ocf_c = g(cur_vals, "net_profit"), g(cur_vals, "ocf")
    ar_c, ar_p = g(cur_vals, "accounts_receivable"), g(prev_vals, "accounts_receivable")
    ta_c, tl_c = g(cur_vals, "total_assets"), g(cur_vals, "total_liabilities")
    te_c = g(cur_vals, "total_equity")
    gw_c = g(cur_vals, "goodwill")

    # 盈利但经营现金流为负（单期规则）
    if np_c and ocf_c is not None and np_c > 0 and ocf_c < 0:
        add("np_pos_ocf_neg", sig["np_pos_ocf_neg"]["severity"],
            sig["np_pos_ocf_neg"]["title"],
            f"净利润 {fin_numbers.fmt_yi(np_c)} 为正，经营现金流净额 {fin_numbers.fmt_yi(ocf_c)} 为负",
            [ev(cur_vals["net_profit"][1]), ev(cur_vals["ocf"][1])])
    # 净现比偏低（单期规则）
    if np_c and np_c > 0 and ocf_c is not None and 0 < ocf_c < np_c * Decimal("0.5"):
        add("ocf_np_low", sig["ocf_np_low"]["severity"], sig["ocf_np_low"]["title"],
            f"净现比 {(ocf_c / np_c).quantize(Decimal('0.01'))}"
            f"（< {sig['ocf_np_low']['threshold']}）",
            [ev(cur_vals["ocf"][1]), ev(cur_vals["net_profit"][1])])
    # 商誉占比（单期规则）
    if gw_c and te_c and te_c > 0:
        ratio = pct(gw_c / te_c)
        if ratio >= Decimal(str(sig["goodwill_ratio"]["severity_high_pp"])):
            add("goodwill_ratio", "high", sig["goodwill_ratio"]["title"],
                f"商誉 {fin_numbers.fmt_yi(gw_c)} / 净资产 {fin_numbers.fmt_yi(te_c)} = {ratio}%",
                [ev(cur_vals["goodwill"][1]), ev(cur_vals["total_equity"][1])])
        elif ratio >= Decimal(str(sig["goodwill_ratio"]["severity_medium_pp"])):
            add("goodwill_ratio", "medium", sig["goodwill_ratio"]["title"],
                f"商誉 / 净资产 = {ratio}%", [ev(cur_vals["goodwill"][1]), ev(cur_vals["total_equity"][1])])

    if not prev_vals:
        return
    # 两期规则
    rev_g = growth(rev_c, rev_p)
    ar_g = growth(ar_c, ar_p)
    if rev_g is not None and ar_g is not None:
        diff = (ar_g - rev_g).quantize(Decimal("0.01"))
        if diff > Decimal(str(sig["ar_gt_rev"]["threshold_pp"])):
            add("ar_gt_rev", sig["ar_gt_rev"]["severity"], sig["ar_gt_rev"]["title"],
                f"应收增速 {ar_g}% vs 营收增速 {rev_g}%（高 {diff}pp）",
                [ev(cur_vals["accounts_receivable"][1]), ev(prev_vals["accounts_receivable"][1]),
                 ev(cur_vals["revenue"][1]), ev(prev_vals["revenue"][1])])
    gm_c = compute_ratios(cur_vals, rules).get("gross_margin")
    gm_p = compute_ratios(prev_vals, rules).get("gross_margin")
    if gm_c is not None and gm_p is not None:
        d = abs(gm_c - gm_p).quantize(Decimal("0.01"))
        if d > Decimal(str(sig["gross_margin_shift"]["threshold_pp"])):
            add("gross_margin_shift", sig["gross_margin_shift"]["severity"],
                sig["gross_margin_shift"]["title"],
                f"{prev_label} {gm_p}% → {cur_label} {gm_c}%（|Δ|={d}pp）",
                [ev(cur_vals["revenue"][1]), ev(cur_vals["cost"][1]),
                 ev(prev_vals["revenue"][1]), ev(prev_vals["cost"][1])])
    dr_c = compute_ratios(cur_vals, rules).get("debt_ratio")
    dr_p = compute_ratios(prev_vals, rules).get("debt_ratio")
    if dr_c is not None and dr_p is not None:
        d = (dr_c - dr_p).quantize(Decimal("0.01"))
        if d > Decimal(str(sig["debt_surge"]["threshold_pp"])):
            add("debt_surge", sig["debt_surge"]["severity"], sig["debt_surge"]["title"],
                f"{prev_label} {dr_p}% → {cur_label} {dr_c}%（+{d}pp）",
                [ev(cur_vals["total_liabilities"][1]), ev(cur_vals["total_assets"][1])])

    # 披露 YoY 交叉验证（最狠的一条：公告嘴上的增速 vs 数字自己算出来的增速）
    for f in cur_facts.get("facts") or []:
        dy = f.get("disclosed_yoy_pct")
        if dy is None:
            continue
        role = f["role"]
        cur_v, prev_v = g(cur_vals, role), g(prev_vals, role)
        computed = growth(cur_v, prev_v)
        if computed is None:
            continue
        disclosed = Decimal(dy)
        if abs(computed - disclosed) > Decimal(str(sig["yoy_disclosed_mismatch"]["threshold_pp"])):
            metric = schema.YOY_METRICS.get(role, role)
            add("yoy_disclosed_mismatch", sig["yoy_disclosed_mismatch"]["severity"],
                sig["yoy_disclosed_mismatch"]["title"],
                f"披露：{metric} 同比 {disclosed}%；按两期数字推算：{computed}%"
                f"（差 {abs(computed - disclosed).quantize(Decimal('0.01'))}pp）",
                [ev(f), ev(prev_vals[role][1])])


def run(company: str, periods: dict, rules) -> dict:
    labels = list(periods.keys())
    cur_label, prev_label = labels[-1], (labels[-2] if len(labels) > 1 else None)
    cur_facts = periods[cur_label]
    cur_vals = values_map(cur_facts)
    prev_vals = values_map(periods[prev_label]) if prev_label else {}

    findings = []
    seq = [1]
    check_identities(cur_vals, rules, findings, seq, cur_label)
    if prev_vals:
        check_identities(prev_vals, rules, findings, seq, prev_label)
    check_signals(cur_vals, prev_vals, cur_facts, rules, findings, seq, cur_label, prev_label)

    sev_order = {"break": 0, "high": 1, "medium": 2, "info": 3}
    findings.sort(key=lambda f: (sev_order.get(f["severity"], 9), f["check"], f["id"]))
    counts = {"break": 0, "high": 0, "medium": 0, "info": 0}
    for f in findings:
        counts[f["severity"]] += 1
    if counts["break"] > 0:
        verdict = "BREAK 勾稽破断：先按 suspect_roles 复核提取并重写入库，复核后仍破断才定性为数据异常"
    elif counts["high"] > 0:
        verdict = "RISK 无勾稽破断，但存在高风险信号，逐条核对证据与解释"
    elif counts["medium"] > 0:
        verdict = "WATCH 无破断与高风险，存在关注级信号"
    else:
        verdict = "PASS 勾稽通过，未触发信号规则（不代表无风险，仅代表规则未命中）"

    return {
        "company": company,
        "periods": {"current": cur_label, "previous": prev_label},
        "counts": counts,
        "verdict": verdict,
        "ratios": {"current": {k: str(v) for k, v in compute_ratios(cur_vals, rules).items()},
                   "previous": ({k: str(v) for k, v in compute_ratios(prev_vals, rules).items()}
                                if prev_label else None)},
        "findings": findings,
        "generated_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }


def main():
    ap = argparse.ArgumentParser(description="CrossFoot 三表核验")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--company", required=True)
    ap.add_argument("--a", default=None, help="上期标签（默认自动取最近两期）")
    ap.add_argument("--b", default=None, help="本期标签")
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    data_dir = common.resolve_data_dir(args.data_dir)
    try:
        periods = load_company_periods(data_dir, args.company)
        if not periods:
            common.fail([{"code": "no_facts", "path": "$",
                          "message": f"未找到 {args.company} 的事实库，先运行 facts_write.py"}])
        if args.b:
            if args.b not in periods:
                common.fail([{"code": "period_not_found", "path": args.b,
                              "message": f"期次 {args.b} 不存在，现有: {list(periods)}"}])
            selected = {}
            if args.a:
                if args.a not in periods:
                    common.fail([{"code": "period_not_found", "path": args.a,
                                  "message": f"期次 {args.a} 不存在，现有: {list(periods)}"}])
                selected[args.a] = periods[args.a]
            selected[args.b] = periods[args.b]
            periods = selected
        rules = common.load_rules()
        result = run(args.company, periods, rules)
        paths = common.ensure_workspace(data_dir)
        common.write_json(paths["checks"] / "latest.json", result)
        common.append_audit(data_dir, {"op": "verify", "company": args.company,
                                       "counts": result["counts"]})
        common.emit(ok=True, data={"saved_to": str(paths["checks"] / "latest.json"), **result},
                    pretty=args.pretty)
    except SystemExit:
        raise
    except Exception as e:
        common.fail([{"code": "runtime_error", "message": f"{type(e).__name__}: {e}"}],
                    exit_code=common.EXIT_RUNTIME)


if __name__ == "__main__":
    main()
