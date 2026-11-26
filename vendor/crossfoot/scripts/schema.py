"""CrossFoot 事实库 Schema：标准科目 role 枚举 + 数字级溯源约束。

防幻觉契约（比引用级更严）：
- 每条 fact 必带 quote（原文引用）与 section（报表位置）；
- 解析出的数值必须逐字出现在 quote 中（去千分位比对）——不满足直接阻断；
- 数值只存原文 value_text + 单位 unit，换算由引擎做，Agent 不许预换算。
"""
from __future__ import annotations

import difflib

import fin_numbers

SCHEMA_VERSION = "1.0"

STATEMENTS = {"bs": "资产负债表", "is": "利润表", "cf": "现金流量表"}

ROLES = {
    # bs
    "total_assets": ("bs", "资产总计"),
    "total_liabilities": ("bs", "负债合计"),
    "total_equity": ("bs", "所有者权益合计"),
    "current_assets": ("bs", "流动资产合计"),
    "current_liabilities": ("bs", "流动负债合计"),
    "cash": ("bs", "货币资金"),
    "accounts_receivable": ("bs", "应收账款"),
    "inventory": ("bs", "存货"),
    "goodwill": ("bs", "商誉"),
    # is
    "revenue": ("is", "营业收入"),
    "cost": ("is", "营业成本"),
    "net_profit": ("is", "净利润"),
    "net_profit_parent": ("is", "归母净利润"),
    # cf
    "ocf": ("cf", "经营活动产生的现金流量净额"),
    "icf": ("cf", "投资活动产生的现金流量净额"),
    "fcf": ("cf", "筹资活动产生的现金流量净额"),
    "net_increase": ("cf", "现金及现金等价物净增加额"),
    "cash_begin": ("cf", "期初现金及现金等价物余额"),
    "cash_end": ("cf", "期末现金及现金等价物余额"),
    "cash_from_sales": ("cf", "销售商品、提供劳务收到的现金"),
}
# 中文科目名 → role 归一（提取手册的机器版）
ROLE_ZH = {
    "资产总计": "total_assets", "资产合计": "total_assets", "总资产": "total_assets",
    "负债合计": "total_liabilities", "负债总计": "total_liabilities", "总负债": "total_liabilities",
    "所有者权益合计": "total_equity", "股东权益合计": "total_equity", "净资产": "total_equity",
    "所有者权益（或股东权益）合计": "total_equity",
    "流动资产合计": "current_assets", "流动负债合计": "current_liabilities",
    "货币资金": "cash", "现金及货币资金": "cash",
    "应收账款": "accounts_receivable", "应收票据及应收账款": "accounts_receivable",
    "存货": "inventory", "商誉": "goodwill",
    "营业收入": "revenue", "营业总收入": "revenue", "营收": "revenue",
    "营业成本": "cost", "营业总成本": "cost", "营业成本(汇总)": "cost",
    "净利润": "net_profit", "净利润（含少数股东损益）": "net_profit",
    "归属于母公司股东的净利润": "net_profit_parent", "归属于母公司所有者的净利润": "net_profit_parent",
    "归母净利润": "net_profit_parent",
    "经营活动产生的现金流量净额": "ocf", "经营活动现金流净额": "ocf", "经营现金流净额": "ocf",
    "投资活动产生的现金流量净额": "icf", "投资活动现金流净额": "icf",
    "筹资活动产生的现金流量净额": "fcf", "筹资活动现金流净额": "fcf",
    "现金及现金等价物净增加额": "net_increase", "五、现金及现金等价物净增加额": "net_increase",
    "期初现金及现金等价物余额": "cash_begin", "加：期初现金及现金等价物余额": "cash_begin",
    "期末现金及现金等价物余额": "cash_end", "六、期末现金及现金等价物余额": "cash_end",
    "销售商品、提供劳务收到的现金": "cash_from_sales", "销售商品提供劳务收到的现金": "cash_from_sales",
}
YOY_METRICS = {"revenue": "营业收入", "net_profit": "净利润", "net_profit_parent": "归母净利润",
               "ocf": "经营现金流净额"}


class Issues:
    def __init__(self):
        self.items = []

    def error(self, code, path, message):
        self.items.append({"severity": "error", "code": code, "path": path, "message": message})

    def warn(self, code, path, message):
        self.items.append({"severity": "warning", "code": code, "path": path, "message": message})

    @property
    def errors(self):
        return [i for i in self.items if i["severity"] == "error"]

    @property
    def warnings(self):
        return [i for i in self.items if i["severity"] == "warning"]


def _suggest(name, allowed):
    close = difflib.get_close_matches(name, allowed, n=1, cutoff=0.55)
    return f"，是否想写 {close[0]}?" if close else ""


def validate_facts(draft: dict):
    """校验一期财报的事实草稿。返回 (facts, issues)。"""
    issues = Issues()
    if not isinstance(draft, dict):
        issues.error("bad_type", "$", "事实草稿应为 JSON 对象")
        return None, issues
    allowed_top = {"schema_version", "company", "period_label", "period_end", "unit",
                   "source", "facts"}
    for k in draft:
        if k not in allowed_top:
            issues.error("unknown_field", k,
                         f"字段 {k} 不在白名单内{_suggest(k, allowed_top)}")
    company = str(draft.get("company") or "").strip()
    period_label = str(draft.get("period_label") or "").strip()
    period_end = str(draft.get("period_end") or "").strip()
    unit = str(draft.get("unit") or "").strip()
    if not company:
        issues.error("missing_required", "company", "公司名必填")
    if not period_label:
        issues.error("missing_required", "period_label", "期次标签必填（如 2025年报/2025Q3）")
    if not fin_numbers.parse_amount(period_end) and not fin_numbers.digits_only(period_end):
        issues.error("missing_required", "period_end", "期末日期必填（如 2025-12-31）")
    if fin_numbers.unit_multiplier(unit) is None:
        issues.error("bad_unit", "unit",
                     f"报表单位 {unit!r} 不支持，可选: 元/千元/万元/百万元/亿元（以报表『单位』标注为准）")

    raw_facts = draft.get("facts")
    if not isinstance(raw_facts, list) or not raw_facts:
        issues.error("bad_type", "facts", "facts 应为非空数组")
        raw_facts = []

    seen_roles = {}
    out = []
    allowed_fact = {"id", "label", "role", "value_text", "unit", "quote", "section",
                    "disclosed_yoy"}
    for i, f in enumerate(raw_facts):
        path = f"facts[{i}]"
        if not isinstance(f, dict):
            issues.error("bad_type", path, "科目应为对象")
            continue
        for k in f:
            if k not in allowed_fact:
                issues.error("unknown_field", f"{path}.{k}",
                             f"字段 {k} 不在白名单内{_suggest(k, allowed_fact)}")
        label = str(f.get("label") or "").strip()
        role = f.get("role")
        role_n = ROLE_ZH.get(str(role).strip()) if role else None
        if role_n is None:
            role_n = role if role in ROLES else None
        if role_n is None:
            issues.error("bad_enum", f"{path}.role",
                         f"科目 {label or role!r} 不在标准科目表内（对照 references/extraction-playbook.md；"
                         f"非标准科目本引擎暂不采集）")
            continue
        value_text = str(f.get("value_text") or "").strip()
        quote = str(f.get("quote") or "").strip()
        section = str(f.get("section") or "").strip()
        if not value_text or not quote or not section:
            issues.error("missing_required", path,
                         f"{label}：value_text/quote/section 三者必填（原文引用是防幻觉底线）")
            continue
        f_unit = str(f.get("unit") or unit).strip()
        if fin_numbers.unit_multiplier(f_unit) is None:
            issues.error("bad_unit", f"{path}.unit", f"{label} 的单位 {f_unit!r} 不支持")
            continue
        value = fin_numbers.parse_amount(value_text)
        if value is None:
            issues.error("bad_number", f"{path}.value_text",
                         f"{label} 的数值无法解析: {value_text!r}")
            continue
        if not fin_numbers.number_in_quote(value_text, quote):
            issues.error("number_not_in_quote", f"{path}.quote",
                         f"{label}：数值 {value_text!r} 未逐字出现在原文引用中——"
                         "quote 必须是包含该数字的原文（数字级溯源是硬约束）")
            continue
        if role_n in seen_roles:
            issues.error("dup_role", f"{path}.role",
                         f"科目 {label}（{role_n}）与 {seen_roles[role_n]} 重复：同一期同一科目只允许一条")
            continue
        seen_roles[role_n] = f"[{i}] {label}"
        item = {"id": f"f_{len(out) + 1:03d}", "label": label or ROLES[role_n][1],
                "role": role_n, "statement": ROLES[role_n][0],
                "value_text": value_text, "unit": f_unit, "quote": quote[:300],
                "section": section}
        dy = f.get("disclosed_yoy")
        if dy is not None:
            pct = fin_numbers.parse_pct(str(dy))
            if pct is None:
                issues.error("bad_number", f"{path}.disclosed_yoy",
                             f"{label} 的披露同比应为百分比文本（如 12.5%），收到 {dy!r}")
                continue
            item["disclosed_yoy_pct"] = str(pct)
        out.append(item)

    if issues.errors:
        return None, issues

    facts = {"schema_version": SCHEMA_VERSION, "company": company,
             "period_label": period_label, "period_end": period_end, "unit": unit,
             "source": str(draft.get("source") or "").strip()[:120], "facts": out}
    return facts, issues
