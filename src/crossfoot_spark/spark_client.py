"""Local llama.cpp OpenAI-compatible HTTP client for Spark-X2.6-4B."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class SparkResponse:
    ok: bool
    raw_content: str
    reasoning_content: str
    parsed_json: dict[str, Any] | None
    parse_error: str | None
    elapsed_sec: float
    prompt_tokens: int
    completion_tokens: int
    tokens_per_sec: float
    finish_reason: str
    model_name: str
    request_params: dict[str, Any]


def extract_json_object(text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Extract a JSON object from model output, tolerating fenced code blocks or minor leading prose."""
    if not text or not text.strip():
        return None, "empty_response"
    s = text.strip()
    # Strip <think>...</think> if inline
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.DOTALL).strip()
    # Check markdown fenced block
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, flags=re.DOTALL)
    if m:
        candidate = m.group(1).strip()
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj, None
        except json.JSONDecodeError as e:
            return None, f"fenced_json_decode_error: {e}"

    # Direct parse
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj, None
    except json.JSONDecodeError:
        pass

    # Balanced brace scan from first '{'
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = s[start : end + 1]
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj, None
        except json.JSONDecodeError as e:
            return None, f"brace_slice_json_decode_error: {e}"
    return None, "no_json_object_found"


class LocalSparkClient:
    """Zero-dependency stdlib client calling local llama-server (Spark-X2.6-4B)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8088",
        model: str = "Spark-X2.6-4B-Q4_K_M",
        timeout_sec: int = 240,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_sec = timeout_sec

    def health(self) -> dict[str, Any]:
        req = urllib.request.Request(f"{self.base_url}/health", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def chat_json(
        self,
        messages: list[dict[str, str]],
        thinking: str = "off",
        temperature: float = 0.0,
        max_tokens: int = 3072,
        seed: int = 42,
    ) -> SparkResponse:
        """Call local Spark-X2.6-4B via llama-server OpenAI chat completions endpoint.

        thinking:
          - "off": enable_thinking=False, reasoning_budget=0
          - "low": enable_thinking=True, reasoning_budget=1024
          - "high": enable_thinking=True, reasoning_budget=2048
        """
        enable_thinking = thinking != "off"
        budget_map = {"off": 0, "low": 1024, "high": 2048}
        reasoning_budget = budget_map.get(thinking, 0)

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "top_p": 1.0 if temperature == 0.0 else 0.95,
            "max_tokens": max_tokens,
            "seed": seed,
            "chat_template_kwargs": {"enable_thinking": enable_thinking},
        }
        if not enable_thinking:
            payload["reasoning_budget"] = 0
        else:
            payload["reasoning_budget"] = reasoning_budget

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            elapsed = time.perf_counter() - t0
            return SparkResponse(
                ok=False,
                raw_content="",
                reasoning_content="",
                parsed_json=None,
                parse_error=f"http_{e.code}: {err_body[:400]}",
                elapsed_sec=round(elapsed, 3),
                prompt_tokens=0,
                completion_tokens=0,
                tokens_per_sec=0.0,
                finish_reason="error",
                model_name=self.model,
                request_params={"thinking": thinking, "temperature": temperature, "max_tokens": max_tokens},
            )
        elapsed = time.perf_counter() - t0

        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = str(msg.get("content") or "")
        reasoning = str(msg.get("reasoning_content") or "")
        finish_reason = str(choice.get("finish_reason") or "unknown")
        usage = data.get("usage") or {}
        p_tok = int(usage.get("prompt_tokens") or 0)
        c_tok = int(usage.get("completion_tokens") or 0)
        timings = data.get("timings") or {}
        tps = float(timings.get("predicted_per_second") or (c_tok / elapsed if elapsed > 0 else 0.0))

        parsed, err = extract_json_object(content)
        return SparkResponse(
            ok=parsed is not None,
            raw_content=content,
            reasoning_content=reasoning,
            parsed_json=parsed,
            parse_error=err,
            elapsed_sec=round(elapsed, 3),
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            tokens_per_sec=round(tps, 2),
            finish_reason=finish_reason,
            model_name=str(data.get("model") or self.model),
            request_params={
                "thinking": thinking,
                "enable_thinking": enable_thinking,
                "reasoning_budget": reasoning_budget,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "seed": seed,
            },
        )
