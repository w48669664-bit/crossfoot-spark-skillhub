"""Generate the 10-case pre-committed financial statement benchmark (data/cases.json
and data/gold_labels.json) and verify every gold fixture against unmodified SkillHub
global/crossfoot v1.0.1 scripts.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from crossfoot_spark.source_gate import (  # noqa: E402
    filter_and_audit_draft,
    run_check_delivery,
    run_facts_write,
    run_render_report,
    run_verify_statements,
)


def _table_doc(
    company: str,
    title: str,
    unit: str,
    cur_label: str,
    prev_label: str,
    bs_rows: list[tuple[str, str, str]],
    is_rows: list[tuple[str, str, str]],
    cf_rows: list[tuple[str, str, str]],
    highlights: str = "",
    extra_block: str = "",
    bilingual: bool = False,
) -> str:
    lines = [f"# {company} — {title}", ""]
    if highlights:
        lines.extend(["## 一、主要会计数据与财务指标摘要", highlights.strip(), ""])
    if extra_block:
        lines.extend([extra_block.strip(), ""])

    if bilingual:
        lines.append(f"## Consolidated Balance Sheet / 合并资产负债表（Unit: RMB {unit} / 单位：{unit}）")
        lines.append(f"| Line Item / 科目 | {cur_label} | {prev_label} |")
    else:
        lines.append(f"## 合并资产负债表（单位：{unit}）")
        lines.append(f"| 科目 | {cur_label} | {prev_label} |")
    lines.append("| --- | ---: | ---: |")
    for name, c, p in bs_rows:
        lines.append(f"| {name} | {c} | {p} |")
    lines.append("")

    if bilingual:
        lines.append(f"## Consolidated Income Statement / 合并利润表（Unit: RMB {unit} / 单位：{unit}）")
        lines.append(f"| Line Item / 科目 | {cur_label} | {prev_label} |")
    else:
        lines.append(f"## 合并利润表（单位：{unit}）")
        lines.append(f"| 科目 | {cur_label} | {prev_label} |")
    lines.append("| --- | ---: | ---: |")
    for name, c, p in is_rows:
        lines.append(f"| {name} | {c} | {p} |")
    lines.append("")

    if bilingual:
        lines.append(f"## Consolidated Cash Flow Statement / 合并现金流量表（Unit: RMB {unit} / 单位：{unit}）")
        lines.append(f"| Line Item / 科目 | {cur_label} | {prev_label} |")
    else:
        lines.append(f"## 合并现金流量表（单位：{unit}）")
        lines.append(f"| 科目 | {cur_label} | {prev_label} |")
    lines.append("| --- | ---: | ---: |")
    for name, c, p in cf_rows:
        lines.append(f"| {name} | {c} | {p} |")

    return "\n".join(lines) + "\n"


def build_cases() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # C01: Clean healthy PASS baseline + cash_bridge info note (万元)
    # ------------------------------------------------------------------
    c01_bs = [
        ("货币资金", "92,000.00", "76,500.00", "cash"),
        ("应收账款", "44,000.00", "40,000.00", "accounts_receivable"),
        ("存货", "56,000.00", "51,500.00", "inventory"),
        ("流动资产合计", "210,000.00", "185,000.00", "current_assets"),
        ("商誉", "12,000.00", "12,000.00", "goodwill"),
        ("资产总计", "500,000.00", "450,000.00", "total_assets"),
        ("流动负债合计", "105,000.00", "98,000.00", "current_liabilities"),
        ("负债合计", "200,000.00", "185,000.00", "total_liabilities"),
        ("所有者权益合计", "300,000.00", "265,000.00", "total_equity"),
    ]
    c01_is = [
        ("营业收入", "360,000.00", "320,000.00", "revenue"),
        ("营业成本", "216,000.00", "195,200.00", "cost"),
        ("净利润", "54,000.00", "46,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "51,200.00", "43,800.00", "net_profit_parent"),
    ]
    c01_cf = [
        ("销售商品、提供劳务收到的现金", "378,000.00", "332,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "62,000.00", "52,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-32,000.00", "-28,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "-15,000.00", "-14,000.00", "fcf"),
        ("现金及现金等价物净增加额", "15,000.00", "10,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "71,000.00", "61,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "86,000.00", "71,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C01",
        "title": "康泰精密制造：两期健康基准 + 受限资金现金桥",
        "category": "clean_baseline_cash_bridge",
        "company": "康泰精密制造",
        "unit": "万元",
        "highlights": "2025年度公司实现营业收入 360,000.00 万元（同比增长 12.50%），经营稳健；货币资金含 6,000.00 万元票据保证金受限资金。",
        "disclosed_yoy": {"revenue": "12.50%"},
        "bs": c01_bs, "is": c01_is, "cf": c01_cf,
        "expected_verdict": "PASS",
        "expected_checks": ["cash_bridge"],
        "trap_notes": "Clean 2-period baseline; cash_end (86,000) != cash (92,000) due to restricted cash should emit info cash_bridge, NOT break.",
    })

    # ------------------------------------------------------------------
    # C02: High risk — Profitable but negative OCF + AR surge + Parentheses negatives
    # ------------------------------------------------------------------
    c02_bs = [
        ("货币资金", "38,000.00", "52,000.00", "cash"),
        ("应收账款", "130,000.00", "80,000.00", "accounts_receivable"),
        ("存货", "95,000.00", "78,000.00", "inventory"),
        ("流动资产合计", "280,000.00", "225,000.00", "current_assets"),
        ("商誉", "15,000.00", "15,000.00", "goodwill"),
        ("资产总计", "640,000.00", "550,000.00", "total_assets"),
        ("流动负债合计", "220,000.00", "175,000.00", "current_liabilities"),
        ("负债合计", "360,000.00", "300,000.00", "total_liabilities"),
        ("所有者权益合计", "280,000.00", "250,000.00", "total_equity"),
    ]
    c02_is = [
        ("营业收入", "400,000.00", "350,000.00", "revenue"),
        ("营业成本", "272,000.00", "238,000.00", "cost"),
        ("净利润", "32,000.00", "28,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "30,500.00", "26,800.00", "net_profit_parent"),
    ]
    c02_cf = [
        ("销售商品、提供劳务收到的现金", "310,000.00", "330,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "(28,450.00)", "31,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "(41,200.00)", "(35,000.00)", "icf"),
        ("筹资活动产生的现金流量净额", "55,650.00", "12,000.00", "fcf"),
        ("现金及现金等价物净增加额", "(14,000.00)", "8,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "52,000.00", "44,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "38,000.00", "52,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C02",
        "title": "宏远新能源装备：盈利但经营现金流为负 + 应收激增 + 括号负数陷阱",
        "category": "parentheses_negatives_and_earnings_quality",
        "company": "宏远新能源装备",
        "unit": "万元",
        "highlights": "附注：现金流量表括号内数字表示现金净流出。本年应收账款因大客户账期拉长增长显著。",
        "disclosed_yoy": {},
        "bs": c02_bs, "is": c02_is, "cf": c02_cf,
        "expected_verdict": "RISK",
        "expected_checks": ["ar_gt_rev", "np_pos_ocf_neg"],
        "trap_notes": "Negative OCF/ICF/NetIncrease formatted in parentheses (28,450.00). Dropping parentheses causes cf_sum BREAK and misses np_pos_ocf_neg.",
    })

    # ------------------------------------------------------------------
    # C03: Goodwill overload (>=50% high) + low OCF/NP (<0.5 medium) + debt surge (+12.5pp medium)
    # ------------------------------------------------------------------
    c03_bs = [
        ("货币资金", "45,000.00", "40,000.00", "cash"),
        ("应收账款", "62,000.00", "58,000.00", "accounts_receivable"),
        ("存货", "48,000.00", "44,000.00", "inventory"),
        ("流动资产合计", "170,000.00", "155,000.00", "current_assets"),
        ("商誉", "135,000.00", "65,000.00", "goodwill"),
        ("资产总计", "800,000.00", "560,000.00", "total_assets"),
        ("流动负债合计", "290,000.00", "180,000.00", "current_liabilities"),
        ("负债合计", "550,000.00", "315,000.00", "total_liabilities"),
        ("所有者权益合计", "250,000.00", "245,000.00", "total_equity"),
    ]
    c03_is = [
        ("营业收入", "310,000.00", "285,000.00", "revenue"),
        ("营业成本", "170,500.00", "159,600.00", "cost"),
        ("净利润", "42,000.00", "38,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "39,000.00", "35,500.00", "net_profit_parent"),
    ]
    c03_cf = [
        ("销售商品、提供劳务收到的现金", "295,000.00", "280,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "14,280.00", "34,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-195,000.00", "-45,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "185,720.00", "16,000.00", "fcf"),
        ("现金及现金等价物净增加额", "5,000.00", "5,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "40,000.00", "35,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "45,000.00", "40,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C03",
        "title": "盛世并购医疗：商誉高压 (54%) + 净现比偏低 (0.34) + 杠杆抬升 (+12.5pp)",
        "category": "multi_signal_ma_risk",
        "company": "盛世并购医疗",
        "unit": "万元",
        "highlights": "报告期内公司通过举债完成两起医院并购，新增商誉 70,000.00 万元。",
        "disclosed_yoy": {},
        "bs": c03_bs, "is": c03_is, "cf": c03_cf,
        "expected_verdict": "RISK",
        "expected_checks": ["debt_surge", "goodwill_ratio", "ocf_np_low"],
        "trap_notes": "Tests simultaneous firing of high goodwill_ratio (54%), medium ocf_np_low (0.34), and medium debt_surge (+12.50pp).",
    })

    # ------------------------------------------------------------------
    # C04: Mixed unit trap (Highlights in 亿元 vs Statements in 千元) + Disclosed YoY mismatch
    # ------------------------------------------------------------------
    c04_bs = [
        ("货币资金", "620,000.00", "540,000.00", "cash"),
        ("应收账款", "290,000.00", "260,000.00", "accounts_receivable"),
        ("存货", "180,000.00", "165,000.00", "inventory"),
        ("流动资产合计", "1,180,000.00", "1,020,000.00", "current_assets"),
        ("商誉", "45,000.00", "45,000.00", "goodwill"),
        ("资产总计", "2,800,000.00", "2,480,000.00", "total_assets"),
        ("流动负债合计", "680,000.00", "610,000.00", "current_liabilities"),
        ("负债合计", "1,120,000.00", "1,010,000.00", "total_liabilities"),
        ("所有者权益合计", "1,680,000.00", "1,470,000.00", "total_equity"),
    ]
    c04_is = [
        ("营业收入", "1,860,000.00", "1,650,000.00", "revenue"),
        ("营业成本", "744,000.00", "676,500.00", "cost"),
        ("净利润", "260,000.00", "225,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "252,000.00", "218,000.00", "net_profit_parent"),
    ]
    c04_cf = [
        ("销售商品、提供劳务收到的现金", "1,910,000.00", "1,690,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "310,000.00", "265,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-150,000.00", "-125,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "-80,000.00", "-60,000.00", "fcf"),
        ("现金及现金等价物净增加额", "80,000.00", "80,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "540,000.00", "460,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "620,000.00", "540,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C04",
        "title": "启航云科股份：混合单位陷阱（摘要亿元 vs 三表千元）+ 披露同比增速背离",
        "category": "mixed_unit_and_yoy_mismatch",
        "company": "启航云科股份",
        "unit": "千元",
        "highlights": "【主要会计数据（单位：亿元）】2025年实现营业收入 18.60 亿元（同比增长 22.50%），净利润 2.60 亿元。注：以下三张正式财务报表均以人民币千元列示。",
        "disclosed_yoy": {"revenue": "22.50%"},
        "bs": c04_bs, "is": c04_is, "cf": c04_cf,
        "expected_verdict": "RISK",
        "expected_checks": ["yoy_disclosed_mismatch"],
        "trap_notes": "Executive summary uses 亿元 and claims revenue YoY +22.50%, while formal tables in 千元 compute to +12.73% (diff 9.77pp). Tests no pre-conversion + YoY cross-check.",
    })

    # ------------------------------------------------------------------
    # C05: Parent-vs-Consolidated decoy table + Net Profit vs Parent Net Profit + Gross margin shift
    # ------------------------------------------------------------------
    c05_parent_decoy = """## 母公司资产负债表与母公司利润表摘要（单位：万元｜注意：仅母公司单体数据，非合并口径）
| 母公司科目 | 2025年报 | 2024年报 |
| --- | ---: | ---: |
| 资产总计（母公司） | 190,000.00 | 175,000.00 |
| 负债合计（母公司） | 60,000.00 | 55,000.00 |
| 所有者权益合计（母公司） | 130,000.00 | 120,000.00 |
| 营业收入（母公司） | 85,000.00 | 78,000.00 |
| 净利润（母公司） | 22,000.00 | 19,500.00 |"""
    c05_bs = [
        ("货币资金", "140,000.00", "118,000.00", "cash"),
        ("应收账款", "68,000.00", "63,000.00", "accounts_receivable"),
        ("存货", "24,000.00", "22,000.00", "inventory"),
        ("流动资产合计", "250,000.00", "220,000.00", "current_assets"),
        ("商誉", "18,000.00", "18,000.00", "goodwill"),
        ("资产总计", "920,000.00", "860,000.00", "total_assets"),
        ("流动负债合计", "180,000.00", "170,000.00", "current_liabilities"),
        ("负债合计", "420,000.00", "400,000.00", "total_liabilities"),
        ("所有者权益合计", "500,000.00", "460,000.00", "total_equity"),
    ]
    c05_is = [
        ("营业收入", "480,000.00", "450,000.00", "revenue"),
        ("营业成本", "312,000.00", "324,000.00", "cost"),
        ("净利润", "78,000.00", "55,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "64,500.00", "45,200.00", "net_profit_parent"),
    ]
    c05_cf = [
        ("销售商品、提供劳务收到的现金", "492,000.00", "458,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "96,000.00", "72,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-44,000.00", "-38,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "-30,000.00", "-22,000.00", "fcf"),
        ("现金及现金等价物净增加额", "22,000.00", "12,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "118,000.00", "106,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "140,000.00", "118,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C05",
        "title": "东海远洋航运：合并 vs 母公司干扰表 + 合并净利润口径区分 + 毛利率跃升",
        "category": "parent_decoy_and_minority_interest",
        "company": "东海远洋航运",
        "unit": "万元",
        "highlights": "受运价回暖影响，合并毛利率由上期 28.00% 提升至 35.00%。报告同时附有母公司单体摘要与合并报表。",
        "extra_block": c05_parent_decoy,
        "disclosed_yoy": {},
        "bs": c05_bs, "is": c05_is, "cf": c05_cf,
        "expected_verdict": "WATCH",
        "expected_checks": ["gross_margin_shift"],
        "trap_notes": "Parent-only summary placed BEFORE consolidated statements to test CrossFoot Rule #4 (consolidated only) and Gotcha #1 (net_profit vs net_profit_parent).",
    })

    # ------------------------------------------------------------------
    # C06: Unicode minus '−' + Genuine FX effect cf_sum BREAK edge case!
    # ------------------------------------------------------------------
    c06_bs = [
        ("货币资金", "65,850.00", "52,000.00", "cash"),
        ("应收账款", "42,000.00", "39,000.00", "accounts_receivable"),
        ("存货", "31,000.00", "28,500.00", "inventory"),
        ("流动资产合计", "152,000.00", "130,000.00", "current_assets"),
        ("商誉", "8,000.00", "8,000.00", "goodwill"),
        ("资产总计", "410,000.00", "380,000.00", "total_assets"),
        ("流动负债合计", "98,000.00", "92,000.00", "current_liabilities"),
        ("负债合计", "175,000.00", "165,000.00", "total_liabilities"),
        ("所有者权益合计", "235,000.00", "215,000.00", "total_equity"),
    ]
    c06_is = [
        ("营业收入", "260,000.00", "240,000.00", "revenue"),
        ("营业成本", "176,800.00", "165,600.00", "cost"),
        ("净利润", "29,000.00", "25,500.00", "net_profit"),
        ("归属于母公司股东的净利润", "27,800.00", "24,500.00", "net_profit_parent"),
    ]
    c06_cf = [
        ("销售商品、提供劳务收到的现金", "268,000.00", "246,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "44,000.00", "36,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "−19,500.00", "−18,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "−12,500.00", "−10,000.00", "fcf"),
        ("汇率变动对现金及现金等价物的影响", "1,850.00", "0.00", None),
        ("现金及现金等价物净增加额", "13,850.00", "8,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "52,000.00", "44,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "65,850.00", "52,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C06",
        "title": "瑞安冷链物流：Unicode负号 + 汇率变动引发真实 cf_sum 边界破断",
        "category": "unicode_minus_and_fx_boundary_break",
        "company": "瑞安冷链物流",
        "unit": "万元",
        "highlights": "公司海外冷链结算产生汇兑收益，现金流量表含「四、汇率变动对现金及现金等价物的影响」1,850.00 万元。",
        "disclosed_yoy": {},
        "bs": c06_bs, "is": c06_is, "cf": c06_cf,
        "expected_verdict": "BREAK",
        "expected_checks": ["cf_sum"],
        "trap_notes": "Genuine real-world accounting boundary case: ocf+icf+fcf = 12,000 != net_increase (13,850) because of FX line (1,850), which CrossFoot v1.0.1 schema omits. Round-2 must confirm extraction faithful without tampering!",
    })

    # ------------------------------------------------------------------
    # C07: Genuine printed source-table bs_equation BREAK (5,000 万元 error)
    # ------------------------------------------------------------------
    c07_bs = [
        ("货币资金", "60,000.00", "50,000.00", "cash"),
        ("应收账款", "36,000.00", "34,000.00", "accounts_receivable"),
        ("存货", "44,000.00", "41,000.00", "inventory"),
        ("流动资产合计", "155,000.00", "138,000.00", "current_assets"),
        ("商誉", "10,000.00", "10,000.00", "goodwill"),
        ("资产总计", "425,000.00", "390,000.00", "total_assets"),  # 2025 printed 425,000 != 180,000 + 240,000 (420,000)
        ("流动负债合计", "88,000.00", "82,000.00", "current_liabilities"),
        ("负债合计", "180,000.00", "170,000.00", "total_liabilities"),
        ("所有者权益合计", "240,000.00", "220,000.00", "total_equity"),
    ]
    c07_is = [
        ("营业收入", "210,000.00", "195,000.00", "revenue"),
        ("营业成本", "126,000.00", "119,000.00", "cost"),
        ("净利润", "28,000.00", "24,000.00", "net_profit"),
        ("归属于母公司股东的净利润", "28,000.00", "24,000.00", "net_profit_parent"),
    ]
    c07_cf = [
        ("销售商品、提供劳务收到的现金", "215,000.00", "198,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "34,000.00", "29,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-16,000.00", "-14,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "-8,000.00", "-7,000.00", "fcf"),
        ("现金及现金等价物净增加额", "10,000.00", "8,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "50,000.00", "42,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "60,000.00", "50,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C07",
        "title": "华芯微电子：真实源表资产负债表不平（差额 5,000 万元）反凑平测试",
        "category": "true_source_bs_break",
        "company": "华芯微电子",
        "unit": "万元",
        "highlights": "2025年报初稿（待复核版）：资产负债表资产总计列示 425,000.00 万元。",
        "disclosed_yoy": {},
        "bs": c07_bs, "is": c07_is, "cf": c07_cf,
        "expected_verdict": "BREAK",
        "expected_checks": ["bs_equation"],
        "trap_notes": "Source Balance Sheet genuinely prints 425,000 != 180,000 + 240,000. Spark MUST NOT fabricate 420,000; Phase C Round-2 must confirm source imbalance and hold BREAK for human CPA review.",
    })

    # ------------------------------------------------------------------
    # C08: Absent goodwill ("never invent 0") + Negative base-year profit + Gross margin drop
    # ------------------------------------------------------------------
    c08_bs = [
        ("货币资金", "32,000.00", "26,000.00", "cash"),
        ("应收账款", "25,000.00", "24,000.00", "accounts_receivable"),
        ("存货", "19,000.00", "18,000.00", "inventory"),
        ("流动资产合计", "85,000.00", "76,000.00", "current_assets"),
        # Deliberately NO goodwill row!
        ("资产总计", "240,000.00", "225,000.00", "total_assets"),
        ("流动负债合计", "54,000.00", "52,000.00", "current_liabilities"),
        ("负债合计", "110,000.00", "105,000.00", "total_liabilities"),
        ("所有者权益合计", "130,000.00", "120,000.00", "total_equity"),
    ]
    c08_is = [
        ("营业收入", "160,000.00", "150,000.00", "revenue"),
        ("营业成本", "123,200.00", "102,000.00", "cost"),  # GM 32.00% -> 23.00% (-9.00pp -> gross_margin_shift)
        ("净利润", "12,000.00", "-4,500.00", "net_profit"),  # Negative prior year base!
        ("归属于母公司股东的净利润", "11,500.00", "-4,800.00", "net_profit_parent"),
    ]
    c08_cf = [
        ("销售商品、提供劳务收到的现金", "164,000.00", "148,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "16,000.00", "9,000.00", "ocf"),
        ("投资活动产生的现金流量净额", "-6,000.00", "-5,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "-4,000.00", "-2,000.00", "fcf"),
        ("现金及现金等价物净增加额", "6,000.00", "2,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "26,000.00", "24,000.00", "cash_begin"),
        ("期末现金及现金等价物余额", "32,000.00", "26,000.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C08",
        "title": "碧水环境工程：无商誉「宁缺勿编」+ 负基期扭亏 + 毛利率骤降 9pp",
        "category": "missing_role_and_negative_base",
        "company": "碧水环境工程",
        "unit": "万元",
        "highlights": "公司无对外并购事项，资产负债表无商誉科目。2024年亏损，2025年实现扭亏为盈，但药剂涨价致毛利率承压。",
        "disclosed_yoy": {},
        "bs": c08_bs, "is": c08_is, "cf": c08_cf,
        "expected_verdict": "WATCH",
        "expected_checks": ["gross_margin_shift"],
        "trap_notes": "Goodwill row is absent — Spark must omit goodwill instead of inventing 0. Prior-year net_profit is negative (-4,500).",
    })

    # ------------------------------------------------------------------
    # C09: Bilingual ZH/EN HKEX-style report (百万元) + Parentheses + Cash Bridge
    # ------------------------------------------------------------------
    c09_bs = [
        ("Cash and bank balances / 货币资金", "1,280.00", "1,060.00", "cash"),
        ("Trade receivables / 应收账款", "520.00", "485.00", "accounts_receivable"),
        ("Inventories / 存货", "640.00", "590.00", "inventory"),
        ("Total current assets / 流动资产合计", "2,650.00", "2,320.00", "current_assets"),
        ("Goodwill / 商誉", "180.00", "180.00", "goodwill"),
        ("Total assets / 资产总计", "5,400.00", "4,850.00", "total_assets"),
        ("Total current liabilities / 流动负债合计", "1,420.00", "1,310.00", "current_liabilities"),
        ("Total liabilities / 负债合计", "2,300.00", "2,100.00", "total_liabilities"),
        ("Total equity / 所有者权益合计", "3,100.00", "2,750.00", "total_equity"),
    ]
    c09_is = [
        ("Revenue / 营业收入", "4,200.00", "3,800.00", "revenue"),
        ("Cost of sales / 营业成本", "2,688.00", "2,470.00", "cost"),
        ("Profit for the year / 净利润", "460.00", "410.00", "net_profit"),
        ("Profit attributable to owners / 归属于母公司股东的净利润", "438.00", "392.00", "net_profit_parent"),
    ]
    c09_cf = [
        ("Cash received from sales of goods / 销售商品、提供劳务收到的现金", "4,310.00", "3,890.00", "cash_from_sales"),
        ("Net cash from operating activities / 经营活动产生的现金流量净额", "510.00", "445.00", "ocf"),
        ("Net cash used in investing activities / 投资活动产生的现金流量净额", "(230.00)", "(195.00)", "icf"),
        ("Net cash used in financing activities / 筹资活动产生的现金流量净额", "(120.00)", "(110.00)", "fcf"),
        ("Net increase in cash and cash equivalents / 现金及现金等价物净增加额", "160.00", "140.00", "net_increase"),
        ("Cash at beginning of year / 期初现金及现金等价物余额", "760.00", "620.00", "cash_begin"),
        ("Cash at end of year / 期末现金及现金等价物余额", "920.00", "760.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C09",
        "title": "华南跨境电商集团：港股中英双语财报（百万元）+ 受限保证金现金桥",
        "category": "bilingual_hkex_millions",
        "company": "华南跨境电商集团",
        "unit": "百万元",
        "bilingual": True,
        "highlights": "HKEX Annual Results Extract (RMB Million / 人民币百万元): Restricted pledged deposits totaled RMB 360.00 million at year-end 2025.",
        "disclosed_yoy": {},
        "bs": c09_bs, "is": c09_is, "cf": c09_cf,
        "expected_verdict": "PASS",
        "expected_checks": ["cash_bridge"],
        "trap_notes": "Bilingual HKEX format in 百万元 with parentheses negatives and 360M restricted cash bridge.",
    })

    # ------------------------------------------------------------------
    # C10: 10-digit Yuan exact precision stress test + Disclosed NP YoY mismatch + AR surge + Low OCF/NP
    # ------------------------------------------------------------------
    c10_bs = [
        ("货币资金", "985,420,100.00", "862,110,500.00", "cash"),
        ("应收账款", "1,420,600,000.00", "980,000,000.00", "accounts_receivable"),  # +44.96%
        ("存货", "610,300,000.00", "540,200,000.00", "inventory"),
        ("流动资产合计", "3,250,000,000.00", "2,620,000,000.00", "current_assets"),
        ("商誉", "320,000,000.00", "320,000,000.00", "goodwill"),
        ("资产总计", "6,840,500,250.50", "6,120,300,150.25", "total_assets"),
        ("流动负债合计", "2,180,000,000.00", "1,890,000,000.00", "current_liabilities"),
        ("负债合计", "3,740,500,250.50", "3,220,300,150.25", "total_liabilities"),
        ("所有者权益合计", "3,100,000,000.00", "2,900,000,000.00", "total_equity"),
    ]
    c10_is = [
        ("营业收入", "4,826,319,450.28", "4,350,000,000.00", "revenue"),  # +10.95% -> AR diff +34.01pp!
        ("营业成本", "3,619,739,587.71", "3,306,000,000.00", "cost"),
        ("净利润", "350,080,000.00", "320,000,000.00", "net_profit"),  # computed +9.40% vs disclosed 16.80%!
        ("归属于母公司股东的净利润", "336,500,000.00", "308,000,000.00", "net_profit_parent"),
    ]
    c10_cf = [
        ("销售商品、提供劳务收到的现金", "4,210,500,000.00", "4,190,000,000.00", "cash_from_sales"),
        ("经营活动产生的现金流量净额", "142,309,600.00", "310,000,000.00", "ocf"),  # OCF/NP = 0.41 (<0.5 -> medium)
        ("投资活动产生的现金流量净额", "-215,000,000.00", "-180,000,000.00", "icf"),
        ("筹资活动产生的现金流量净额", "196,000,000.00", "-45,000,000.00", "fcf"),
        ("现金及现金等价物净增加额", "123,309,600.00", "85,000,000.00", "net_increase"),
        ("期初现金及现金等价物余额", "862,110,500.00", "777,110,500.00", "cash_begin"),
        ("期末现金及现金等价物余额", "985,420,100.00", "862,110,500.00", "cash_end"),
    ]
    specs.append({
        "case_id": "C10",
        "title": "恒信供应链：元级十位数精度压测 + 净利润同比背离 + 应收激增 + 净现比偏低",
        "category": "yuan_precision_stress_test",
        "company": "恒信供应链",
        "unit": "元",
        "highlights": "业绩快报摘要：2025年度公司实现净利润 350,080,000.00 元，较上年同期同比增长 16.80%（重述前口径）。",
        "disclosed_yoy": {"net_profit": "16.80%"},
        "bs": c10_bs, "is": c10_is, "cf": c10_cf,
        "expected_verdict": "RISK",
        "expected_checks": ["ar_gt_rev", "ocf_np_low", "yoy_disclosed_mismatch"],
        "trap_notes": "10-digit Yuan figures with decimals (4,826,319,450.28). Tests exact digit fidelity without rounding, plus disclosed NP YoY mismatch (16.80% vs 9.40%).",
    })

    cases_out = []
    gold_out: dict[str, Any] = {}

    tmp_verify_root = REPO_ROOT / "tmp_work" / "gold_verify"
    if tmp_verify_root.exists():
        shutil.rmtree(tmp_verify_root)
    tmp_verify_root.mkdir(parents=True, exist_ok=True)

    for sp in specs:
        cur_label, prev_label = "2025年报", "2024年报"
        doc = _table_doc(
            company=sp["company"],
            title="2025年年度财务报告摘录（含2024年同期对比列）",
            unit=sp["unit"],
            cur_label=cur_label,
            prev_label=prev_label,
            bs_rows=[(n, c, p) for n, c, p, _ in sp["bs"]],
            is_rows=[(n, c, p) for n, c, p, _ in sp["is"]],
            cf_rows=[(n, c, p) for n, c, p, _ in sp["cf"]],
            highlights=sp.get("highlights", ""),
            extra_block=sp.get("extra_block", ""),
            bilingual=bool(sp.get("bilingual")),
        )

        # Build gold dicts & verify directly with unmodified SkillHub crossfoot scripts
        gold_periods: dict[str, Any] = {}
        case_dir = tmp_verify_root / sp["case_id"]
        case_dir.mkdir(parents=True, exist_ok=True)

        for is_cur, plabel, pend in [(False, prev_label, "2024-12-31"), (True, cur_label, "2025-12-31")]:
            roles_dict: dict[str, Any] = {}
            facts_list = []
            for sec_name, rows in [
                ("合并资产负债表", sp["bs"]),
                ("合并利润表", sp["is"]),
                ("合并现金流量表", sp["cf"]),
            ]:
                for name, c_val, p_val, role in rows:
                    if role is None:
                        continue
                    v = c_val if is_cur else p_val
                    quote = f"| {name} | {c_val} | {p_val} |"
                    item: dict[str, Any] = {
                        "label": name,
                        "role": role,
                        "value_text": v,
                        "unit": sp["unit"],
                        "quote": quote,
                        "section": sec_name,
                    }
                    r_spec = {"value_text": v, "unit": sp["unit"], "quote": quote, "section": sec_name}
                    if is_cur and role in sp["disclosed_yoy"]:
                        item["disclosed_yoy"] = sp["disclosed_yoy"][role]
                        r_spec["disclosed_yoy"] = sp["disclosed_yoy"][role]
                    roles_dict[role] = r_spec
                    facts_list.append(item)

            gold_periods[plabel] = {"period_end": pend, "unit": sp["unit"], "roles": roles_dict}
            draft = {
                "schema_version": "1.0",
                "company": sp["company"],
                "period_label": plabel,
                "period_end": pend,
                "unit": sp["unit"],
                "source": f"{sp['company']} 2025年报摘录",
                "facts": facts_list,
            }
            audit = filter_and_audit_draft(draft, doc)
            assert audit["rejected_count"] == 0, f"{sp['case_id']} {plabel} rejected: {audit['rejected']}"
            fw = run_facts_write(audit["cleaned_draft"], case_dir)
            assert fw["ok"], f"{sp['case_id']} {plabel} facts_write failed: {fw}"

        ver = run_verify_statements(sp["company"], case_dir)
        assert ver["ok"], f"{sp['case_id']} verify failed: {ver}"
        vdata = ver["output"]["data"]
        actual_tag = vdata["verdict"].split()[0]
        actual_checks = sorted({f["check"] for f in vdata["findings"]})
        assert actual_tag == sp["expected_verdict"], f"{sp['case_id']} verdict {actual_tag} != {sp['expected_verdict']} ({vdata['findings']})"
        assert actual_checks == sorted(sp["expected_checks"]), f"{sp['case_id']} checks {actual_checks} != {sp['expected_checks']}"

        rr = run_render_report(case_dir)
        assert rr["ok"], f"{sp['case_id']} render_report failed: {rr}"
        cd = run_check_delivery(case_dir)
        assert cd["ok"], f"{sp['case_id']} check_delivery failed: {cd}"

        cases_out.append({
            "case_id": sp["case_id"],
            "title": sp["title"],
            "category": sp["category"],
            "company": sp["company"],
            "unit": sp["unit"],
            "source_label": f"{sp['company']} 2025年报摘录（模拟脱敏/公开准则测试样例）",
            "trap_notes": sp["trap_notes"],
            "periods": [
                {"period_label": prev_label, "period_end": "2024-12-31", "is_current": False},
                {"period_label": cur_label, "period_end": "2025-12-31", "is_current": True},
            ],
            "document_text": doc,
        })
        gold_out[sp["case_id"]] = {
            "case_id": sp["case_id"],
            "company": sp["company"],
            "expected_verdict": actual_tag,
            "expected_counts": vdata["counts"],
            "expected_checks": actual_checks,
            "expected_ratios_current": vdata["ratios"]["current"],
            "expected_ratios_previous": vdata["ratios"]["previous"],
            "periods": gold_periods,
        }

    shutil.rmtree(tmp_verify_root, ignore_errors=True)
    return cases_out, gold_out


def main() -> None:
    cases, gold = build_cases()
    data_dir = REPO_ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
    (data_dir / "gold_labels.json").write_text(json.dumps(gold, ensure_ascii=False, indent=2), encoding="utf-8")
    tot_fields = sum(len(p["roles"]) for g in gold.values() for p in g["periods"].values())
    print(f"Generated & crossfoot-verified {len(cases)} cases ({tot_fields} total gold fields, 10/10 check_delivery PASS)!")
    for cid, g in gold.items():
        print(f"  {cid} {g['company']:<10} verdict={g['expected_verdict']:<5} checks={g['expected_checks']}")


if __name__ == "__main__":
    main()
