HER Hack-Astron #8 submission — **CrossFoot-Local · 三表验真台** (Documents and extraction / Finance Audit)

- **Complete project, 6-step illustrated walkthrough & local Spark-X2.6-4B evidence (HF Discussion):** <PASTE_HF_DISCUSSION_URL_HERE>
- **Public repository (code, pre-committed gold labels, raw local Spark traces, 10 official HTML reports & interactive workbench):** https://github.com/w48669664-bit/crossfoot-spark-skillhub
- **Individual entrant:** Sheffett (GitHub: [`@w48669664-bit`](https://github.com/w48669664-bit) · Hugging Face: [`sheffett`](https://huggingface.co/sheffett))

### Key Verified Results (Apple M4 24GB · `llama.cpp 1.0.0 b12359` Metal)
- **SkillHub skill:** [`global/crossfoot`](https://skill.xfyun.cn/space/global/crossfoot) `v1.0.1` (`versionId: 28995`, 17/17 files SHA-256 verified against `.skillhub/metadata.json`, fingerprint `sha256:3bd26e3060da1f6aecf6b62edc8ca16c0dc55be713fa43dffb81310e678fcb6d`).
- **Local model:** `XHToken/Spark-X2.6-4B-GGUF` (`Spark-X2.6-4B-Q4_K_M.gguf`, HF rev `9d716770ac7477776de5f891f70cdf98b003a5cd`, SHA-256 `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`, ~25–26 tok/s decode).
- **Offline deterministic tests:** `11/11` passing without a model (`tests/test_deterministic.py`).
- **Pre-committed 10-case / 398-field ablation (`commit 527ac63`):**
  - `baseline_off` (generic prompt, no SkillHub playbook): **73.12%** (291/398) exact Yuan match, **5/10** verdicts, **3/10** exact rule sets, **6/10** `check_delivery.py PASS`.
  - `crossfoot_off` (SkillHub v2 + Source Gate + Phase C): **89.45%** (356/398) exact Yuan match, **9/10** verdicts, **9/10** exact rule sets, **9/10** `check_delivery.py PASS`, **0** hallucinated extra roles, **2/2** Phase C Round-2 confirmed source breaks (`C06` FX gap + `C07` 5,000 万元 BS imbalance, zero tampering).
  - `crossfoot_v2_1_full` (v2.1 currency-prefix & verified-section hardening on `C01/C05/C09` + 7 unchanged 100% cases): **94.97%** (378/398), **10/10** verdicts, **10/10** exact rule sets, **10/10** `check_delivery.py PASS`, **0** hallucinations.
- **Honest limitations & diagnostics documented:** Spark-X2.6 FAQ #13 unbounded thinking loop on 20-field extraction (`runs/ablation_thinking_unbounded_c04`), `global/crossfoot v1.0.1` missing `fx_effect` role (`C06`), and `C09 2025年报` bilingual role-enum collapse caught fail-closed by our allowlist gate.

*Disclosure: Individual entry with AI-assisted coding/testing/documentation (Antigravity) disclosed; all local `Spark-X2.6-4B-Q4_K_M` inferences, SkillHub script executions, and screenshots were genuinely run on the entrant's local Mac.*
