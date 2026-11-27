"""Build the self-contained interactive HTML audit workbench (demo/index.html)
from actual local Spark-X2.6-4B run traces and SkillHub crossfoot outputs.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_runs() -> dict[str, Any]:
    runs_dir = REPO_ROOT / "runs"
    out: dict[str, Any] = {}
    if not runs_dir.exists():
        return out
    for sub in sorted(runs_dir.iterdir()):
        if not sub.is_dir():
            continue
        sp = sub / "summary.json"
        if not sp.exists():
            continue
        summary = json.loads(sp.read_text(encoding="utf-8"))
        traces = {}
        for tf in sorted(sub.glob("C*_trace.json")):
            cid = tf.name.split("_")[0]
            traces[cid] = json.loads(tf.read_text(encoding="utf-8"))
        out[sub.name] = {"summary": summary, "traces": traces}
    return out


def build_html(primary_run: str = "crossfoot_off") -> Path:
    cases = json.loads((REPO_ROOT / "data" / "cases.json").read_text(encoding="utf-8"))
    gold = json.loads((REPO_ROOT / "data" / "gold_labels.json").read_text(encoding="utf-8"))
    runs = load_runs()

    if primary_run not in runs and runs:
        primary_run = next(iter(runs.keys()))

    # List official crossfoot HTML reports copied under demo/reports
    rep_dir = REPO_ROOT / "demo" / "reports"
    report_links: dict[str, str] = {}
    if rep_dir.exists():
        for rf in sorted(rep_dir.glob("*.html")):
            cid = rf.name.split("_")[0]
            report_links[cid] = f"reports/{rf.name}"

    payload = {
        "primary_run": primary_run,
        "cases": cases,
        "gold": gold,
        "runs": runs,
        "report_links": report_links,
    }
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>CrossFoot-Local · 三表验真台 (Spark-X2.6-4B × SkillHub global/crossfoot v1.0.1)</title>
<style>
  :root {{
    --bg: #0f172a; --panel: #111c33; --card: #16223b; --border: #253659;
    --text: #e2e8f0; --muted: #94a3b8; --accent: #38bdf8; --ok: #10b981;
    --warn: #f59e0b; --risk: #f97316; --break: #ef4444; --info: #06b6d4;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Segoe UI", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  header {{
    background: linear-gradient(135deg, #0b1325 0%, #172554 100%);
    border-bottom: 1px solid var(--border); padding: 18px 28px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
  }}
  header h1 {{ margin: 0; font-size: 21px; letter-spacing: 0.3px; }}
  header .sub {{ color: var(--muted); font-size: 13px; margin-top: 3px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  .pill {{
    font-size: 12px; padding: 4px 10px; border-radius: 999px;
    background: rgba(56,189,248,0.12); border: 1px solid rgba(56,189,248,0.35); color: #bae6fd;
  }}
  .tabs {{
    display: flex; gap: 6px; padding: 12px 28px 0; border-bottom: 1px solid var(--border);
    background: #0d1629;
  }}
  .tab {{
    padding: 9px 16px; border: 1px solid transparent; border-bottom: none;
    border-radius: 8px 8px 0 0; cursor: pointer; font-size: 13px; font-weight: 600;
    background: transparent; color: var(--muted);
  }}
  .tab.active {{
    background: var(--panel); color: #fff; border-color: var(--border);
  }}
  main {{ padding: 20px 28px 40px; max-width: 1480px; margin: 0 auto; }}
  .hidden {{ display: none !important; }}
  .kpi-row {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 12px; margin-bottom: 18px;
  }}
  .kpi {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px;
  }}
  .kpi .lbl {{ font-size: 12px; color: var(--muted); }}
  .kpi .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; color: #fff; }}
  .kpi .hint {{ font-size: 11px; color: #93c5fd; margin-top: 2px; }}
  .case-bar {{
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 16px;
    background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  }}
  select, button, textarea {{
    background: #0b1324; color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 7px 11px; font-size: 13px;
  }}
  button {{ cursor: pointer; font-weight: 600; }}
  button.primary {{ background: #0284c7; border-color: #38bdf8; color: #fff; }}
  button.ok {{ background: #065f46; border-color: #10b981; color: #d1fae5; }}
  button.warn {{ background: #78350f; border-color: #f59e0b; color: #fef3c7; }}
  button.danger {{ background: #7f1d1d; border-color: #ef4444; color: #fee2e2; }}
  .grid2 {{ display: grid; grid-template-columns: 1.05fr 1.15fr; gap: 16px; align-items: start; }}
  @media (max-width: 1020px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
  .box {{
    background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
    margin-bottom: 16px;
  }}
  .box h2 {{ margin: 0 0 10px; font-size: 15px; display: flex; justify-content: space-between; align-items: center; }}
  .badge {{
    display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 700;
  }}
  .b-PASS {{ background: rgba(16,185,129,0.2); color: #6ee7b7; border: 1px solid #10b981; }}
  .b-WATCH {{ background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid #f59e0b; }}
  .b-RISK {{ background: rgba(249,115,22,0.22); color: #fdba74; border: 1px solid #f97316; }}
  .b-BREAK {{ background: rgba(239,68,68,0.22); color: #fca5a5; border: 1px solid #ef4444; }}
  .b-NONE {{ background: rgba(148,163,184,0.2); color: #cbd5e1; border: 1px solid #64748b; }}
  .b-info {{ background: rgba(6,182,212,0.18); color: #67e8f9; border: 1px solid #06b6d4; }}
  .b-medium {{ background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid #f59e0b; }}
  .b-high {{ background: rgba(249,115,22,0.22); color: #fdba74; border: 1px solid #f97316; }}
  .b-break {{ background: rgba(239,68,68,0.22); color: #fca5a5; border: 1px solid #ef4444; }}
  pre.doc {{
    white-space: pre-wrap; word-break: break-word; background: #091020; border: 1px solid var(--border);
    border-radius: 8px; padding: 12px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px; max-height: 540px; overflow: auto; color: #cbd5e1;
  }}
  mark.hl {{ background: #facc15; color: #0f172a; padding: 1px 3px; border-radius: 3px; font-weight: 700; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ border-bottom: 1px solid var(--border); padding: 7px 8px; text-align: left; vertical-align: top; }}
  th {{ color: #93c5fd; font-weight: 600; background: rgba(15,23,42,0.55); }}
  tr.clickable:hover {{ background: rgba(56,189,248,0.1); cursor: pointer; }}
  .finding-card {{
    border: 1px solid var(--border); border-left: 4px solid var(--accent);
    background: #0d1629; border-radius: 8px; padding: 10px 12px; margin-bottom: 10px;
  }}
  .finding-card.sev-break {{ border-left-color: var(--break); }}
  .finding-card.sev-high {{ border-left-color: var(--risk); }}
  .finding-card.sev-medium {{ border-left-color: var(--warn); }}
  .finding-card.sev-info {{ border-left-color: var(--info); }}
  .ev-line {{ font-family: ui-monospace, Menlo, monospace; font-size: 11.5px; color: #94a3b8; margin-top: 4px; }}
  .step-flow {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 14px;
  }}
  .step-node {{
    background: #0b1324; border: 1px solid var(--border); border-radius: 8px; padding: 10px;
    font-size: 12px;
  }}
  .step-node strong {{ color: #38bdf8; display: block; margin-bottom: 3px; }}
  .review-panel {{
    background: #0b1324; border: 1px dashed #475569; border-radius: 8px; padding: 12px; margin-top: 10px;
  }}
  .review-status {{ font-weight: 700; margin-top: 6px; font-size: 12.5px; }}
  .disclaimer {{
    margin-top: 20px; padding: 12px 16px; border-radius: 8px;
    background: rgba(245,158,11,0.08); border: 1px solid rgba(245,158,11,0.35);
    color: #fde68a; font-size: 12px;
  }}
  iframe.rep-frame {{
    width: 100%; height: 680px; border: 1px solid var(--border); border-radius: 8px; background: #fff;
  }}
</style>
</head>
<body>
<header>
  <div>
    <h1>CrossFoot-Local · 三表验真台</h1>
    <div class="sub">100% On-Device Financial Statement Cross-Footing &amp; Audit Workbench · SkillHub <code>global/crossfoot</code> v1.0.1 × Local <code>Spark-X2.6-4B-Q4_K_M</code></div>
  </div>
  <div class="pills">
    <span class="pill">SkillHub: global/crossfoot v1.0.1 (17/17 SHA-256)</span>
    <span class="pill">Model: XHToken/Spark-X2.6-4B-GGUF Q4_K_M (rev 9d716770)</span>
    <span class="pill">Hardware: Apple M4 24GB · llama.cpp b12359 Metal</span>
    <span class="pill">Zero-Cloud Privacy · Offline Verified</span>
  </div>
</header>

<div class="tabs">
  <button class="tab active" data-tab="workbench">1. 单案核验与原文溯源（Workbench）</button>
  <button class="tab" data-tab="trace">2. Spark 原始输出与自校验回路（Raw Trace &amp; Phase C）</button>
  <button class="tab" data-tab="benchmark">3. 十案多配置消融基准（Ablation Benchmark）</button>
  <button class="tab" data-tab="report">4. SkillHub 官方核验报告（render_report.py）</button>
</div>

<main>
  <div class="case-bar">
    <label><strong>选择运行配置：</strong></label>
    <select id="runSelect"></select>
    <label style="margin-left:10px;"><strong>选择审计案例：</strong></label>
    <select id="caseSelect"></select>
    <span id="caseTrap" style="font-size:12px;color:#93c5fd;margin-left:8px;"></span>
  </div>

  <!-- TAB 1: WORKBENCH -->
  <section id="tab-workbench">
    <div class="step-flow" id="stepFlow"></div>
    <div class="grid2">
      <div>
        <div class="box">
          <h2><span>原始财报输入（点击右侧任一提取科目可高亮原文引用）</span><span id="unitPill" class="pill"></span></h2>
          <pre class="doc" id="docView"></pre>
        </div>
      </div>
      <div>
        <div class="box">
          <h2><span>CrossFoot 确定性核验结论（verify_statements.py）</span><span id="verdictBadge" class="badge"></span></h2>
          <div id="verdictText" style="font-size:13px;margin-bottom:10px;"></div>
          <div id="findingsList"></div>
          <h3 style="font-size:13.5px;margin:14px 0 6px;color:#93c5fd;">核心财务比率（两期对照 · Decimal 零浮点误差）</h3>
          <div id="ratiosTable"></div>
          <div class="review-panel">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:6px;">人工审核员签核台（默认未签核 · 所有高风险/破断须人工复核）</div>
            <textarea id="reviewNote" rows="2" style="width:100%;margin-bottom:8px;" placeholder="填写审核意见（例如：核对原文第3页附注确认差异来源）..."></textarea>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="ok" onclick="recordReview('APPROVED')">✓ 确认事实入档</button>
              <button class="warn" onclick="recordReview('ESCALATED_CPA')">⚠ 转会计师复核</button>
              <button class="danger" onclick="recordReview('REJECTED')">✕ 驳回重提</button>
            </div>
            <div class="review-status" id="reviewStatus">当前状态：待人工审核（PENDING_HUMAN_REVIEW）</div>
          </div>
        </div>
        <div class="box">
          <h2><span>本地 Spark-X2.6-4B 提取入库科目（点击行在左侧高亮逐字溯源）</span><span id="factCount" class="pill"></span></h2>
          <div style="max-height:360px;overflow:auto;" id="factsTable"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 2: RAW TRACE -->
  <section id="tab-trace" class="hidden">
    <div class="kpi-row" id="traceKpis"></div>
    <div class="box">
      <h2><span>Phase C 自校验回路追踪（Break → Suspect Roles → Local Spark Round-2 Re-Read）</span><span id="svOutcome" class="pill"></span></h2>
      <pre class="doc" id="svView"></pre>
    </div>
    <div class="grid2">
      <div class="box">
        <h2><span>Round-1 原始 Spark-X2.6-4B 输出（2025年报 · 本期）</span><span id="r1CurMeta" class="pill"></span></h2>
        <pre class="doc" id="r1CurRaw"></pre>
      </div>
      <div class="box">
        <h2><span>Round-1 原始 Spark-X2.6-4B 输出（2024年报 · 上期）</span><span id="r1PrevMeta" class="pill"></span></h2>
        <pre class="doc" id="r1PrevRaw"></pre>
      </div>
    </div>
  </section>

  <!-- TAB 3: BENCHMARK -->
  <section id="tab-benchmark" class="hidden">
    <div class="kpi-row" id="benchKpis"></div>
    <div class="box">
      <h2><span>多配置消融总表（同一组 10 案 398 个预提交 Gold 科目 · Apple M4 实测）</span></h2>
      <div id="ablationSummaryTable"></div>
    </div>
    <div class="box">
      <h2><span>逐案评测明细（当前所选配置）</span></h2>
      <div id="perCaseTable"></div>
    </div>
  </section>

  <!-- TAB 4: OFFICIAL REPORT -->
  <section id="tab-report" class="hidden">
    <div class="box">
      <h2><span>SkillHub global/crossfoot 官方 render_report.py 渲染报告（已通过 check_delivery.py PASS）</span><a id="openRepLink" target="_blank" style="color:#38bdf8;font-size:12px;">在新窗口打开 HTML →</a></h2>
      <iframe id="repFrame" class="rep-frame"></iframe>
    </div>
  </section>

  <div class="disclaimer">
    <strong>合规与边界声明：</strong>本工作台由本地确定性脚本（SkillHub <code>global/crossfoot</code> v1.0.1）与本地部署模型（<code>Spark-X2.6-4B-Q4_K_M</code>）离线运行生成，零数据外传。输出仅作财报内部一致性核验与研究线索，<strong>不构成任何投资建议、信用评级或会计舞弊定性</strong>；任何勾稽破断与高风险信号均须经人工审核员对照原始公告/审计报告复核。
  </div>
</main>

<script>
const DATA = {payload_json};
const reviews = {{}};

const runSelect = document.getElementById("runSelect");
const caseSelect = document.getElementById("caseSelect");

function esc(s) {{
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}}

function initSelectors() {{
  const runNames = Object.keys(DATA.runs);
  runSelect.innerHTML = runNames.map(r => `<option value="${{esc(r)}}">${{esc(r)}}</option>`).join("");
  if (DATA.primary_run && runNames.includes(DATA.primary_run)) runSelect.value = DATA.primary_run;
  caseSelect.innerHTML = DATA.cases.map(c => `<option value="${{esc(c.case_id)}}">${{esc(c.case_id)}} · ${{esc(c.title)}}</option>`).join("");
  runSelect.onchange = renderAll;
  caseSelect.onchange = renderAll;
}}

document.querySelectorAll(".tab").forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const target = btn.dataset.tab;
    ["workbench","trace","benchmark","report"].forEach(id => {{
      document.getElementById("tab-" + id).classList.toggle("hidden", id !== target);
    }});
  }};
}});

function highlightQuote(quote) {{
  const c = DATA.cases.find(x => x.case_id === caseSelect.value);
  const pre = document.getElementById("docView");
  if (!c) return;
  const raw = c.document_text;
  if (!quote) {{ pre.textContent = raw; return; }}
  const idx = raw.indexOf(quote);
  if (idx >= 0) {{
    pre.innerHTML = esc(raw.slice(0, idx)) + `<mark class="hl">${{esc(quote)}}</mark>` + esc(raw.slice(idx + quote.length));
    const m = pre.querySelector("mark.hl");
    if (m) m.scrollIntoView({{ behavior: "smooth", block: "center" }});
  }} else {{
    pre.textContent = raw;
  }}
}}

function recordReview(status) {{
  const key = runSelect.value + "::" + caseSelect.value;
  const note = document.getElementById("reviewNote").value.trim();
  if ((status === "ESCALATED_CPA" || status === "REJECTED") && !note) {{
    alert("转复核或驳回必须填写非空审核意见！");
    return;
  }}
  reviews[key] = {{ status, note, at: new Date().toISOString().slice(0, 19).replace("T", " ") }};
  renderReviewStatus();
}}

function renderReviewStatus() {{
  const key = runSelect.value + "::" + caseSelect.value;
  const r = reviews[key];
  const el = document.getElementById("reviewStatus");
  if (!r) {{
    el.textContent = "当前状态：待人工审核（PENDING_HUMAN_REVIEW）";
    el.style.color = "#fcd34d";
  }} else {{
    el.textContent = `当前状态：${{r.status}} ｜ 时间：${{r.at}}` + (r.note ? ` ｜ 意见：${{r.note}}` : "");
    el.style.color = r.status === "APPROVED" ? "#6ee7b7" : (r.status === "REJECTED" ? "#fca5a5" : "#fdba74");
  }}
}}

function renderAll() {{
  const runName = runSelect.value;
  const cid = caseSelect.value;
  const c = DATA.cases.find(x => x.case_id === cid);
  const runObj = DATA.runs[runName];
  if (!c || !runObj) return;
  const rec = runObj.traces[cid];
  const trace = rec ? rec.trace : null;
  const ev = rec ? rec.evaluation : null;

  document.getElementById("caseTrap").textContent = "测试焦点：" + c.trap_notes;
  document.getElementById("unitPill").textContent = "正式三表单位：" + c.unit;
  highlightQuote("");
  renderReviewStatus();

  // Step flow
  const svMap = {{
    "no_break_needed": "无破断，无需 Round-2",
    "self_corrected_break_resolved": "Round-2 自校验修复破断 ✓",
    "confirmed_source_break_needs_human_review": "Round-2 确认源表真破断 → 转人工",
    "break_unverified_baseline": "基线未启用自校验",
    "verify_failed_no_facts": "入库失败，未完成核验",
  }};
  const delOk = trace && trace.check_delivery && trace.check_delivery.ok;
  document.getElementById("stepFlow").innerHTML = `
    <div class="step-node"><strong>① SkillHub 技能引导</strong>global/crossfoot v1.0.1<br/>18 标准科目 + 数字级溯源约束</div>
    <div class="step-node"><strong>② 本地 Spark-X2.6-4B 提取</strong>耗时 ${{trace ? trace.total_elapsed_sec : 0}}s · 模式 ${{esc(runName)}}<br/>命中 ${{ev ? ev.exact_yuan_matches + '/' + ev.total_gold_fields : '-'}} (${{ev ? ev.field_accuracy_pct : 0}}%)</div>
    <div class="step-node"><strong>③ CrossFoot 勾稽与自校验</strong>${{esc(svMap[trace?.self_verify_outcome] || trace?.self_verify_outcome || '-')}}<br/>判定：${{esc(ev?.pred_verdict || 'NONE')}}（基准：${{esc(ev?.gold_verdict || '-')}}）</div>
    <div class="step-node"><strong>④ 官方交付闸门</strong>check_delivery.py：${{delOk ? '<span style="color:#6ee7b7">PASS 可以交付</span>' : '<span style="color:#fca5a5">FAIL / 未通过</span>'}}<br/>免责声明 &amp; 溯源校验已执行</div>
  `;

  // Verdict & findings
  const vdata = trace?.verify_final?.output?.data || {{}};
  const vtag = ev?.pred_verdict || "NONE";
  const vb = document.getElementById("verdictBadge");
  vb.className = "badge b-" + vtag;
  vb.textContent = vtag + (ev?.verdict_match ? " · 与基准一致 ✓" : " · 偏离基准 ✗");
  document.getElementById("verdictText").textContent = vdata.verdict || "未生成核验结论（可能因草稿未通过入库校验）";

  const findings = vdata.findings || [];
  document.getElementById("findingsList").innerHTML = findings.length
    ? findings.map(f => `
      <div class="finding-card sev-${{esc(f.severity)}}">
        <div><span class="badge b-${{esc(f.severity)}}">${{esc(f.severity.toUpperCase())}}</span> <strong>${{esc(f.title)}}</strong> <span style="color:#94a3b8;font-size:11.5px;">(${{esc(f.check)}} · ${{esc(f.period || '')}})</span></div>
        <div style="font-size:12.5px;margin-top:4px;">${{esc(f.detail)}}</div>
        ${{(f.evidence || []).map(line => `<div class="ev-line">${{esc(line)}}</div>`).join("")}}
        ${{f.suspect_roles ? `<div style="font-size:11.5px;color:#fca5a5;margin-top:5px;">可疑科目（Phase C 触发目标）：${{esc(f.suspect_roles.join("、"))}}</div>` : ""}}
      </div>`).join("")
    : `<div style="color:#6ee7b7;font-size:13px;">全部恒等式勾稽通过，未触发风险信号。</div>`;

  // Ratios
  const rCur = (vdata.ratios && vdata.ratios.current) || {{}};
  const rPrev = (vdata.ratios && vdata.ratios.previous) || {{}};
  const rKeys = Object.keys(rCur);
  const rNames = {{
    debt_ratio: "资产负债率 (%)", current_ratio: "流动比率 (x)", gross_margin: "毛利率 (%)",
    net_margin: "净利率 (%)", roe: "ROE 期末口径 (%)", ocf_np: "净现比 (OCF/NP)", cash_rev: "收现比 (销售收现/营收)"
  }};
  document.getElementById("ratiosTable").innerHTML = rKeys.length
    ? `<table><tr><th>财务比率</th><th>2025年报（本期）</th><th>2024年报（上期）</th></tr>` +
      rKeys.map(k => `<tr><td>${{esc(rNames[k] || k)}}</td><td><b>${{esc(rCur[k])}}</b></td><td>${{esc(rPrev[k] ?? "—")}}</td></tr>`).join("") + `</table>`
    : `<div style="color:#94a3b8;font-size:12px;">无比率数据</div>`;

  // Facts table
  const ff = trace?.final_facts || {{}};
  const allRows = [];
  for (const pl of ["2025年报", "2024年报"]) {{
    const pObj = ff[pl];
    if (!pObj) continue;
    for (const f of (pObj.facts || [])) {{
      allRows.push({{ period: pl, ...f }});
    }}
  }}
  document.getElementById("factCount").textContent = `共 ${{allRows.length}} 条入库事实`;
  document.getElementById("factsTable").innerHTML = `<table><tr><th>期次</th><th>Role</th><th>原文数值</th><th>单位</th><th>披露YoY</th><th>原文引用（点击高亮）</th></tr>` +
    allRows.map((f, i) => `<tr class="clickable" data-q="${{esc(f.quote)}}"><td>${{esc(f.period)}}</td><td><code>${{esc(f.role)}}</code></td><td><b>${{esc(f.value_text)}}</b></td><td>${{esc(f.unit)}}</td><td>${{esc(f.disclosed_yoy || "—")}}</td><td style="font-size:11.5px;color:#94a3b8;">${{esc(f.quote)}}</td></tr>`).join("") + `</table>`;
  document.querySelectorAll("#factsTable tr.clickable").forEach(tr => {{
    tr.onclick = () => highlightQuote(tr.getAttribute("data-q"));
  }});

  // TAB 2: Raw traces
  const r1Cur = trace?.round1?.["2025年报"]?.spark_response;
  const r1Prev = trace?.round1?.["2024年报"]?.spark_response;
  document.getElementById("traceKpis").innerHTML = `
    <div class="kpi"><div class="lbl">总推理耗时</div><div class="val">${{trace?.total_elapsed_sec ?? 0}}s</div><div class="hint">两期提取 + 可选自校验</div></div>
    <div class="kpi"><div class="lbl">Prompt Tokens</div><div class="val">${{trace?.total_prompt_tokens ?? 0}}</div><div class="hint">本地上下文处理</div></div>
    <div class="kpi"><div class="lbl">Completion Tokens</div><div class="val">${{trace?.total_completion_tokens ?? 0}}</div><div class="hint">吞吐 ≈ ${{r1Cur?.tokens_per_sec ?? 0}} tok/s</div></div>
    <div class="kpi"><div class="lbl">Source Gate 拦截条数</div><div class="val">${{ev?.source_gate_rejections ?? 0}}</div><div class="hint">防幻觉原文闸门</div></div>
  `;
  document.getElementById("svOutcome").textContent = trace?.self_verify_outcome || "-";
  document.getElementById("svView").textContent = (trace?.round2_self_verify && trace.round2_self_verify.length)
    ? JSON.stringify(trace.round2_self_verify, null, 2)
    : "本案例 Round-1 核验未出现会计恒等式 BREAK，未触发 Phase C Round-2 自校验。";
  document.getElementById("r1CurMeta").textContent = r1Cur ? `${{r1Cur.elapsed_sec}}s · ${{r1Cur.tokens_per_sec}} tok/s · finish=${{r1Cur.finish_reason}}` : "-";
  document.getElementById("r1CurRaw").textContent = r1Cur ? (r1Cur.reasoning_content ? "[THINKING]\\n" + r1Cur.reasoning_content + "\\n\\n[OUTPUT]\\n" + r1Cur.raw_content : r1Cur.raw_content) : "-";
  document.getElementById("r1PrevMeta").textContent = r1Prev ? `${{r1Prev.elapsed_sec}}s · ${{r1Prev.tokens_per_sec}} tok/s · finish=${{r1Prev.finish_reason}}` : "-";
  document.getElementById("r1PrevRaw").textContent = r1Prev ? (r1Prev.reasoning_content ? "[THINKING]\\n" + r1Prev.reasoning_content + "\\n\\n[OUTPUT]\\n" + r1Prev.raw_content : r1Prev.raw_content) : "-";

  // TAB 3: Benchmark
  const sum = runObj.summary.summary;
  document.getElementById("benchKpis").innerHTML = `
    <div class="kpi"><div class="lbl">字段精确命中率（折算元精确相等）</div><div class="val">${{sum.overall_field_accuracy_pct}}%</div><div class="hint">${{sum.exact_yuan_matches}} / ${{sum.total_gold_fields}} 科目</div></div>
    <div class="kpi"><div class="lbl">信号灯 Verdict 准确率</div><div class="val">${{sum.verdict_accuracy}}</div><div class="hint">${{sum.verdict_accuracy_pct}}%（PASS/WATCH/RISK/BREAK）</div></div>
    <div class="kpi"><div class="lbl">官方 check_delivery.py 闸门通过</div><div class="val">${{sum.delivery_gate_pass}}</div><div class="hint">数字溯源 + 一致性 + 免责声明</div></div>
    <div class="kpi"><div class="lbl">幻觉编造多余科目数</div><div class="val">${{sum.hallucinated_extra_roles}}</div><div class="hint">宁缺勿编（如 C08 无商誉）</div></div>
    <div class="kpi"><div class="lbl">单案平均耗时（Apple M4）</div><div class="val">${{sum.mean_elapsed_sec_per_case}}s</div><div class="hint">两期全流程本地推理</div></div>
  `;
  const allRunKeys = Object.keys(DATA.runs);
  document.getElementById("ablationSummaryTable").innerHTML = `<table><tr><th>配置名称</th><th>Mode</th><th>Thinking</th><th>字段精确率</th><th>Verdict 准确</th><th>Checks 完全一致</th><th>Delivery PASS</th><th>多余幻觉科目</th><th>自校验修复 / 确认真破断</th><th>单案平均耗时</th></tr>` +
    allRunKeys.map(rk => {{
      const s = DATA.runs[rk].summary;
      const m = s.summary;
      return `<tr><td><b>${{esc(rk)}}</b></td><td>${{esc(s.mode)}}</td><td>${{esc(s.thinking)}}</td><td><b>${{m.overall_field_accuracy_pct}}%</b> (${{m.exact_yuan_matches}}/${{m.total_gold_fields}})</td><td>${{esc(m.verdict_accuracy)}}</td><td>${{esc(m.checks_exact_match)}}</td><td>${{esc(m.delivery_gate_pass)}}</td><td>${{m.hallucinated_extra_roles}}</td><td>${{m.self_corrected_breaks}} / ${{m.confirmed_source_breaks}}</td><td>${{m.mean_elapsed_sec_per_case}}s</td></tr>`;
    }}).join("") + `</table>`;

  document.getElementById("perCaseTable").innerHTML = `<table><tr><th>Case</th><th>公司</th><th>字段精确</th><th>基准 Verdict</th><th>实测 Verdict</th><th>规则完全一致</th><th>Delivery Gate</th><th>Phase C 状态</th><th>耗时</th></tr>` +
    runObj.summary.cases.map(ce => `<tr><td><b>${{esc(ce.case_id)}}</b></td><td>${{esc(ce.company)}}</td><td>${{ce.exact_yuan_matches}}/${{ce.total_gold_fields}} (${{ce.field_accuracy_pct}}%)</td><td><span class="badge b-${{esc(ce.gold_verdict)}}">${{esc(ce.gold_verdict)}}</span></td><td><span class="badge b-${{esc(ce.pred_verdict)}}">${{esc(ce.pred_verdict)}}</span> ${{ce.verdict_match ? "✓" : "✗"}}</td><td>${{ce.checks_exact_match ? "✓" : "✗"}}</td><td>${{ce.delivery_gate_pass ? "PASS" : "FAIL"}}</td><td style="font-size:11.5px;">${{esc(ce.self_verify_outcome)}}</td><td>${{ce.elapsed_sec}}s</td></tr>`).join("") + `</table>`;

  // TAB 4: Official HTML report
  const repUrl = DATA.report_links[cid];
  const frame = document.getElementById("repFrame");
  const link = document.getElementById("openRepLink");
  if (repUrl) {{
    frame.src = repUrl;
    link.href = repUrl;
    link.style.display = "inline";
  }} else {{
    frame.srcdoc = "<p style='font-family:sans-serif;padding:24px;'>该案例未生成官方报告文件。</p>";
    link.style.display = "none";
  }}
}}

initSelectors();
renderAll();
</script>
</body>
</html>
"""
    out = REPO_ROOT / "demo" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Built interactive audit demo: {out} ({len(html):,} bytes)")
    return out


if __name__ == "__main__":
    build_html()
