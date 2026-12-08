"""Gemini integration: explains static-analysis findings. Never invents facts."""
from __future__ import annotations

import json
import os

from pydantic import BaseModel

SYSTEM_PROMPT = """You are a code-review assistant. You receive structured findings from a static
analysis of two versions of a Python file. Base everything ONLY on these findings. Never invent
functions, files or behaviour that is not in the findings.
Rules:
- Callers of DELETED functions that still exist in the updated code are likely broken: rate them high.
- Write the summary in 2-3 plain sentences for a developer. Do not copy or paraphrase these instructions.
- Each risk reason must be specific to that function (what changed, who is affected). Do NOT repeat
  generic disclaimers inside risks.
- State the static-analysis limitation (dynamic calls, getattr, decorators, other files) at most once,
  as the last sentence of the summary.
- Give 3-6 concrete, runnable-sounding regression tests.
Return ONLY JSON:
{"overall_risk":"low|medium|high","summary":"...",
 "risks":[{"function":"...","severity":"low|medium|high","reason":"..."}],
 "suggested_tests":[{"target":"...","scenario":"...","why":"..."}]}"""


def _fallback(msg: str) -> dict:
    return {"overall_risk": None, "summary": "", "risks": [], "suggested_tests": [], "error": msg}


FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest"]


class _Risk(BaseModel):
    function: str
    severity: str
    reason: str


class _Test(BaseModel):
    target: str
    scenario: str
    why: str


class _Assessment(BaseModel):
    overall_risk: str
    summary: str
    risks: list[_Risk]
    suggested_tests: list[_Test]


def _models() -> list[str]:
    first = os.getenv("GEMINI_MODEL")
    return ([first] if first else []) + [m for m in FALLBACK_MODELS if m != first]


def _parse(text: str) -> dict:
    """Parse JSON, tolerating code fences or extra text around it."""
    text = (text or "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b > a:
            return json.loads(text[a:b + 1])
        raise


def assess_impact(findings: dict, api_key: str | None = None) -> dict:
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return _fallback("No Gemini API key set - showing static analysis only.")
    try:
        import time

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=_Assessment,   # forces a valid, complete JSON structure
            max_output_tokens=8192,        # avoid replies being cut off mid-JSON
            temperature=0.2,
        )
        contents = "Static analysis findings:\n" + json.dumps(findings, indent=2)
        last_err = None
        data = None
        used = None
        for model in _models():
            for attempt in range(3):  # retry busy servers / unreadable replies
                try:
                    resp = client.models.generate_content(model=model, contents=contents, config=config)
                    data = _parse(resp.text)
                    if not isinstance(data, dict):
                        raise ValueError("Unexpected response shape")
                    used = model
                    break
                except Exception as e:
                    last_err = e
                    msg = str(e)
                    if any(c in msg for c in ("404", "NOT_FOUND", "400", "401", "403")):
                        break  # wrong model / bad key: try next model
                    time.sleep(2 * (attempt + 1))
            if data is not None:
                break
        if data is None:
            raise last_err or RuntimeError("No response from Gemini")

        data.setdefault("overall_risk", "medium")
        data.setdefault("summary", "")
        data["risks"] = data.get("risks") or []
        data["suggested_tests"] = data.get("suggested_tests") or []
        data["error"] = None
        data["model"] = used
        return data
    except Exception as e:  # network, bad key, bad JSON...
        return _fallback(f"Gemini call failed: {e}")
