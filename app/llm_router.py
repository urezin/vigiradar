"""Route text generation to Gemini first (free tier) and fall back to Claude.

Drop-in for ``anthropic.Anthropic(...)``: ``client().messages.create(model=...,
max_tokens=..., system=..., messages=[...])`` returns an object with
``.content`` (blocks with ``.type == "text"`` and ``.text``), ``.stop_reason``
and ``.usage``, so existing call sites keep working unchanged.

Env:
  GEMINI_API_KEY   enables Gemini (aistudio.google.com/apikey). Unset = Claude only.
  GEMINI_MODEL     default "gemini-flash-latest".
  LLM_PROVIDER     "auto" (default: Gemini, then Claude on error), "gemini"
                   (never fall back to paid Claude), or "anthropic".
  GEMINI_DAILY_BUDGET_USD  daily cap on estimated Gemini spend (default 3);
                   past it calls go to Claude ("auto") or fail ("gemini").
  GEMINI_PRICE_IN / GEMINI_PRICE_OUT  USD per 1M tokens for the estimate
                   (default 0.75 / 3.75, Gemini Flash paid tier, Dec 2026);
                   GEMINI_FREE=1 counts Gemini as $0.
  ANTHROPIC_ADMIN_KEY  optional sk-ant-admin key: exact Claude API spend in
                   usage_report() from Anthropic's cost report.

Every call is counted per day and provider (calls, tokens, estimated USD) in
USAGE_FILE so the morning usage email can report it.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import logging
import os
import threading
from types import SimpleNamespace

import httpx

log = logging.getLogger("llm_router")

# sha256 of the key the morning usage task sends to /usage-status
USAGE_KEY_SHA256 = "a9cd6ba448d2013ed429abf6bd99f3453fcacd44455ca8b273dd0721dc5fc973"

_PRICES = {  # USD per 1M tokens (input, output); estimates for the report only
    "opus": (5.0, 25.0), "sonnet": (3.0, 15.0), "haiku": (1.0, 5.0),
}
_lock = threading.Lock()
_USAGE_FILE = os.getenv("USAGE_FILE") or (
    "data/llm_usage.json" if os.path.isdir("data") else "/tmp/llm_usage.json")


def _today() -> str:
    return _dt.datetime.utcnow().strftime("%Y-%m-%d")


def _load() -> dict:
    try:
        with open(_USAGE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _record(provider: str, model: str, tin: int, tout: int, ok: bool = True) -> None:
    usd = 0.0
    if provider == "gemini" and os.getenv("GEMINI_FREE", "0").lower() not in ("1", "true", "yes"):
        usd = (tin * float(os.getenv("GEMINI_PRICE_IN", "0.75"))
               + tout * float(os.getenv("GEMINI_PRICE_OUT", "3.75"))) / 1e6
    elif provider == "anthropic":
        pin, pout = next((p for k, p in _PRICES.items() if k in (model or "")), _PRICES["sonnet"])
        usd = (tin * pin + tout * pout) / 1e6
    with _lock:
        data = _load()
        day = data.setdefault(_today(), {})
        row = day.setdefault(provider, {"calls": 0, "errors": 0, "in": 0, "out": 0, "usd": 0.0})
        row["calls" if ok else "errors"] += 1
        row["in"] += tin
        row["out"] += tout
        row["usd"] = round(row["usd"] + usd, 6)
        for k in sorted(data)[:-62]:  # keep ~2 months
            data.pop(k, None)
        try:
            os.makedirs(os.path.dirname(_USAGE_FILE) or ".", exist_ok=True)
            with open(_USAGE_FILE, "w") as f:
                json.dump(data, f)
        except Exception:
            pass


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join((b.get("text", "") if isinstance(b, dict) else getattr(b, "text", "")) or ""
                   for b in content or [])


class _Gemini:
    def __init__(self, key: str, model: str):
        self.key, self.model = key, model

    def create(self, *, max_tokens: int = 1024, system=None, messages=(), **_):
        contents = [{"role": "model" if m.get("role") == "assistant" else "user",
                     "parts": [{"text": _text_of(m.get("content"))}]} for m in messages]
        body = {"contents": contents,
                # thinking tokens count against the output budget: leave headroom
                "generationConfig": {"maxOutputTokens": int(max_tokens) * 2 + 2048}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": _text_of(system)}]}
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.key}, json=body, timeout=180)
        r.raise_for_status()
        data = r.json()
        cand = (data.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", [])
                       if not p.get("thought"))
        if not text.strip():
            raise RuntimeError(f"empty Gemini reply ({cand.get('finishReason')})")
        um = data.get("usageMetadata") or {}
        tin = um.get("promptTokenCount", 0)
        tout = um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0)  # thinking is billed
        _record("gemini", self.model, tin, tout)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            stop_reason="max_tokens" if cand.get("finishReason") == "MAX_TOKENS" else "end_turn",
            usage=SimpleNamespace(input_tokens=tin, output_tokens=tout),
            model=self.model, provider="gemini")


class _Messages:
    def __init__(self, router: "Router"):
        self.r = router

    def create(self, **kw):
        prov = os.getenv("LLM_PROVIDER", "auto").lower()
        gkey = os.getenv("GEMINI_API_KEY", "")
        budget = float(os.getenv("GEMINI_DAILY_BUDGET_USD", "3"))
        spent = _load().get(_today(), {}).get("gemini", {}).get("usd", 0.0)
        if gkey and prov in ("auto", "gemini") and spent >= budget:
            log.warning("Gemini daily budget $%.2f reached", budget)
            if prov == "gemini":
                raise RuntimeError("Gemini daily budget reached")
        elif gkey and prov in ("auto", "gemini"):
            try:
                return _Gemini(gkey, os.getenv("GEMINI_MODEL", "gemini-flash-latest")).create(**kw)
            except Exception as exc:
                _record("gemini", "", 0, 0, ok=False)
                if prov == "gemini":
                    raise
                log.warning("Gemini failed (%s); falling back to Claude", exc)
        import anthropic
        msg = anthropic.Anthropic(api_key=self.r.api_key).messages.create(**kw)
        u = getattr(msg, "usage", None)
        _record("anthropic", kw.get("model", ""), getattr(u, "input_tokens", 0) or 0,
                getattr(u, "output_tokens", 0) or 0)
        return msg


class Router:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key if api_key is not None else os.getenv("ANTHROPIC_API_KEY", "")
        self.messages = _Messages(self)


def client(api_key: str | None = None) -> Router:
    return Router(api_key)


def key_ok(key: str | None) -> bool:
    return bool(key) and hashlib.sha256(key.encode()).hexdigest() == USAGE_KEY_SHA256


def _anthropic_cost(start: str, end: str) -> float | None:
    admin = os.getenv("ANTHROPIC_ADMIN_KEY", "")
    if not admin:
        return None
    total, page = 0.0, None
    try:
        for _ in range(10):
            params = {"starting_at": start, "ending_at": end, "bucket_width": "1d", "limit": 31}
            if page:
                params["page"] = page
            r = httpx.get("https://api.anthropic.com/v1/organizations/cost_report", params=params,
                          headers={"x-api-key": admin, "anthropic-version": "2023-06-01"}, timeout=30)
            r.raise_for_status()
            d = r.json()
            for b in d.get("data", []):
                for res in b.get("results", []):
                    total += float(res.get("amount", 0)) / 100.0  # amounts are in cents
            if not d.get("has_more"):
                break
            page = d.get("next_page")
        return round(total, 2)
    except Exception as exc:
        log.warning("cost report failed: %s", exc)
        return None


def usage_report() -> dict:
    data = _load()
    now = _dt.datetime.utcnow()
    today, yday = _today(), (now - _dt.timedelta(days=1)).strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")

    def agg(days):
        out = {}
        for d in days:
            for prov, row in data.get(d, {}).items():
                o = out.setdefault(prov, {"calls": 0, "errors": 0, "in": 0, "out": 0, "usd": 0.0})
                for k in o:
                    o[k] = round(o[k] + row.get(k, 0), 6)
        return out

    month_start = now.strftime("%Y-%m-01T00:00:00Z")
    tomorrow = (now + _dt.timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
    return {
        "gemini_enabled": bool(os.getenv("GEMINI_API_KEY")),
        "provider_mode": os.getenv("LLM_PROVIDER", "auto"),
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-flash-latest"),
        "gemini_daily_budget_usd": float(os.getenv("GEMINI_DAILY_BUDGET_USD", "3")),
        "counted_since": min(data) if data else None,
        "yesterday": agg([yday]), "today": agg([today]),
        "month_to_date": agg([d for d in data if d.startswith(month)]),
        "anthropic_billed_usd": {
            "month_to_date": _anthropic_cost(month_start, tomorrow),
            "yesterday": _anthropic_cost(f"{yday}T00:00:00Z", f"{today}T00:00:00Z"),
            "source": "Anthropic cost report" if os.getenv("ANTHROPIC_ADMIN_KEY") else
                      "not configured (set ANTHROPIC_ADMIN_KEY); see estimates instead",
        },
    }
