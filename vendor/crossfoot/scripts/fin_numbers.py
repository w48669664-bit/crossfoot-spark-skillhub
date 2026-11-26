"""CrossFoot 金融数字引擎：金额（千分位/括号负数/单位换算）/百分比/数字溯源匹配。

财报数字的现实形态全在这：
  1,708,680,000 ｜ (12,345.67) 表示负数 ｜ −800,000（Unicode 负号）｜ 1,234.56万元
单位换算是金融场景的命门：报表单位标注（元/千元/万元/百万元/亿元）统一折算为元。
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

UNIT_MULTIPLIERS = {
    "元": Decimal("1"), "千元": Decimal("1e3"), "人民币元": Decimal("1"),
    "万元": Decimal("1e4"), "万": Decimal("1e4"),
    "百万元": Decimal("1e6"), "百万": Decimal("1e6"),
    "千万元": Decimal("1e7"),
    "亿元": Decimal("1e8"), "亿": Decimal("1e8"),
}

_NUM_RE = re.compile(r"[-−(]?\s*\d[\d,，\s]*(?:\.\d+)?\s*[)%）]?")


def parse_amount(text) -> Decimal | None:
    """解析金额/数值文本为 Decimal（原单位，不换算）。失败返回 None。

    支持：千分位逗号（半/全角）、括号负数、Unicode 负号、百分号忽略。
    """
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    s = s.replace("，", ",").replace("−", "-").replace(" ", "").replace("　", "")
    negative = False
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
        negative = True
    m = re.fullmatch(r"[-]?[\d,]+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        v = Decimal(s.replace(",", ""))
    except InvalidOperation:
        return None
    return -v if negative else v


def unit_multiplier(unit: str) -> Decimal | None:
    """报表单位 → 元倍数。未知单位返回 None（不猜）。"""
    if unit is None:
        return None
    u = str(unit).strip()
    return UNIT_MULTIPLIERS.get(u)


def to_yuan(value_text, unit) -> Decimal | None:
    """金额文本 + 单位 → 元。任一环节失败返回 None。"""
    v = parse_amount(value_text)
    if v is None:
        return None
    m = unit_multiplier(unit)
    if m is None:
        return None
    return v * m


def parse_pct(text) -> Decimal | None:
    """解析百分比数值（返回 12.5 表示 12.5%）。失败返回 None。"""
    if text is None:
        return None
    s = str(text).strip().replace("，", ",").replace(" ", "")
    m = re.fullmatch(r"[-−]?[\d,]+(?:\.\d+)?%", s)
    if not m:
        return None
    s = s.replace("−", "-").replace("%", "")
    try:
        return Decimal(s.replace(",", ""))
    except InvalidOperation:
        return None


def digits_only(s: str) -> str:
    """数字溯源用：去掉千分位/空白等噪音，只留数字与小数点，便于'数字在原文中'判断。"""
    if s is None:
        return ""
    return re.sub(r"[^0-9.]", "", str(s))


def number_in_quote(value_text, quote) -> bool:
    """数字级溯源：提取的数值（去千分位）必须逐字出现在原文引用（去千分位）中。"""
    if value_text is None or quote is None:
        return False
    d = digits_only(value_text)
    if not d or d == ".":
        return False
    return d in digits_only(quote)


def fmt_yuan(v: Decimal, unit_decimals: int = 0) -> str:
    if v is None:
        return "—"
    q = Decimal(v).quantize(Decimal("1"))
    return f"{int(q):,}"


def fmt_yi(v: Decimal) -> str:
    """以亿元为单位的友好显示（报告用）。"""
    if v is None:
        return "—"
    return f"{(Decimal(v) / Decimal('1e8')).quantize(Decimal('0.01')):,}亿"
