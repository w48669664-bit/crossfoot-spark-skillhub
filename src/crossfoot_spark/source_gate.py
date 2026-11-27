"""Source-document verbatim provenance gate and unmodified SkillHub crossfoot runner."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "vendor" / "crossfoot"
SCRIPTS_DIR = SKILL_DIR / "scripts"

# Import fin_numbers / schema from the pinned SkillHub package without modifying it.
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import fin_numbers  # noqa: E402
import schema  # noqa: E402


def verify_skill_integrity(skill_dir: Path = SKILL_DIR) -> dict[str, Any]:
    """Verify every file in the pinned SkillHub crossfoot snapshot against metadata.json."""
    meta_path = skill_dir / ".skillhub" / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    checked = 0
    mismatches = []
    for rel, expected_sha in meta["files"].items():
        fp = skill_dir / rel
        if not fp.exists():
            mismatches.append({"file": rel, "error": "missing"})
            continue
        actual = hashlib.sha256(fp.read_bytes()).hexdigest()
        if actual != expected_sha:
            mismatches.append({"file": rel, "expected": expected_sha, "actual": actual})
        checked += 1
    return {
        "ok": len(mismatches) == 0,
        "slug": f"{meta['namespace']}/{meta['slug']}",
        "version": meta["version"],
        "versionId": meta.get("versionId"),
        "fingerprint": meta["fingerprint"],
        "files_checked": checked,
        "total_files": len(meta["files"]),
        "mismatches": mismatches,
    }


def _norm_ws(text: str) -> str:
    """Normalize whitespace and fullwidth spaces/punctuation variations for verbatim substring checks."""
    s = str(text or "")
    s = s.replace("\u3000", " ").replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def quote_in_source(quote: str, source_text: str) -> bool:
    """Return True iff the extracted quote occurs verbatim (up to whitespace normalization) in source_text."""
    q = _norm_ws(quote)
    if len(q) < 4:
        return False
    src = _norm_ws(source_text)
    if q in src:
        return True
    # Also tolerate pipe/tab table separators collapsed to spaces
    q_nopipe = re.sub(r"\s*\|\s*", " ", q).strip()
    src_nopipe = re.sub(r"\s*\|\s*", " ", src).strip()
    return len(q_nopipe) >= 4 and q_nopipe in src_nopipe


_CURRENCY_PREFIX_RE = re.compile(r"^(?:RMB|CNY|HKD|USD|人民币)\s*", flags=re.IGNORECASE)
_STMT_DEFAULT_SECTION = {
    "bs": "合并资产负债表",
    "is": "合并利润表",
    "cf": "合并现金流量表",
}


def normalize_unit(unit: str) -> str:
    """Normalize currency-prefixed unit labels (e.g. 'RMB 百万元' -> '百万元') ONLY when the
    stripped unit is an exact supported key in global/crossfoot fin_numbers.UNIT_MULTIPLIERS.
    Never invents or converts scale.
    """
    u = str(unit or "").strip()
    if fin_numbers.unit_multiplier(u) is not None:
        return u
    stripped = _CURRENCY_PREFIX_RE.sub("", u).strip()
    if stripped and fin_numbers.unit_multiplier(stripped) is not None:
        return stripped
    return u


def filter_and_audit_draft(draft: dict[str, Any], source_text: str) -> dict[str, Any]:
    """Audit an LLM-produced facts_draft against BOTH:
    1. Source-document verbatim quote check (blocks fabricated quotes), and
    2. CrossFoot schema + digit-in-quote check (fin_numbers.number_in_quote).

    Returns a cleaned draft with only verified facts plus a detailed rejected list.
    """
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    normalizations: list[dict[str, Any]] = []
    seen_roles: set[str] = set()
    default_unit_raw = str(draft.get("unit") or "").strip()
    default_unit = normalize_unit(default_unit_raw)

    raw_facts = draft.get("facts") if isinstance(draft, dict) else []
    if not isinstance(raw_facts, list):
        raw_facts = []

    for idx, f in enumerate(raw_facts):
        if not isinstance(f, dict):
            rejected.append({"index": idx, "reason": "not_a_dict", "item": f})
            continue
        role_raw = str(f.get("role") or "").strip()
        role_n = schema.ROLE_ZH.get(role_raw) or (role_raw if role_raw in schema.ROLES else None)
        if role_n is None:
            rejected.append({"index": idx, "role": role_raw, "reason": "unknown_role", "item": f})
            continue
        if role_n in seen_roles:
            rejected.append({"index": idx, "role": role_n, "reason": "duplicate_role", "item": f})
            continue
        value_text = str(f.get("value_text") or "").strip()
        quote = str(f.get("quote") or "").strip()
        section = str(f.get("section") or "").strip()
        unit_raw = str(f.get("unit") or default_unit_raw).strip()
        unit = normalize_unit(unit_raw)

        if not value_text or not quote:
            rejected.append({"index": idx, "role": role_n, "reason": "missing_required_fields", "item": f})
            continue
        if fin_numbers.unit_multiplier(unit) is None:
            rejected.append({"index": idx, "role": role_n, "reason": f"unsupported_unit:{unit_raw}", "item": f})
            continue
        if fin_numbers.parse_amount(value_text) is None:
            rejected.append({"index": idx, "role": role_n, "reason": f"unparseable_number:{value_text}", "item": f})
            continue
        if not fin_numbers.number_in_quote(value_text, quote):
            rejected.append({"index": idx, "role": role_n, "reason": "number_not_in_quote", "item": f})
            continue
        if not quote_in_source(quote, source_text):
            rejected.append({"index": idx, "role": role_n, "reason": "quote_not_in_source_document", "item": f})
            continue

        if unit != unit_raw:
            normalizations.append({"role": role_n, "field": "unit", "from": unit_raw, "to": unit})
        if not section:
            section = _STMT_DEFAULT_SECTION[schema.ROLES[role_n][0]]
            normalizations.append({"role": role_n, "field": "section", "from": "", "to": section})

        clean_item: dict[str, Any] = {
            "label": str(f.get("label") or schema.ROLES[role_n][1]).strip(),
            "role": role_n,
            "value_text": value_text,
            "unit": unit,
            "quote": quote[:300],
            "section": section,
        }
        dy = f.get("disclosed_yoy")
        if dy is not None and str(dy).strip():
            dy_s = str(dy).strip()
            if not dy_s.endswith("%"):
                dy_s = dy_s + "%"
            # Normalize leading '+' which fin_numbers.parse_pct does not accept
            if dy_s.startswith("+"):
                dy_s = dy_s[1:]
            if fin_numbers.parse_pct(dy_s) is not None:
                clean_item["disclosed_yoy"] = dy_s
        seen_roles.add(role_n)
        accepted.append(clean_item)

    cleaned_draft = {
        "schema_version": "1.0",
        "company": str(draft.get("company") or "").strip(),
        "period_label": str(draft.get("period_label") or "").strip(),
        "period_end": str(draft.get("period_end") or "").strip(),
        "unit": default_unit if fin_numbers.unit_multiplier(default_unit) is not None else (
            accepted[0]["unit"] if accepted else default_unit
        ),
        "source": str(draft.get("source") or "").strip()[:120],
        "facts": accepted,
    }
    return {
        "cleaned_draft": cleaned_draft,
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "rejected": rejected,
        "normalizations": normalizations,
    }


def _run_skill_script(script_name: str, args: list[str], stdin_text: str | None = None) -> dict[str, Any]:
    cmd = [sys.executable, str(SCRIPTS_DIR / script_name), *args]
    proc = subprocess.run(
        cmd,
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )
    parsed = None
    if proc.stdout.strip():
        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError:
            parsed = {"raw_stdout": proc.stdout}
    return {
        "script": script_name,
        "exit_code": proc.returncode,
        "ok": proc.returncode == 0 and bool(parsed and parsed.get("ok")),
        "output": parsed,
        "stderr": proc.stderr.strip() or None,
    }


def run_facts_write(draft: dict[str, Any], data_dir: Path) -> dict[str, Any]:
    return _run_skill_script(
        "facts_write.py",
        ["--input", "-", "--data-dir", str(data_dir)],
        stdin_text=json.dumps(draft, ensure_ascii=False),
    )


def run_verify_statements(company: str, data_dir: Path, period_a: str | None = None, period_b: str | None = None) -> dict[str, Any]:
    args = ["--company", company, "--data-dir", str(data_dir)]
    if period_a:
        args.extend(["--a", period_a])
    if period_b:
        args.extend(["--b", period_b])
    return _run_skill_script("verify_statements.py", args)


def run_render_report(data_dir: Path) -> dict[str, Any]:
    return _run_skill_script("render_report.py", ["--data-dir", str(data_dir)])


def run_check_delivery(data_dir: Path) -> dict[str, Any]:
    return _run_skill_script("check_delivery.py", ["--data-dir", str(data_dir)])
