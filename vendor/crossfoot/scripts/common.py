"""CrossFoot 公共库：路径 / JSON 信封 / 审计。纯标准库，零网络请求。"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_VALIDATION = 2
EXIT_RUNTIME = 3

DATA_DIR_NAME = "crossfoot"
SKILL_ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = SKILL_ROOT / "assets" / "rules.json"


def resolve_data_dir(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit)
    if os.environ.get("CROSSFOOT_DATA_DIR"):
        return Path(os.environ["CROSSFOOT_DATA_DIR"])
    return Path.cwd() / DATA_DIR_NAME


def ensure_workspace(data_dir: Path) -> dict:
    sub = {"facts": data_dir / "facts", "checks": data_dir / "checks",
           "reports": data_dir / "reports", "log": data_dir / "log"}
    for p in (data_dir, *sub.values()):
        p.mkdir(parents=True, exist_ok=True)
    return {"root": data_dir, **sub}


def emit(ok: bool, data=None, issues=None, exit_code=None, pretty=False) -> None:
    payload = {"ok": ok, "data": data}
    if issues:
        payload["issues"] = issues
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None) + "\n")
    if exit_code is None:
        exit_code = EXIT_OK if ok else EXIT_VALIDATION
    sys.exit(exit_code)


def fail(issues, exit_code: int = EXIT_VALIDATION) -> None:
    emit(ok=False, data=None, issues=issues, exit_code=exit_code)


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def append_audit(data_dir: Path, entry: dict) -> None:
    lg = data_dir / "log"
    lg.mkdir(parents=True, exist_ok=True)
    entry = dict(entry)
    entry["ts"] = __import__("datetime").datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with open(lg / "audit.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_rules() -> dict:
    rules = read_json(RULES_PATH)
    if not rules or "identities" not in rules:
        raise RuntimeError(f"规则库缺失或损坏: {RULES_PATH}")
    return rules


_SAFE = re.compile(r"[^\w\u4e00-\u9fff-]+")


def safe_name(s: str) -> str:
    return _SAFE.sub("_", str(s)).strip("_") or "unnamed"
