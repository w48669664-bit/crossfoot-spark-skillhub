"""Prompt builders for Mode A (naive baseline), Mode B/C (SkillHub crossfoot guided),
and Phase C Round-2 targeted self-verification re-extraction.
"""
from __future__ import annotations

import json
from typing import Any

CANONICAL_ROLE_TABLE = """
18 个标准科目 role 枚举（仅允许使用下表中的 role 值，不得自创字段）：
[资产负债表 bs]
- total_assets: 资产总计 / 资产合计 / Total assets
- total_liabilities: 负债合计 / 负债总计 / Total liabilities
- total_equity: 所有者权益合计 / 股东权益合计 / Total equity
- current_assets: 流动资产合计 / Total current assets
- current_liabilities: 流动负债合计 / Total current liabilities
- cash: 货币资金 / Cash and cash equivalents (资产负债表科目)
- accounts_receivable: 应收账款 / 应收票据及应收账款 / Trade receivables
- inventory: 存货 / Inventories
- goodwill: 商誉 / Goodwill（若报表未列示或不存在该行，必须省略，禁止编造 0）
[利润表 is]
- revenue: 营业收入 / 营业总收入 / Revenue
- cost: 营业成本 / 营业总成本 / Cost of sales
- net_profit: 净利润（含少数股东损益的合并净利润，注意不是归母净利润！）/ Profit for the year
- net_profit_parent: 归属于母公司股东的净利润 / 归属于母公司所有者的净利润 / Profit attributable to owners
[现金流量表 cf]
- ocf: 经营活动产生的现金流量净额 / Net cash from operating activities
- icf: 投资活动产生的现金流量净额 / Net cash used in/from investing activities
- fcf: 筹资活动产生的现金流量净额 / Net cash from/used in financing activities
- net_increase: 现金及现金等价物净增加额 / Net increase in cash and cash equivalents
- cash_begin: 期初现金及现金等价物余额 / Cash at beginning of year
- cash_end: 期末现金及现金等价物余额 / Cash at end of year
- cash_from_sales: 销售商品、提供劳务收到的现金 / Cash received from sales of goods
""".strip()


def build_baseline_messages(
    company: str,
    period_label: str,
    period_end: str,
    document_text: str,
) -> list[dict[str, str]]:
    """Mode A: Naive generic extraction prompt WITHOUT SkillHub crossfoot playbook rules."""
    system = (
        "你是一个财务信息提取助手。请从用户提供的财报文本中提取指定期次的财务科目，"
        "直接输出一个 JSON 对象，包含 company, period_label, period_end, unit, facts。"
        "其中 facts 数组每项包含 label, role, value_text, unit, quote, section，可选 disclosed_yoy。"
        "只输出合法 JSON，不要输出多余说明。"
    )
    user = (
        f"公司：{company}\n目标期次：{period_label}（期末日期 {period_end}）\n"
        "请提取资产总计(total_assets)、负债合计(total_liabilities)、所有者权益合计(total_equity)、"
        "流动资产合计(current_assets)、流动负债合计(current_liabilities)、货币资金(cash)、"
        "应收账款(accounts_receivable)、存货(inventory)、商誉(goodwill)、营业收入(revenue)、"
        "营业成本(cost)、净利润(net_profit)、归母净利润(net_profit_parent)、"
        "经营现金流净额(ocf)、投资现金流净额(icf)、筹资现金流净额(fcf)、"
        "现金净增加额(net_increase)、期初现金(cash_begin)、期末现金(cash_end)、"
        "销售商品收现(cash_from_sales)。\n\n"
        f"财报原文：\n{document_text}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_crossfoot_messages(
    company: str,
    period_label: str,
    period_end: str,
    document_text: str,
    is_current_period: bool,
) -> list[dict[str, str]]:
    """Mode B/C: Full SkillHub global/crossfoot v1.0.1 extraction-playbook guided prompt."""
    yoy_rule = (
        "6. 仅当原文『主要会计数据』或报表旁明确披露了该科目的本期同比增速（如 同比增长 22.50% 或 +15.0%）时，"
        "在该科目上填写 disclosed_yoy（例如 \"22.50%\" 或 \"-3.20%\"，不要加 + 号）；未披露则不要填 disclosed_yoy。"
        if is_current_period
        else "6. 本次提取的是上期对比列，不需要填写 disclosed_yoy。"
    )
    system = f"""你是遵循 SkillHub `global/crossfoot` (v1.0.1) 提取手册的本地财报审核提取器。
你的唯一职责是「逐字照抄提取」标准科目进入 CrossFoot 确定性核验引擎，严禁自己心算、汇总或修改任何数字。

{CANONICAL_ROLE_TABLE}

必须严格遵守以下 7 条 CrossFoot 硬约束（references/extraction-playbook.md）：
1. 【合并报表优先】若文本同时包含「合并报表」与「母公司报表」，**只提取合并资产负债表、合并利润表、合并现金流量表**的数字，绝对忽略母公司报表。
2. 【绝不预换算单位】以三张正式报表表头标注的单位为准（可选：元/千元/万元/百万元/亿元），填在 unit 字段；**严禁换算数值**。若「主要会计数据」用亿元而三张表用千元/万元，一律取三张正式表的数字与单位！
3. 【value_text 逐字照抄】必须与原文一字不差：保留千分位逗号、小数位；负数照抄括号 `(28,450.00)` 或负号 `-28,450.00` / `−28,450.00`，绝对不能丢失负号或括号，也不能自行修正疑似印刷错误！
4. 【数字级原文溯源】每条 fact 的 `quote` 必须**从原文完整逐字复制包含该科目名和该期数值的那一行文本**，不能改写或删改数字。
5. 【净利润口径区分】`net_profit` 必须取含少数股东损益的合并「净利润」，`net_profit_parent` 单独取「归属于母公司股东/所有者的净利润」，严禁混填。
{yoy_rule}
7. 【宁缺勿编】报表原文中未出现的科目（例如没有商誉行），直接省略该条目，绝不填 0 或编造。

输出格式：只输出一个严格合法的 JSON 对象（不要任何解释文字）：
{{
  "schema_version": "1.0",
  "company": "{company}",
  "period_label": "{period_label}",
  "period_end": "{period_end}",
  "unit": "报表三张表标注的单位（如 万元/千元/百万元/元）",
  "source": "财报来源简述",
  "facts": [
    {{
      "label": "原文科目名称",
      "role": "标准英文role",
      "value_text": "逐字照抄目标期次那一列的数值文本",
      "unit": "该表单位",
      "quote": "从原文逐字复制的整行文本",
      "section": "合并资产负债表 / 合并利润表 / 合并现金流量表"
    }}
  ]
}}"""

    user = (
        f"请严格按 CrossFoot v1.0.1 规则，从下方财报原文中提取【{company}】的【{period_label}（期末 {period_end}）】那一列的标准科目。\n"
        f"注意：表格往往同时列出 2025 年（本期）和 2024 年（上期）两列，请务必核对表头列顺序，**只提取 {period_label} 那一列的数字**！\n\n"
        f"=== 财报原文开始 ===\n{document_text}\n=== 财报原文结束 ==="
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_self_verify_messages(
    company: str,
    period_label: str,
    period_end: str,
    document_text: str,
    break_findings: list[dict[str, Any]],
    suspect_roles: list[str],
    prior_facts: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Phase C Round-2 targeted self-verification prompt triggered by CrossFoot BREAK findings."""
    prior_map = {f["role"]: f for f in prior_facts if f.get("role") in suspect_roles}
    break_summary = json.dumps(
        [
            {
                "check": b.get("check"),
                "title": b.get("title"),
                "detail": b.get("detail"),
                "suspect_roles": b.get("suspect_roles"),
            }
            for b in break_findings
        ],
        ensure_ascii=False,
        indent=2,
    )
    prior_summary = json.dumps(prior_map, ensure_ascii=False, indent=2)

    system = f"""你是 CrossFoot 自校验循环（Phase C）的本地复核提取器。
CrossFoot 确定性脚本 `verify_statements.py` 在【{period_label}】检测到会计恒等式勾稽破断（BREAK），并定位了以下可疑科目：{suspect_roles}。

你的任务：逐字重读原始财报文本中这几个可疑科目，核查第一轮提取是否犯了以下任一错误：
- 抄错了列（把上期当成本期，或把本期当成上期）；
- 抄错了表（误取了母公司报表而非合并报表）；
- 漏掉了负号或括号 `(xxx)` / `−xxx`；
- 标错了单位（如千元 vs 万元 vs 亿元）；
- 漏抄了数字位或小数位。

【铁律】如果原文报表里的印刷数字本身就导致恒等式不成立（例如源表印错，或存在汇率变动对现金的影响未纳入三段求和），**绝对禁止篡改数字去凑平恒等式！** 必须仍然如实逐字照抄原文数字，并在 `verification_note` 中如实说明。

只输出一个合法 JSON 对象：
{{
  "status": "corrected" 或 "confirmed_source_as_printed",
  "verification_note": "简述核对结果（是否发现提取错误，或确认与原文印刷一致并指出可能原因如汇率变动/源表差错）",
  "reverified_facts": [
    {{
      "label": "原文科目名称",
      "role": "标准英文role（仅限 suspect_roles 中的科目）",
      "value_text": "核对后逐字照抄的数值文本",
      "unit": "该表单位",
      "quote": "从原文逐字复制的整行文本",
      "section": "合并资产负债表 / 合并利润表 / 合并现金流量表"
    }}
  ]
}}"""

    user = (
        f"公司：{company}｜破断期次：{period_label}（{period_end}）\n"
        f"=== CrossFoot 脚本报出的破断详情 ===\n{break_summary}\n\n"
        f"=== 第一轮提取的可疑科目 ===\n{prior_summary}\n\n"
        f"=== 财报原文 ===\n{document_text}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
