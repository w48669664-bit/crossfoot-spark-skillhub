"""CrossFoot 报告渲染：核验结果 → 单文件 HTML（可打印、可发研报复核）。

用法：python scripts/render_report.py [--data-dir DIR]
产出：{data-dir}/reports/crossfoot_{company}_{period}.html
"""
from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "report.html"
SEV_CLASS = {"break": "b-break", "high": "b-high", "medium": "b-medium", "info": "b-info"}
SEV_LABEL = {"break": "勾稽破断", "high": "高风险信号", "medium": "关注信号", "info": "说明"}


def e(s) -> str:
    return html.escape(str(s), quote=True)


def ratio_table(result: dict, rules: dict) -> str:
    cur = result.get("ratios", {}).get("current") or {}
    prev = result.get("ratios", {}).get("previous") or {}
    names = rules.get("ratios", {})
    if not cur:
        return '<p class="empty">比率输入不足（需要至少资产/负债或收入/成本类科目）。</p>'
    rows = []
    for key, val in cur.items():
        name = names.get(key, {}).get("name", key)
        unit = "%" if names.get(key, {}).get("unit") == "pct" else ""
        p = prev.get(key)
        delta = ""
        if p is not None:
            try:
                d = float(val) - float(p)
                arrow = "↑" if d > 0 else ("↓" if d < 0 else "→")
                delta = f'<span class="muted">{arrow} {abs(d):.2f}{unit}</span>'
            except ValueError:
                pass
        rows.append(f'<tr><td>{e(name)}</td><td><b>{e(val)}{unit}</b></td>'
                    f'<td>{e(p)}{unit if p is not None else ""}</td><td>{delta}</td></tr>')
    return ('<table><tr><th>指标</th><th>本期</th><th>上期</th><th>变动</th></tr>'
            + "".join(rows) + '</table><p class="muted">ROE 为期末净资产简化口径；比率全部由提取数字确定性计算。</p>')


def findings_html(result: dict) -> str:
    fs = result.get("findings") or []
    if not fs:
        return ('<p class="empty">勾稽全部通过，未触发信号规则——注意这只代表规则未命中，'
                '不代表公司无风险。</p>')
    parts = []
    for f in fs:
        badge = SEV_CLASS.get(f["severity"], "b-info")
        label = SEV_LABEL.get(f["severity"], f["severity"])
        ev_lines = "".join(f"<div>{e(line)}</div>" for line in f.get("evidence") or [])
        suspect = ""
        if f.get("suspect_roles"):
            suspect = (f'<div class="suspect">自校验循环：先复核以下科目（重提取覆盖入库后重跑核验）：'
                       f'{"、".join(f["suspect_roles"])}</div>')
        note = (f'<div class="muted" style="margin-top:6px">{e(f["note"])}</div>'
                if f.get("note") else "")
        parts.append(
            f'<div class="finding"><div class="head">'
            f'<span class="badge {badge}">{e(label)}</span>'
            f'<h3>{e(f["title"])}</h3>'
            f'<span class="muted">{e(f["id"])} · {e(f.get("period", ""))}</span></div>'
            f'<div class="detail">{e(f["detail"])}</div>'
            f'<div class="evidence">{ev_lines}</div>{suspect}{note}</div>')
    return "".join(parts)


def render(result: dict, rules: dict) -> str:
    counts = result.get("counts") or {}
    verdict = result.get("verdict", "")
    v_class = ("v-break" if counts.get("break") else
               "v-risk" if counts.get("high") else
               "v-watch" if counts.get("medium") else "v-pass")
    prev_label = (result.get("periods") or {}).get("previous")
    prev_line = f" vs 上期 {prev_label}" if prev_label else "（单期）"
    tpl = Template(TEMPLATE_PATH.read_text(encoding="utf-8"))
    return tpl.safe_substitute(
        COMPANY=e(result.get("company", "")),
        CUR_PERIOD=e((result.get("periods") or {}).get("current", "")),
        PREV_LINE=e(prev_line),
        GENERATED_AT=e(result.get("generated_at", "")),
        CNT_BREAK=counts.get("break", 0), CNT_HIGH=counts.get("high", 0),
        CNT_MEDIUM=counts.get("medium", 0), CNT_INFO=counts.get("info", 0),
        VERDICT=e(verdict), VERDICT_CLASS=v_class,
        RATIO_TABLE=ratio_table(result, rules),
        FINDINGS_HTML=findings_html(result),
        DISCLAIMER=e(rules.get("disclaimer", "")),
    )


def main():
    ap = argparse.ArgumentParser(description="CrossFoot 报告渲染")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args()

    data_dir = common.resolve_data_dir(args.data_dir)
    try:
        result = common.read_json(data_dir / "checks" / "latest.json")
        if not result:
            common.fail([{"code": "no_result", "message": "核验结果不存在，先运行 verify_statements.py"}])
        rules = common.load_rules()
        html_text = render(result, rules)
        paths = common.ensure_workspace(data_dir)
        name = common.safe_name(f"{result.get('company', '')}_"
                                f"{(result.get('periods') or {}).get('current', '')}")
        out_path = paths["reports"] / f"crossfoot_{name}.html"
        out_path.write_text(html_text, encoding="utf-8")
        common.emit(ok=True, data={"path": str(out_path), "verdict": result.get("verdict")},
                    pretty=args.pretty)
    except SystemExit:
        raise
    except Exception as e:
        common.fail([{"code": "runtime_error", "message": f"{type(e).__name__}: {e}"}],
                    exit_code=common.EXIT_RUNTIME)


if __name__ == "__main__":
    main()
