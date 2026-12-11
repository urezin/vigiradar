"""Core10 Health AI: one small JSON endpoint behind the free health apps.

POST /api/health-ai  {"app": "core10"|"water"|"fasting"|"hub", "q": "...", "lang": "en", "ctx": {...}}

* Gemini only (never falls back to Claude), on a cheap model with a short answer, so cost stays tiny.
* Guard rails: per-IP daily limit, global daily cap, the shared Gemini daily budget, a cache for
  repeated questions, and fixed replies for crisis words. On any problem it returns 503 and the
  apps use their offline suggestions instead.
* The model may only pick from known sessions and plans; anything else is dropped.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import logging
import os
import re
import threading

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import llm_router

log = logging.getLogger("vigiradar.health_ai")
router = APIRouter()

SESSIONS = {
    "period": "Period comfort", "back": "Lower back relief", "pfloor": "Pelvic floor & deep core",
    "sleep": "Sleep wind-down", "desk": "Desk break", "run": "Runners: hips & hamstrings",
    "fifty": "Strong & steady 50+", "morning": "Morning wake-up", "neck": "Neck & shoulders",
    "meno": "Menopause: strong & calm", "hips": "Tight hips after sitting",
    "knee": "Knee-friendly strength", "stress": "Stress reset",
}
AREAS = {"core", "glutes", "back", "full", "recovery"}
PLANS = {"12:12", "14:10", "16:8", "18:6", "5:2"}
APPS = {"core10", "water", "fasting"}
LANGS = {"en": "English", "el": "Greek", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian", "pt": "Portuguese"}

PER_IP = int(os.getenv("HEALTH_AI_PER_IP", "30"))
DAILY_CAP = int(os.getenv("HEALTH_AI_DAILY_CAP", "4000"))
MODEL = os.getenv("HEALTH_AI_MODEL", "gemini-flash-lite-latest")

_lock = threading.Lock()
_state = {"day": "", "ips": {}, "total": 0}
_cache: dict[str, dict] = {}

_CRISIS = re.compile(r"suicid|kill myself|end my life|self[- ]?harm|αυτοκτον|να πεθάνω|suicidio|me quiero morir|"
                     r"suicide|me tuer|selbstmord|umbringen|suicidi|me matar", re.I)
_ED = re.compile(r"anorex|bulimi|purg|starv|ανορεξ|βουλιμ|anorexi|boulimi|magersucht|anoressi", re.I)

SYSTEM = """You are the friendly coach inside Core10 Health, free wellbeing apps (Pilates, water tracker, fasting timer).
Give short, warm, practical general wellness guidance. You are not a doctor: never diagnose, never name
medicines or doses, never promise to treat a condition. If the message mentions severe or unusual pain,
chest pain, fainting, pregnancy complications, injury, numbness or anything urgent, say kindly to see a doctor.
Never encourage extreme diets, fasting longer than 24 hours, or exercise through pain. Fasting is not suitable
for anyone under 18, pregnant or breastfeeding, with diabetes on medication, or with a history of eating disorders:
if any of these apply, do not suggest a fasting plan and suggest talking to a doctor.
Reply ONLY with one JSON object, no markdown, in this shape:
{"reply": "<1-3 short sentences in LANGUAGE>", "app": "core10"|"water"|"fasting"|null,
 "session": "<one of SESSIONS or null>", "areas": ["<zero or more of AREAS>"], "minutes": <5-30 or null>,
 "ml": <daily water goal in ml or null>, "plan": "<one of PLANS or null>"}
SESSIONS: %s
AREAS: core, glutes, back, full, recovery
PLANS: 12:12, 14:10, 16:8, 18:6, 5:2
Pick the session that best fits; use areas+minutes only if no session fits. For water questions give ml only
when weight is known (about 30-35 ml per kg, more with heat or exercise, max 4000)."""


class Ask(BaseModel):
    app: str = "core10"
    q: str
    lang: str = "en"
    ctx: dict | None = None


def _ip(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (req.client.host if req.client else "?"))[:64]


def _allow(ip: str) -> bool:
    today = _dt.date.today().isoformat()
    with _lock:
        if _state["day"] != today:
            _state.update(day=today, ips={}, total=0)
            _cache.clear()
        if _state["total"] >= DAILY_CAP or _state["ips"].get(ip, 0) >= PER_IP:
            return False
        _state["ips"][ip] = _state["ips"].get(ip, 0) + 1
        _state["total"] += 1
        return True


def _budget_ok() -> bool:
    try:
        spent = llm_router._load().get(llm_router._today(), {}).get("gemini", {}).get("usd", 0.0)
        return spent < float(os.getenv("GEMINI_DAILY_BUDGET_USD", "3"))
    except Exception:
        return True


def _clean(raw: dict, app: str) -> dict:
    out = {"reply": str(raw.get("reply") or "")[:600].strip(), "source": "ai"}
    a = raw.get("app")
    out["app"] = a if a in APPS else (app if app in APPS else None)
    s = raw.get("session")
    out["session"] = s if s in SESSIONS else None
    out["areas"] = [x for x in (raw.get("areas") or []) if x in AREAS][:3] if isinstance(raw.get("areas"), list) else []
    try:
        m = int(raw.get("minutes")) if raw.get("minutes") is not None else None
        out["minutes"] = max(5, min(30, m)) if m else None
    except (TypeError, ValueError):
        out["minutes"] = None
    try:
        ml = int(raw.get("ml")) if raw.get("ml") is not None else None
        out["ml"] = max(1000, min(4000, ml)) if ml else None
    except (TypeError, ValueError):
        out["ml"] = None
    p = raw.get("plan")
    out["plan"] = p if p in PLANS else None
    return out


def _parse(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
    i, j = t.find("{"), t.rfind("}")
    return json.loads(t[i:j + 1]) if i >= 0 and j > i else {}


@router.post("/api/health-ai")
def health_ai(body: Ask, request: Request):
    q = (body.q or "").strip()[:400]
    if len(q) < 2:
        raise HTTPException(400, "empty question")
    app = body.app if body.app in APPS | {"hub"} else "core10"
    lang = body.lang if body.lang in LANGS else "en"
    if _CRISIS.search(q):
        return {"reply": "", "crisis": True, "source": "rule"}
    if _ED.search(q) and app in ("fasting", "hub"):
        return {"reply": "", "care": True, "source": "rule"}
    key = os.getenv("GEMINI_API_KEY", "")
    if not key or not _budget_ok():
        raise HTTPException(503, "AI unavailable")
    ck = hashlib.sha1(f"{app}|{lang}|{q.lower()}|{json.dumps(body.ctx or {}, sort_keys=True)[:200]}".encode()).hexdigest()
    if ck in _cache:
        return _cache[ck]
    if not _allow(_ip(request)):
        raise HTTPException(429, "daily limit reached")
    ctx = json.dumps(body.ctx or {}, ensure_ascii=False)[:400]
    sys = SYSTEM.replace("LANGUAGE", LANGS[lang]) % ", ".join(SESSIONS)
    msg = f"App: {app}\nContext: {ctx}\nUser: {q}"
    try:
        r = llm_router._Gemini(key, MODEL).create(max_tokens=300, system=sys, messages=[{"role": "user", "content": msg}])
        data = _clean(_parse(r.content[0].text), app)
    except Exception as exc:
        log.warning("health-ai failed: %s", exc)
        raise HTTPException(503, "AI unavailable")
    if not data["reply"]:
        raise HTTPException(503, "AI unavailable")
    if len(_cache) >= 500:          # keep the answer cache small on the 512 MB instance
        _cache.clear()
    _cache[ck] = data
    return data
