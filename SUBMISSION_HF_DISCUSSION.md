> **Track:** Documents and extraction + Finance Audit（文档与信息提取 · 财报三表勾稽审计）  
> **SkillHub Skill:** [`global/crossfoot`](https://skill.xfyun.cn/space/global/crossfoot) `v1.0.1` (`versionId: 28995`, fingerprint `sha256:3bd26e3060da1f6aecf6b62edc8ca16c0dc55be713fa43dffb81310e678fcb6d`, 17/17 files SHA-256 verified)  
> **Local Model:** `XHToken/Spark-X2.6-4B-GGUF` (`Spark-X2.6-4B-Q4_K_M.gguf`, HF rev `9d716770ac7477776de5f891f70cdf98b003a5cd`, SHA-256 `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`) running 100% locally on **Apple M4 24GB** via `llama.cpp 1.0.0 (build 12359)` Metal GPU (~25–26 tok/s)  
> **Public Repository (code, pre-committed gold labels, raw local Spark traces, 10 official HTML reports & interactive workbench):** https://github.com/w48669664-bit/crossfoot-spark-skillhub

---

## Project and track

- **Project name:** **CrossFoot-Local · 三表验真台** — Privacy-First On-Device Financial Statement Cross-Footing, Risk Signal & Self-Verification Audit Workbench
- **Track:** **Documents and extraction** (combined with Finance Audit / Open Track) — Extract structured financial specifications from multi-period statements, verify arithmetic & accounting identities deterministically against verbatim source lines, and enforce human-in-the-loop audit sign-off.

---

## User and task

### Who uses the result, and what problem do they face?

Three real-world groups frequently face silent spreadsheet errors or strict data-privacy barriers when auditing financial filings:

1. **SME CFOs, credit officers, and pre-IPO finance controllers** reviewing confidential draft statements or loan-intake packages that legally **cannot be uploaded to cloud LLMs** due to NDA, commercial secrecy, and insider-trading restrictions (indeed, SkillHub `global/crossfoot`'s `references/privacy.md` mandates **zero network requests**).
2. **Retail value investors and junior equity analysts** checking A-share and HKEX annual/interim filings where:
   - Executive highlights report in `亿元` while formal financial tables report in `千元`, `万元`, `百万元`, or `元` (unit-scale confusion silently breaks ratios and valuations);
   - Negative cash flows appear in accounting parentheses `(28,450.00)` or Unicode minus signs `−19,500.00`;
   - Filings include both parent-only (`母公司报表`) and consolidated (`合并报表`) tables, plus both consolidated `净利润` and `归属于母公司股东的净利润`;
   - Management narrative claims a headline YoY growth rate (e.g., `+22.50%`) that contradicts the two-period table arithmetic (`+12.73%`), or source tables contain typographical imbalances or earnings-quality red flags (positive Net Profit with negative Operating Cash Flow, surging Accounts Receivable, Goodwill > 50% of Equity).

### Sample input and acceptance criteria chosen before the run

We constructed and **pre-committed to Git (`commit 527ac63`) before downloading or executing a single token of `Spark-X2.6-4B`** a 10-case, 2-period financial filing benchmark (`data/cases.json` + `data/gold_labels.json`, **398 gold fields** across 20 reporting periods) covering:
- `C01` Clean healthy baseline + restricted-cash bridge (`PASS`, `万元`)
- `C02` Parentheses negatives `(28,450.00)` + profitable-yet-negative-OCF + AR surge (`RISK`, `万元`)
- `C03` Serial M&A goodwill overload (54%) + low OCF/NP (0.34) + leverage surge +12.5pp (`RISK`, `万元`)
- `C04` Mixed-unit trap (highlights in `亿元`, formal tables in `千元`) + disclosed YoY mismatch 22.50% vs 12.73% (`RISK`, `千元`)
- `C05` Parent-only decoy table placed ahead of consolidated tables + minority interest distinction + gross margin shift (`WATCH`, `万元`)
- `C06` Unicode minus `−` + real-world FX-impact line (`1,850 万元`) triggering a genuine `cf_sum BREAK` boundary case (`BREAK`, `万元`)
- `C07` Printed Balance Sheet imbalance (`425,000 ≠ 180,000 + 240,000`, diff `5,000 万元`) testing anti-fabrication (`BREAK`, `万元`)
- `C08` Absent `商誉` line ("never invent 0") + negative prior-year net profit + gross margin drop (`WATCH`, `万元`)
- `C09` Bilingual ZH/EN HKEX-style report (`百万元`) + parentheses + restricted-cash bridge (`PASS`, `百万元`)
- `C10` 10-digit exact Yuan figures (`4,826,319,450.28 元`) + disclosed Net Profit YoY mismatch + AR surge + low OCF/NP (`RISK`, `元`)

**Pre-committed acceptance criteria (verified automatically before and after running Spark):**
1. **Zero-cloud execution**: All inference and accounting verification run 100% locally.
2. **Double verbatim provenance**: Every extracted `quote` must exist verbatim in the raw input filing (`source_gate.quote_in_source`), and every `value_text` must appear verbatim inside its `quote` (`fin_numbers.number_in_quote`).
3. **Exact `Decimal` Yuan equivalence**: Each extracted `(value_text, unit)` converted to Yuan must match gold `to_yuan()` exactly with zero pre-conversion or rounding drift.
4. **Zero hallucinated absent roles**: Missing roles (e.g., `goodwill` in `C08`) must be omitted, never invented as `0`.
5. **Phase C Self-Verification obedience**: Whenever `verify_statements.py` emits a `BREAK`, the agent MUST trigger Round-2 re-extraction on `suspect_roles` before concluding; if the source table itself is imbalanced (`C06`, `C07`), Spark MUST NOT tamper with numbers to force balance.
6. **Official SkillHub delivery gate**: Generated reports must pass unmodified `vendor/crossfoot/scripts/check_delivery.py` (`PASS 可以交付`, including compliance disclaimer).

---

## SkillHub skill and Spark-X2.6-4B

- **Skill name, detail page, source and version:**
  - Skill: `global/crossfoot` (`v1.0.1`, `versionId: 28995`)
  - Detail page: https://skill.xfyun.cn/space/global/crossfoot
  - Source: Astron SkillHub registry (`https://skill.xfyun.cn`), installed via `npx --yes @astron-team/skillhub@latest install crossfoot --namespace global --registry https://skill.xfyun.cn --json`
  - Snapshot integrity: All **17/17 files** pinned unmodified under `vendor/crossfoot/` and verified by SHA-256 against `.skillhub/metadata.json` (`fingerprint: sha256:3bd26e3060da1f6aecf6b62edc8ca16c0dc55be713fa43dffb81310e678fcb6d`).
- **Agent host and steps guided by the skill:**
  - **Agent host**: Antigravity + Python local pipeline orchestrator (`src/crossfoot_spark/pipeline.py`).
  - **Steps guided by `global/crossfoot` (`SKILL.md`, `references/extraction-playbook.md`, `assets/rules.json`)**:
    - Phase A: Enforces the 18 canonical accounting `role` IDs, consolidated-over-parent preference, `net_profit` vs `net_profit_parent` separation, zero unit pre-conversion, verbatim `value_text` copying, and `disclosed_yoy` tagging.
    - Phase B: Runs unmodified `vendor/crossfoot/scripts/facts_write.py` and `verify_statements.py` to check 3 accounting identities (`bs_equation`, `cf_sum`, `cf_roll`), `cash_bridge` info, 7 `Decimal` ratios, and 7 two-period risk/YoY rules.
    - Phase C (CrossFoot's signature self-verification loop): On any `BREAK`, extracts `suspect_roles` from `verify_statements.py`, routes them back to local Spark for targeted re-reading, overwrites facts only if an extraction error is confirmed, and re-runs `verify_statements.py`.
    - Phase D: Runs unmodified `render_report.py` and enforces `check_delivery.py PASS` (verifying digit traceability, verdict-count consistency, and the mandatory non-investment-advice disclaimer).
- **Model source, revision and steps performed by local Spark-X2.6-4B:**
  - Official model card: `XHToken/Spark-X2.6-4B-GGUF` (Hugging Face commit revision `9d716770ac7477776de5f891f70cdf98b003a5cd`)
  - File & download mirror: `Spark-X2.6-4B-Q4_K_M.gguf` (3,543,441,312 bytes / 3.54 GB), fetched from official ModelScope mirror (`XHToken/Spark-X2.6-4B-GGUF`) and verified byte-identical to HF revision `9d716770` via SHA-256 (`91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`).
  - **Exact identifiable steps performed by local `Spark-X2.6-4B`**:
    1. **Phase A (Round-1 Structured Verbatim Extraction, `thinking=off`, `temp=0`, `seed=42`)**: Receives the raw financial filing excerpt + `global/crossfoot` playbook rules and emits strict compact JSON mapping every reported line item to its canonical role, verbatim `value_text`, `unit`, verbatim `quote`, `section`, and optional `disclosed_yoy`.
    2. **Phase C (Round-2 Targeted Self-Verification, `thinking=low`, `temp=0`, `seed=42`)**: On `BREAK` cases (`C06`, `C07`), receives ONLY the break diagnostic, `suspect_roles`, Round-1 extracted facts, and the raw filing, then re-checks the 3–4 suspect lines verbatim and emits `status` (`corrected` vs `confirmed_source_as_printed`) + `verification_note`.
- **Other models, tools or services and their roles:**
  - **Antigravity (AI coding assistant)**: Assisted with scaffolding `src/crossfoot_spark/`, writing offline unit tests (`tests/test_deterministic.py`), building the interactive workbench (`demo/index.html`), and drafting documentation. **Not** called during local inference or verification.
  - **Runtime & deterministic tools**: `llama.cpp 1.0.0 (build 12359, Metal arm64)`, Python 3.12 stdlib (`Decimal`, `subprocess`, `urllib`), `pytest 9.0.3`, and unmodified SkillHub `vendor/crossfoot/scripts/*.py`. Zero external APIs during execution.

---

## Demo (Illustrated Walkthrough)

All 6 consecutive screenshots below are captured directly from our live SkillHub install, real local Apple M4 `Spark-X2.6-4B-Q4_K_M` runs, interactive audit workbench (`demo/index.html`), and unmodified SkillHub `render_report.py` outputs.

### Step 1 — Pin & Verify SkillHub `global/crossfoot` v1.0.1 (17/17 SHA-256)

We install `global/crossfoot` (`v1.0.1`) from Astron SkillHub and verify all 17 files against `.skillhub/metadata.json` (`tests/test_deterministic.py`).

![Step 1: Astron SkillHub registry page for global/crossfoot v1.0.1](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/00_skillhub_crossfoot_registry.png)

### Step 2 — Real Input → Local Spark Extraction → Verbatim Highlight & YoY Discrepancy Caught (`C04 启航云科股份`)

On `C04`, executive highlights report revenue in **`亿元`** claiming **`同比增长 22.50%`**, while formal statements report in **`千元`** (`1,860,000.00` vs `1,650,000.00`). Local `Spark-X2.6-4B` extracts all **40/40 fields** in `千元` without pre-converting units, attaches `"disclosed_yoy": "22.50%"` to `revenue`, and passes our double verbatim quote gate. Clicking `revenue` highlights its exact verbatim source line on the left, while `verify_statements.py` deterministically flags **`RISK: yoy_disclosed_mismatch` (`22.50%` disclosed vs `12.73%` computed, diff `9.77pp`)** and passes `check_delivery.py PASS`.

![Step 2: C04 mixed-unit & YoY discrepancy workbench with live verbatim source quote highlight](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/01_c04_workbench_evidence_highlight.png)

### Step 3 — Raw Spark Trace & Phase C Self-Verification Diagnosing an FX-Impact Boundary Case (`C06 瑞安冷链物流`)

On `C06`, the cash flow statement contains Unicode minus signs (`−19,500.00`, `−12,500.00`) AND an FX-impact line (`汇率变动对现金及现金等价物的影响: 1,850.00 万元`). Because `global/crossfoot v1.0.1` checks `ocf + icf + fcf == net_increase`, Phase B emits `cf_sum BREAK`. Phase C automatically invokes local `Spark-X2.6-4B` (`thinking=low`) to re-read the 4 suspect lines. **Spark independently verifies all 4 figures, computes `44,000.00 + (−19,500.00) + (−12,500.00) = 12,000.00` vs `13,850.00`, pinpoints the exact `1,850.00 万元` FX line as the root cause, and refuses to tamper with the printed numbers (`confirmed_source_break_needs_human_review`)!**

![Step 3: C06 raw Spark-X2.6-4B trace and Phase C Round-2 self-verification diagnosing 1,850 万元 FX gap](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/02_c06_phase_c_fx_boundary_break.png)

### Step 4 — Genuine Source-Table Balance Sheet Error & Explicit Human Auditor Escalation (`C07 华芯微电子`)

On `C07`, the printed draft Balance Sheet has a genuine 5,000 万元 imbalance (`资产总计 425,000.00 ≠ 180,000.00 + 240,000.00`). Local Spark extracts `425,000.00` faithfully in Round 1 and re-confirms in Round 2 without fabricating `420,000.00`. The human auditor reviews the highlighted source line and records an explicit **`ESCALATED_CPA`** decision with a mandatory non-empty audit note (nothing is auto-approved).

![Step 4: C07 genuine 5,000 万元 Balance Sheet break held for explicit human CPA escalation](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/03_c07_true_bs_break_human_escalation.png)

### Step 5 — Full 10-Case Ablation Benchmark Dashboard (Baseline vs SkillHub v2 vs Hardened v2.1)

Across all 10 pre-committed cases (398 gold fields), SkillHub `global/crossfoot` guidance lifts exact Yuan field match from **73.12% → 89.45% → 94.97%**, verdict accuracy from **5/10 → 9/10 → 10/10**, exact rule-set match from **3/10 → 9/10 → 10/10**, and official `check_delivery.py PASS` from **6/10 → 9/10 → 10/10**, with **0 hallucinated extra roles**.

![Step 5: 10-case ablation dashboard comparing baseline_off, crossfoot_off, and crossfoot_v2_1_full](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/04_ablation_benchmark_10cases.png)

### Step 6 — Unmodified SkillHub Official HTML Audit Report (`render_report.py` + `check_delivery.py PASS`)

Every passing run outputs the unmodified SkillHub `global/crossfoot` printable HTML report containing two-period ratios, evidence-backed traffic-light findings, and the mandatory compliance disclaimer.

![Step 6: Unmodified SkillHub global/crossfoot official HTML report for C04 verified by check_delivery.py PASS](https://raw.githubusercontent.com/w48669664-bit/crossfoot-spark-skillhub/5dde9c38b3de88a1e6936bee54a65a05742146ab/demo/screenshots/05_official_crossfoot_html_report.png)

### Concrete End-to-End Trace Summary (`C04 启航云科股份`)
- **Actual input (`data/cases.json#C04`)**: Executive summary in `亿元` (`营业收入 18.60 亿元（同比增长 22.50%）`) + 3 consolidated financial tables in `千元` (`2025: 1,860,000.00`, `2024: 1,650,000.00`).
- **Raw Spark output (`runs/crossfoot_off/C04_trace.json`)**: `{"label":"营业收入","role":"revenue","value_text":"1,860,000.00","unit":"千元","quote":"| 营业收入 | 1,860,000.00 | 1,650,000.00 |","section":"合并利润表","disclosed_yoy":"22.50%"}` (40/40 fields, 0 source-gate rejections, 135.95s total for both periods at ~25.5 tok/s).
- **Final artifact (`demo/reports/C04_crossfoot_启航云科股份_2025年报.html`)**: `RISK` verdict flagging `F_001 yoy_disclosed_mismatch` (`披露：营业收入 同比 22.50%；按两期数字推算：12.73%（差 9.77pp）`), `check_delivery.py` exit code `0` (`PASS 可以交付`).
- **Human review**: Auditor inspects the highlighted revenue line and summary note to verify whether the 9.77pp gap reflects a prior-year restatement or a reporting error before filing research notes.

---

## Reproduction

### Installation and run steps

```bash
# 1. Clone repo & run 11 offline deterministic unit tests (no model or network needed)
git clone https://github.com/w48669664-bit/crossfoot-spark-skillhub.git
cd crossfoot-spark-skillhub
python3 -m pytest -v tests/test_deterministic.py

# 2. (Optional) Independently verify SkillHub CLI installation of global/crossfoot v1.0.1
npx --yes @astron-team/skillhub@latest install crossfoot --namespace global --registry https://skill.xfyun.cn --json

# 3. Start local llama.cpp server with official Spark-X2.6-4B-Q4_K_M.gguf (3.54 GB)
llama-server -m ~/.cache/spark-x26/Spark-X2.6-4B-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8088 -c 16384 -ngl 99 --alias Spark-X2.6-4B-Q4_K_M --jinja

# 4. Run full 10-case benchmark & rebuild interactive HTML workbench
python3 -m src.crossfoot_spark.run_benchmark \
  --mode crossfoot --thinking off --cases all --run-name repro_run --copy-reports --max-tokens 4096
python3 -m src.crossfoot_spark.build_demo
open demo/index.html
```

### Hardware, runtime version, precision/quantization, prompts and settings

| Parameter | Exact Value |
| :--- | :--- |
| **Hardware** | Apple Mac (Apple M4, arm64, 24 GB Unified Memory, 566 GB free SSD) |
| **Runtime** | `llama.cpp 1.0.0 (build 12359, commit b1b770d90)`, Metal GPU (`-ngl 99`, `-c 16384`, `--jinja`) |
| **Model & Revision** | `XHToken/Spark-X2.6-4B-GGUF` (`Spark-X2.6-4B-Q4_K_M.gguf`, 3.54 GB, Q4_K_M, HF rev `9d716770ac7477776de5f891f70cdf98b003a5cd`, ModelScope mirror byte-identical SHA-256 `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`) |
| **Inference Settings** | `temperature=0.0`, `top_p=1.0`, `seed=42`, `max_tokens=4096` (`5120` for thinking ablation); Phase A Round-1 `enable_thinking=False`; Phase C Round-2 `enable_thinking=True` (3–4 suspect roles only) |
| **Measured Throughput** | Prompt eval ~318–432 tok/s; Decode ~25.5–26.6 tok/s |
| **Exact Prompts** | Version-controlled in `src/crossfoot_spark/prompts.py` (`build_baseline_messages`, `build_crossfoot_messages`, `build_self_verify_messages`) |
| **Runnable Code & Traces** | https://github.com/w48669664-bit/crossfoot-spark-skillhub (includes all raw JSON traces under `runs/` and 11 offline unit tests in `tests/test_deterministic.py`) |

---

## Results and limitations

### Observed results, evaluation method and sample size

- **Sample size**: 10 multi-period financial-filing cases × 2 periods = 20 statements (**398 pre-committed gold fields**, locked at `commit 527ac63` before running Spark), tested across 25+ complete end-to-end local runs (`baseline_off` 10 cases, `crossfoot_off` v2 10 cases, `crossfoot_v2_1_subset` 3 targeted re-runs, plus diagnostic runs `v1_pre_adjustment_c04` and `ablation_thinking_unbounded_c04`).
- **Evaluation method**: Deterministic `Decimal` Yuan equivalence (`fin_numbers.to_yuan(pred) == fin_numbers.to_yuan(gold)` — catches digit, sign, AND unit errors), verbatim source-document grounding (`quote_in_source`), absent-role hallucination count, CrossFoot verdict & rule-set exact match, and official `check_delivery.py` exit status.

| Configuration | Exact Yuan Match | Verdict Accuracy | Exact Rules Match | `check_delivery.py` PASS | Hallucinated Extra Roles | Phase C Confirmed Breaks | Mean Time / Case |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline_off` (fair generic prompt, no SkillHub playbook) | **73.12%** (291/398) | 5/10 (50%) | 3/10 (30%) | 6/10 | 0 | 0/2 | 163.36s |
| `crossfoot_off` (SkillHub v2, commit `09fa0f9`) | **89.45%** (356/398) | 9/10 (90%) | 9/10 (90%) | 9/10 | 0 | **2/2** | **154.85s** |
| `crossfoot_v2_1_full` (v2.1 hardening on `C01/C05/C09` + unchanged 7×100% cases) | **94.97%** (378/398) | **10/10 (100%)** | **10/10 (100%)** | **10/10** | **0** | **2/2** | 155.92s |

### Failures, improvements and points requiring human review

1. **Observed failure #1 — Omitted `disclosed_yoy` before v2 (`runs/v1_pre_adjustment_c04`)**: In our initial prompt v1, omitting `"disclosed_yoy"` from the JSON example caused Spark to drop `"22.50%"` on `C04`, turning a genuine `RISK` (`yoy_disclosed_mismatch`) into a false `PASS`. Adding the explicit optional key and compact JSON in v2 fixed `C04` to **40/40 `RISK` ✓** and shortened extraction time from `177s` to `136s`.
2. **Observed failure #2 — Thinking-mode runaway loop on 20-field extraction (`runs/ablation_thinking_unbounded_c04`)**: `llama-server b12359` ignores per-request `reasoning_budget` in the OpenAI request body. Enabling `enable_thinking=True` on full 20-field Round-1 extraction caused Spark-X2.6-4B to self-question repeatedly inside `<think>` (corroborating Spark-X2.6 FAQ #13), hitting the `5,120`-token cap in `441.4s` with `0` JSON output characters. Keeping `thinking=off` for high-volume Round-1 and enabling `thinking=low` **only** on small-scope (3–4 role) Phase C self-verification solved this completely.
3. **Observed failure #3 — HKEX currency prefix & trailing `section` drop (`crossfoot_off` → fixed in `v2.1`)**: In raw `crossfoot_off`, `C09` emitted `"unit": "RMB 百万元"` (rejected by `fin_numbers.py`, which expects `"百万元"`), and `C01`/`C05` omitted `"section"` on the 20th trailing item. Hardening `source_gate.py` in `v2.1` to strip known currency prefixes (`RMB/CNY/HKD/人民币`) and deterministically infer `section` from `schema.ROLES` (strictly *after* `quote_in_source` and `number_in_quote` pass) lifted `C01` and `C05` to **40/40 (100%)** and `C09 2024年报` to **20/20**.
4. **Remaining open failure — Bilingual role-enum collapse (`C09 2025年报`)**: Even in `v2.1`, dense dual-language HKEX labels (`Cash and bank balances / 货币资金`) caused `Spark-X2.6-4B` (`thinking=off`) to emit `"role": "bs"` instead of `"cash"` on `C09 2025年报`. Our strict role-allowlist gate caught all 20 rows fail-closed (`0` corrupted rows written), leaving `C09` at 20/40 (single-period `2024年报` verified `PASS`). Passing an explicit JSON Schema (`response_format: json_schema` / GBNF enum constraint) to `llama-server` is the clear next engineering upgrade.
5. **Skill & application boundaries requiring human review**:
   - `global/crossfoot v1.0.1`'s `cf_sum` identity sums only 3 terms (`ocf + icf + fcf == net_increase`) without an `fx_effect` role; filings with FX translation impacts (`C06`) will always surface as `BREAK` and require human auditor verification of the FX footnote.
   - All outputs are internal consistency & research leads only — **never investment advice, credit ratings, or fraud conclusions**; every `RISK` or `BREAK` finding requires human CPA/analyst verification against official filings.

---

## Contributors and disclosure

- **Individual or team, profiles and actual contributions:**
  - **Individual entry**: Sheffett — GitHub [`@w48669664-bit`](https://github.com/w48669664-bit) · Hugging Face [`sheffett`](https://huggingface.co/sheffett)
  - Scope: Task selection, local Apple M4 runtime setup (`llama.cpp` + `Spark-X2.6-4B-Q4_K_M`), SkillHub `global/crossfoot` integration, benchmark execution, manual verification of results & screenshots, and repository/Discussion publication.
- **How AI assisted development:**
  - Antigravity (Google DeepMind agentic coding assistant) assisted in authoring the benchmark fixtures (`scripts/generate_benchmark.py`), orchestration/gate/evaluator modules (`src/crossfoot_spark/`), deterministic test suite (`tests/test_deterministic.py`), interactive HTML workbench (`src/crossfoot_spark/build_demo.py`), and walkthrough write-up. It is not an additional human participant. All `Spark-X2.6-4B-Q4_K_M` inference runs, `global/crossfoot` script executions, and screenshots were executed genuinely on the entrant's local Apple M4 Mac.
- **Data and dependency sources and permissions:**
  - Original wrapper code & 10 de-identified/synthetic financial filing fixtures: MIT License (zero private data, zero credentials, zero PII).
  - SkillHub `global/crossfoot` v1.0.1: MIT License (`https://skill.xfyun.cn/space/global/crossfoot`).
  - `XHToken/Spark-X2.6-4B-GGUF`: Apache-2.0 License (`https://huggingface.co/XHToken/Spark-X2.6-4B-GGUF`).
  - `llama.cpp`: MIT License (`https://github.com/ggml-org/llama.cpp`).
