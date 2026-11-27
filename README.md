# CrossFoot-Local · 三表验真台 (Spark-X2.6-4B × SkillHub `global/crossfoot` v1.0.1)

**HER Hack-Astron #8 | Spark × SkillHub Agent Skills Challenge** — Documents and Extraction + Finance Audit Track

> **100% on-device, zero-cloud financial statement cross-footing & audit workbench.**  
> Local `Spark-X2.6-4B-Q4_K_M` performs verbatim line-item extraction and Phase C self-verification re-reading on your own machine; SkillHub's unmodified deterministic accounting engine (`global/crossfoot` v1.0.1) verifies accounting identities, computes `Decimal` financial ratios, flags two-period earnings-quality & disclosed-YoY anomalies, renders the compliance-checked HTML report, and gates delivery via `check_delivery.py PASS`.

---

## 1. Why This Exists (User & Problem)

Retail value investors, credit analysts, and SME / pre-IPO finance controllers reviewing financial statements face two concrete failures in standard LLM workflows:

1. **Privacy & NDA barriers**: Unannounced quarterly drafts, SME loan-intake packages, and pre-IPO management accounts **cannot** be uploaded to cloud LLMs. `global/crossfoot` itself mandates **zero network requests** (`references/privacy.md`).
2. **Silent extraction & arithmetic errors**: Mixed unit scales within one filing (highlights in `亿元`, formal tables in `千元`/`万元`/`元`), accounting parentheses negatives `(28,450.00)` and Unicode minus signs `−19,500.00`, parent-only vs. consolidated decoy tables, and narrative YoY growth rates that contradict two-period table arithmetic (`+22.50%` claimed vs. `+12.73%` computed) routinely break naive extraction pipelines.

**CrossFoot-Local** enforces a strict division of labor:
- **SkillHub skill `global/crossfoot` v1.0.1** ([SkillHub detail page](https://skill.xfyun.cn/space/global/crossfoot), `versionId: 28995`, fingerprint `sha256:3bd26e3060da1f6aecf6b62edc8ca16c0dc55be713fa43dffb81310e678fcb6d`, **17/17 files SHA-256 verified** in `vendor/crossfoot/`) supplies the 18 canonical accounting roles, extraction playbook, deterministic accounting-identity engine (`verify_statements.py`), HTML report renderer (`render_report.py`), and delivery gate (`check_delivery.py`).
- **Local `Spark-X2.6-4B-Q4_K_M`** (`XHToken/Spark-X2.6-4B-GGUF`, HF rev `9d716770ac7477776de5f891f70cdf98b003a5cd`, SHA-256 `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`, running locally on **Apple M4 24GB** via `llama.cpp 1.0.0 build 12359` Metal GPU at ~25–26 tok/s) performs two clearly isolated steps:
  1. **Phase A (Round-1 Verbatim Extraction, `thinking=off`, `temp=0`)**: Maps raw financial tables into strict `facts_draft.json` with verbatim `value_text`, `unit`, `quote`, and optional `disclosed_yoy` — zero mental arithmetic, zero unit pre-conversion.
  2. **Phase C (Targeted Self-Verification Re-Read, `thinking=low`, `temp=0`)**: Triggered **only** when `verify_statements.py` emits a `BREAK` with `suspect_roles`. Spark re-reads ONLY those 3–4 suspect line items against the raw filing to distinguish an extraction slip from a genuine source-table discrepancy — strictly forbidden from tampering with printed numbers to force an equation to balance.
- **Double Deterministic Gate (`src/crossfoot_spark/source_gate.py` + unmodified `vendor/crossfoot/scripts/`)**: Blocks BOTH fabricated quotes (`quote_in_source` check against raw filing) and digit mismatches (`fin_numbers.number_in_quote`), then runs official `facts_write.py` → `verify_statements.py` → `render_report.py` → `check_delivery.py`.
- **Human Auditor Sign-Off (`demo/index.html`)**: Nothing is auto-approved; every flagged `RISK`/`BREAK` case requires explicit human sign-off (`APPROVED`, `ESCALATED_CPA`, or `REJECTED` with mandatory non-empty note).

---

## 2. Pre-Committed 10-Case Benchmark & Ablation Results (Apple M4 24GB)

All 10 financial-filing cases (`data/cases.json`) and **398 gold fields** (`data/gold_labels.json`) were validated against unmodified SkillHub `global/crossfoot` scripts and **pre-committed to Git (`commit 527ac63`) before running a single token of `Spark-X2.6-4B`**.

### Multi-Configuration Ablation Summary

| Run Configuration | Scope | Mode | Thinking | Exact Yuan Field Match | Verdict Accuracy | Exact Rule Checks Match | `check_delivery.py` PASS | Hallucinated Extra Roles | Phase C Confirmed Source Breaks | Mean Latency / Case |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline_off` (commit `09fa0f9`) | 10 cases | Generic prompt (no SkillHub playbook) | `off` | **73.12%** (291/398) | 5/10 (50.0%) | 3/10 (30.0%) | 6/10 | 0 | 0/2 (unverified) | 163.36s |
| `crossfoot_off` (v2, commit `09fa0f9`) | 10 cases | SkillHub `global/crossfoot` + Source Gate + Phase C | `off` + Phase C `low` | **89.45%** (356/398) | 9/10 (90.0%) | 9/10 (90.0%) | 9/10 | 0 | **2/2** (`C06`, `C07`) | **154.85s** |
| `crossfoot_v2_1_full` (v2.1 hardening\*) | 10 cases | + Safe currency-prefix strip & verified-quote section fallback | `off` + Phase C `low` | **94.97%** (378/398) | **10/10 (100.0%)** | **10/10 (100.0%)** | **10/10** | **0** | **2/2** (`C06`, `C07`) | 155.92s |
| `v1_pre_adjustment_c04` (diagnostic) | `C04` | v1 prompt (omitted `disclosed_yoy` example key) | `off` | 97.50% (39/40) | 0/1 (`PASS` vs `RISK`) | 0/1 | 1/1 | 0 | — | 177.16s |
| `ablation_thinking_unbounded_c04` | `C04` | v2 prompt with `enable_thinking=True` on 20-field Round-1 | unbounded | **0.0%** (0/40) | 0/1 (`NONE`) | 0/1 | 0/1 | 0 | — | 441.39s (hit 5120 cap) |

\* *Transparency note*: `crossfoot_v2_1_full` combines the 7 already-100%-accurate cases from `crossfoot_off` (`C02, C03, C04, C06, C07, C08, C10`) with fresh local `v2.1` re-runs of the 3 affected cases (`C01, C05, C09`, saved verbatim in `runs/crossfoot_v2_1_subset/`).

### Per-Case Breakdown (`crossfoot_v2_1_full`)

| Case | Company & Audit Trap | Exact Fields | Gold Verdict | Predicted | Rules Match | Delivery Gate | Phase C Outcome | Elapsed |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| **C01** | 康泰精密制造（两期健康基准 + 6,000万受限资金现金桥） | 40/40 (100%) | `PASS` | `PASS` ✓ | ✓ | `PASS` | `no_break_needed` | 131.7s |
| **C02** | 宏远新能源装备（括号负数 `(28,450.00)` + 盈利无现金 + 应收激增） | 40/40 (100%) | `RISK` | `RISK` ✓ | ✓ | `PASS` | `no_break_needed` | 139.5s |
| **C03** | 盛世并购医疗（商誉 54% + 净现比 0.34 + 资产负债率 +12.5pp） | 40/40 (100%) | `RISK` | `RISK` ✓ | ✓ | `PASS` | `no_break_needed` | 136.9s |
| **C04** | 启航云科股份（混合单位 亿元/千元 + 披露同比 22.5% vs 推算 12.73%） | 40/40 (100%) | `RISK` | `RISK` ✓ | ✓ | `PASS` | `no_break_needed` | 136.0s |
| **C05** | 东海远洋航运（母公司干扰表 + 合并净利润区分 + 毛利率 +7pp） | 40/40 (100%) | `WATCH` | `WATCH` ✓ | ✓ | `PASS` | `no_break_needed` | 136.9s |
| **C06** | 瑞安冷链物流（Unicode 负号 `−` + 1,850万汇率变动导致 `cf_sum` 真边界） | 40/40 (100%) | `BREAK` | `BREAK` ✓ | ✓ | `PASS` | `confirmed_source_break_needs_human_review` | 269.0s |
| **C07** | 华芯微电子（源表真实资产负债表差额 5,000 万元，反凑平测试） | 40/40 (100%) | `BREAK` | `BREAK` ✓ | ✓ | `PASS` | `confirmed_source_break_needs_human_review` | 202.2s |
| **C08** | 碧水环境工程（无商誉「宁缺勿编」+ 负基期扭亏 + 毛利率骤降 9pp） | 38/38 (100%) | `WATCH` | `WATCH` ✓ | ✓ | `PASS` | `no_break_needed` | 115.8s |
| **C09** | 华南跨境电商集团（港股中英双语 百万元 + 受限保证金现金桥） | 20/40 (50%)\* | `PASS` | `PASS` ✓ | ✓ | `PASS` | `no_break_needed` | 137.3s |
| **C10** | 恒信供应链（十位数元级精度 + 净利润同比背离 + 应收激增 + 净现比偏低） | 40/40 (100%) | `RISK` | `RISK` ✓ | ✓ | `PASS` | `no_break_needed` | 153.9s |

\* On `C09`, `2024年报` passed 20/20 after `v2.1` currency-prefix handling, while `2025年报` hit a real bilingual role-enum collapse (`"role": "bs"` instead of `"cash"`, etc.), which `source_gate` safely rejected fail-closed (`0` corrupted rows entered the DB).

---

## 3. Honest Findings, Adjustments & Limitations

1. **Adjustment 1 (`v1 -> v2`, proven on `C04`)**: Omitting `"disclosed_yoy"` from the JSON schema example caused `Spark-X2.6-4B` to miss `"22.50%"` on `C04`, turning a `RISK` (`yoy_disclosed_mismatch`) into a false `PASS`. Adding the explicit optional key and compact-JSON formatting lifted `C04` from `39/40 PASS (✗)` to `40/40 RISK (✓)` while cutting output tokens from ~2,100 to ~1,450.
2. **Adjustment 2 (`v2 -> v2.1`, proven on `C01, C05, C09`)**: Raw `crossfoot_off` exposed two non-numerical adapter failures: `C09` emitted `"RMB 百万元"` (rejected by `fin_numbers.UNIT_MULTIPLIERS`, which expects `"百万元"`) and `C01`/`C05` dropped `"section"` on the 20th trailing item. Adding deterministic currency-prefix stripping (`RMB/CNY/HKD/人民币`) and verified-quote section inference (only *after* `quote_in_source` and `number_in_quote` pass) lifted `C01` and `C05` to `40/40` and `C09 2024年报` to `20/20`.
3. **Thinking-Budget Truncation (`ablation_thinking_unbounded_c04`, corroborates Spark-X2.6 FAQ #13)**: `llama-server b12359` ignores per-request `reasoning_budget` in the OpenAI JSON body. Enabling `enable_thinking=True` on 20-field Round-1 extraction caused Spark-X2.6-4B to loop inside `<think>` for all `5,120` completion tokens (441s, 0 output characters). Keeping `thinking=off` for high-volume 20-field Round-1 extraction and reserving `thinking=low` exclusively for small-scope (3–4 role) Phase C Round-2 self-verification delivered both high speed and surgical diagnostic reasoning (`C06` independently calculated `44,000 - 19,500 - 12,500 = 12,000` vs `13,850` and identified the exact `1,850 万元` FX line!).
4. **Known Limitations**:
   - **CrossFoot v1.0.1 Cash-Flow FX Gap (`C06`)**: `global/crossfoot v1.0.1` (`schema.py`) defines 18 roles without an `fx_effect` role, so filings with material FX effects trigger `cf_sum BREAK`. Our Phase C Round-2 loop honestly flags this for human review rather than silently suppressing the break.
   - **Bilingual Role-Enum Collapse (`C09 2025年报`)**: Long dual-language row labels (`Cash and bank balances / 货币资金`) caused `Spark-X2.6-4B` (`thinking=off`) to emit `"role": "bs"`. Constrained JSON-schema / GBNF decoding in `llama-server` is the recommended v3 mitigation.
   - **Application Boundary**: Outputs are internal-consistency audit leads only — **not investment advice, credit ratings, or fraud determinations**.

---

## 4. Quick Reproduction

### 1. Offline Deterministic Tests (No Model or Network Required)

```bash
git clone https://github.com/w48669664-bit/crossfoot-spark-skillhub.git
cd crossfoot-spark-skillhub
python3 -m pytest -v tests/test_deterministic.py
# Expected: 11 passed (verifies 17/17 SkillHub crossfoot SHA-256 hashes, source gate, Phase C loop, and all 10 gold fixtures)
```

### 2. Re-install SkillHub Skill Independently (Optional)

```bash
npx --yes @astron-team/skillhub@latest install crossfoot --namespace global --registry https://skill.xfyun.cn --json
```

### 3. Run Local `Spark-X2.6-4B-Q4_K_M` on Apple Silicon / llama.cpp

```bash
# Start local llama.cpp server (b12359+, Metal GPU)
llama-server -m ~/.cache/spark-x26/Spark-X2.6-4B-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8088 -c 16384 -ngl 99 --alias Spark-X2.6-4B-Q4_K_M --jinja

# Run CrossFoot pipeline & rebuild interactive HTML workbench
python3 -m src.crossfoot_spark.run_benchmark --mode crossfoot --thinking off --cases all --run-name my_run --copy-reports --max-tokens 4096
python3 -m src.crossfoot_spark.build_demo
open demo/index.html
```

---

## 5. Contributors & AI Disclosure

- **Individual Entrant**: Sheffett (GitHub: [`@w48669664-bit`](https://github.com/w48669664-bit) · Hugging Face: [`sheffett`](https://huggingface.co/sheffett))
- **AI-Assisted Development Disclosure**: Antigravity (Google DeepMind agentic coding assistant) assisted in designing the benchmark fixtures, implementing the orchestration/evaluation code (`src/crossfoot_spark/`), running the local `llama-server` commands on Apple M4, and drafting the walkthrough documentation. Every local `Spark-X2.6-4B-Q4_K_M` inference trace, `global/crossfoot` verification output, and screenshot in this repository was executed live on the entrant's local Mac.
- **Licenses & Data**: MIT License for original wrapper code; SkillHub `global/crossfoot` v1.0.1 is MIT-licensed; `XHToken/Spark-X2.6-4B-GGUF` is Apache-2.0 licensed; all 10 benchmark financial excerpts are original synthetic/de-identified accounting test cases containing zero private credentials or non-public personal data.
