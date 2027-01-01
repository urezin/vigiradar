"""
VigiEye — EU pharmacovigilance & regulatory monitoring.

MVP surface: serves the marketing landing page and the monitoring workspace,
captures early-access leads, exposes the updates feed as JSON, and provides a
Stripe checkout stub that activates automatically once billing keys are set.

Run:  uvicorn app.main:app --reload   →   http://127.0.0.1:8000
"""
import logging
import os

from fastapi import FastAPI, Request, Header, HTTPException, Cookie
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .data import COUNTRIES, SUBJECTS
from . import (store, ingest as ingest_mod, digest as digest_mod, emailer,
               prices as prices_mod, auth as auth_mod, billing as billing_mod,
               compliance as compliance_mod, medmonitor as medmonitor_mod,
               litmonitor as litmonitor_mod, catalysts as catalysts_mod,
               portal_pages as portal_mod, news_pages as news_pages_mod)

log = logging.getLogger("vigiradar")

app = FastAPI(title="VigiEye", version="0.1.0")


@app.middleware("http")
async def core10health_host(request: Request, call_next):
    """core10health.com is the Core10 Health brand: it shows only the health apps, never VigiEye pages."""
    host = request.headers.get("host", "").split(":")[0].lower()
    if host.endswith("core10health.com"):
        path = request.url.path
        if path == "/":
            from .health_tools import index as _hub
            return _hub(request)
        if not (path.startswith("/health-tools") or path.startswith("/api/health-ai") or path in ("/ads.txt", "/robots.txt", "/favicon.ico")):
            return RedirectResponse("/", status_code=301)
    return await call_next(request)


@app.get("/usage-status", include_in_schema=False)
def usage_status(key: str = ""):
    """AI usage and spend for the morning report (key-protected, aggregate numbers only)."""
    from . import llm_router
    if not llm_router.key_ok(key):
        raise HTTPException(status_code=404)
    return llm_router.usage_report()
from .adsense import AdSenseMiddleware
# Google AdSense on public pages only (never inside the workspace, admin or APIs); serves /ads.txt
app.add_middleware(AdSenseMiddleware, exclude=("/app", "/hub", "/compliance", "/medical-monitoring", "/medical-literature",
                                               "/admin", "/auth", "/billing", "/api", "/account"))
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_BASE = os.path.dirname(__file__)
_STATIC = os.path.join(_BASE, "static")
app.mount("/static", StaticFiles(directory=_STATIC), name="static")

# Add-on modules (sellable, entitlement-gated).
app.include_router(compliance_mod.router)
app.include_router(medmonitor_mod.router)
app.include_router(litmonitor_mod.router)
# Public portal (home, PDUFA, approvals, safety, drugs, companies, insights, ticker)
# and the EU catalyst calendar + radar. "/" is the portal; the module hub is /hub.
app.include_router(news_pages_mod.router)
from . import evidence as evidence_mod
app.include_router(evidence_mod.router)   # source checks, excluded items, change history, evidence pack
from . import frameworks as frameworks_mod
app.include_router(frameworks_mod.router)   # countries, market access, compliance frameworks, legislation
from . import cp_email as cp_email_mod
app.include_router(cp_email_mod.router)
from . import cp_market as cp_market_mod
app.include_router(cp_market_mod.router)
from . import indexnow as indexnow_mod
app.include_router(indexnow_mod.router)
app.include_router(portal_mod.router)
app.include_router(catalysts_mod.router)
from . import health_tools as health_tools_mod
app.include_router(health_tools_mod.router)   # free ad-funded health tools at /health-tools
from . import health_ai as health_ai_mod
app.include_router(health_ai_mod.router)   # Core10 Health AI coach (Gemini only, capped)
from . import legal as legal_mod
from . import gate as gate_mod
app.include_router(gate_mod.router)   # reader paywall ($4.99/month, accounts live on VigiEye)
from . import reader_auth as reader_auth_mod
app.include_router(reader_auth_mod.router)   # reader username/password + Google sign-in (VigiEye and CompePharma)
from . import stats_email as stats_email_mod
app.include_router(stats_email_mod.router)   # daily subscriber statistics email (all four sites)
app.include_router(legal_mod.make_router(
    {"name": "VigiEye", "domain": "vigi-eye.com",
     "what": "VigiEye is a daily news service on EU and US pharmaceutical regulation: approvals, pharmacovigilance and PRAC "
             "safety signals, quality and GMP, clinical-trials rules, market access, guidelines and the PDUFA calendar.",
     "audience": "regulatory affairs, pharmacovigilance, quality, clinical and market-access professionals",
     "sister": ("CompePharma", "https://compepharma.com/"), "sister_scope": "business of pharma: deals, financing, launches and earnings",
     "accounts": True, "payments": True},
    lambda t, d, p, b: portal_mod._page(t, d, p, b)))

from starlette.exceptions import HTTPException as _StarletteHTTPException


@app.exception_handler(_StarletteHTTPException)
async def _html_404(request: Request, exc: _StarletteHTTPException):
    """Friendly HTML 404 for public pages; JSON stays JSON for /api, /admin, /auth, /billing."""
    p = request.url.path
    if exc.status_code == 404 and not p.startswith(("/api", "/admin", "/auth", "/billing")) \
            and "text/html" in (request.headers.get("accept") or "text/html"):
        page = catalysts_mod._page("Page not found | VigiEye", "Page not found", settings.app_base_url,
                                   '<main class="wrap article"><h1>Page not found</h1><p>Try the '
                                   '<a href="/">portal</a>, <a href="/drugs">drug search</a> or the '
                                   '<a href="/pdufa">PDUFA calendar</a>.</p></main>')
        page.status_code = 404
        return page
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


# in-memory lead store for the MVP (swap for a DB when persistence is needed)
_LEADS: list[dict] = []


class LeadIn(BaseModel):
    email: str
    source: str = "landing"


class CheckoutIn(BaseModel):
    sku: str
    email: str | None = None


_BRAND = os.path.join(_STATIC, "brand")
_ICON_FILES = {
    "/favicon.ico": ("favicon.ico", "image/x-icon"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/apple-touch-icon-precomposed.png": ("apple-touch-icon.png", "image/png"),
    "/site.webmanifest": ("site.webmanifest", "application/manifest+json"),
}


def _icon_route(fname: str, mtype: str):
    def _serve():
        return FileResponse(os.path.join(_BRAND, fname), media_type=mtype,
                            headers={"Cache-Control": "public, max-age=604800"})
    return _serve


for _path, (_fname, _mtype) in _ICON_FILES.items():
    app.add_api_route(_path, _icon_route(_fname, _mtype), methods=["GET", "HEAD"], include_in_schema=False)


@app.get("/hub", include_in_schema=False)
def hub_page():
    return FileResponse(os.path.join(_STATIC, "hub.html"))


@app.get("/enterprise", include_in_schema=False)
def enterprise_alias():
    # One URL for the landing page, so Google doesn't index /enterprise as a duplicate of /welcome.
    return RedirectResponse("/welcome", status_code=301)


@app.get("/welcome", include_in_schema=False)
def marketing_landing():
    # The original marketing landing (incl. pricing) is kept here.
    return FileResponse(os.path.join(_STATIC, "landing.html"))


def _plan_ok(session: str | None) -> bool:
    """True only for a registered account on an active or trialing paid plan.
    The 14-day trial requires a card at Stripe Checkout, so this gates the whole
    product behind registration + credit card — no free self-serve access."""
    user = _current_user(session)
    return bool(user) and (user.get("plan") or "") not in ("", "free") and \
        (user.get("plan_status") or "") in ("active", "trialing")


def _gated(session, filename):
    if not _plan_ok(session):
        return RedirectResponse("/welcome#pricing", status_code=302)
    return FileResponse(os.path.join(_STATIC, filename))


@app.get("/app", include_in_schema=False)
def workspace(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    return _gated(session, "app.html")


@app.get("/app/monitoring-record.csv", include_in_schema=False)
def monitoring_record_csv(start: str = "", end: str = "", country: str = "", subject: str = "",
                          impact: str = "",
                          session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    """A dated record of every item VigiEye captured in the subscriber's scope and period:
    capture time (UTC), the source's own date, authority, subject, impact and the official
    link. Customers keep it as evidence of their regulatory-surveillance activity."""
    import csv
    import io
    from datetime import date as _date, datetime as _dt, timedelta as _td, timezone as _tz
    from fastapi.responses import Response as _Resp

    if not _plan_ok(session):
        raise HTTPException(status_code=403, detail="The monitoring record is available on paid plans.")
    user = _current_user(session) or {}
    today = _dt.now(_tz.utc).date()
    try:
        d_end = _date.fromisoformat(end) if end else today
        d_start = _date.fromisoformat(start) if start else d_end - _td(days=29)
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must be YYYY-MM-DD.")
    if d_start > d_end:
        raise HTTPException(status_code=400, detail="The start date is after the end date.")
    if (d_end - d_start).days > 366:
        raise HTTPException(status_code=400, detail="Export at most 12 months at a time.")
    store.init()
    rows = store.monitoring_record(d_start.isoformat(), d_end.isoformat(),
                                   country or None, subject or None, impact or None)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["VigiEye monitoring record"])
    w.writerow(["Account", user.get("email", "")])
    w.writerow(["Period (capture date, UTC)", f"{d_start.isoformat()} to {d_end.isoformat()}"])
    w.writerow(["Scope", f"country={country or 'all'}; subject={subject or 'all'}; impact={impact or 'all'}"])
    w.writerow(["Exported (UTC)", _dt.now(_tz.utc).replace(microsecond=0).isoformat()])
    w.writerow(["Items", len(rows)])
    if len(rows) >= 20000:
        w.writerow(["Warning", "Row limit reached: this export is NOT complete. Choose a shorter period."])
    w.writerow(["Note", "Each item links to its official source, which remains the authority. AI summaries can contain errors."])
    w.writerow([])
    w.writerow(["Record ID", "Captured by VigiEye (UTC)", "Source date", "Country", "Authority", "Subject",
                "Impact", "Title", "Summary", "Summary type", "Official source"])
    for r in rows:
        w.writerow([r["id"], (r.get("ingested_at") or "")[:19].replace("T", " "), r.get("date") or "",
                    r.get("country") or "", r.get("authority") or "", r.get("subject") or "",
                    r.get("impact") or "", r.get("title") or "", r.get("summary") or "",
                    evidence_mod.summary_type(r.get("mode")), r.get("source_url") or ""])
    fname = f"vigieye-monitoring-record_{d_start.isoformat()}_{d_end.isoformat()}.csv"
    return _Resp("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                 headers={"Content-Disposition": f'attachment; filename="{fname}"',
                          "Cache-Control": "no-store"})


@app.get("/compliance", include_in_schema=False)
def compliance_page(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    return _gated(session, "compliance.html")


@app.get("/medical-monitoring", include_in_schema=False)
def medical_monitoring_page(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    return _gated(session, "medical.html")


@app.get("/medical-literature", include_in_schema=False)
def medical_literature_page(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    return _gated(session, "literature.html")


@app.get("/health")
def health():
    out = {"status": "ok", "version": (os.getenv("RENDER_GIT_COMMIT") or "")[:7], "billing_enabled": settings.billing_enabled,
           "ai_enabled": bool(settings.anthropic_api_key), "email_enabled": settings.email_enabled}
    try:
        from . import scheduler, portal_pages
        out["schedule"] = {"news_last_started": scheduler._get("news").get("started"),
                           "daily_done_for": scheduler._get("daily").get("done_for"),
                           "daily_started": scheduler._get("daily").get("started"),
                           "running": portal_pages._JOB.get("running"), "step": portal_pages._JOB.get("step"),
                           "loop": scheduler._STARTED.get("loop")}
    except Exception as e:
        out["schedule"] = {"error": str(e)[:80]}
    return out


@app.get("/api/meta")
def meta():
    return {"countries": COUNTRIES, "subjects": SUBJECTS}


def _current_updates(country=None, subject=None, impact=None) -> tuple[list[dict], str]:
    """Stored rows with status "live"; no rows with "empty" or "unavailable" otherwise.
    Never substitutes example content: users rely on this feed as evidence."""
    try:
        store.init()
        if store.count() > 0:
            return store.query(country=country, subject=subject, impact=impact), "live"
        return [], "empty"
    except Exception:
        return [], "unavailable"


@app.get("/api/updates")
def updates(country: str | None = None, subject: str | None = None, impact: str | None = None):
    rows, src = _current_updates(country, subject, impact)
    return {"count": len(rows), "updates": rows, "source": src}


@app.post("/admin/ingest")
def admin_ingest(per_source: int = 15, x_admin_token: str = Header(default="")):
    """Trigger an ingestion pass. Protected by ADMIN_TOKEN (set on Render)."""
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    return ingest_mod.run_ingest(per_source=per_source)


@app.post("/admin/prices/ingest")
def admin_prices_ingest(x_admin_token: str = Header(default="")):
    """Full-refresh the national price/reimbursement datasets. Token-protected."""
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    store.init()
    stats = {"sources": 0, "by_country": {}, "errors": [], "total": 0}
    for src in prices_mod.PRICE_SOURCES:
        stats["sources"] += 1
        try:
            rows = src.fetch()
            n = store.prices_replace_country(src.country, rows)
            stats["by_country"][src.country] = n
            stats["total"] += n
        except Exception as e:
            stats["errors"].append({"source": src.id, "error": str(e)})
    stats["total_in_store"] = store.prices_count()
    return stats


@app.get("/api/prices")
def api_prices(country: str | None = None, search: str | None = None, limit: int = 200):
    """Filterable price/reimbursement rows. Returns [] until an ingest has run."""
    try:
        store.init()
        rows = store.prices_query(country=country, search=search, limit=min(limit, 500))
        return {"count": len(rows), "total": store.prices_count(country),
                "countries": store.prices_countries(), "prices": rows}
    except Exception as e:
        return {"count": 0, "total": 0, "countries": [], "prices": [], "error": str(e)}


@app.get("/admin/probe")
def admin_probe(url: str, x_admin_token: str = Header(default="")):
    """Dev aid: fetch a candidate price-source URL from Render (which has open
    egress) and return its head, so the parser can be written against the real
    file structure. Token-protected; https-only; temporary."""
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    if not url.startswith("https://"):
        return {"error": "https only"}
    import httpx
    ua = {"User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 VigiEye/0.1")}
    try:
        with httpx.Client(timeout=60, headers=ua, follow_redirects=True) as c:
            r = c.get(url)
        body = r.content[:4000]
        try:
            head = body.decode("utf-8")
        except UnicodeDecodeError:
            head = body.decode("latin-1", "replace")
        return {"status": r.status_code, "content_type": r.headers.get("content-type", ""),
                "final_url": str(r.url), "length": len(r.content), "head": head}
    except Exception as e:
        return {"error": str(e)}


@app.get("/admin/probe_table")
def admin_probe_table(url: str, kind: str = "", sheet: int = 0, rows: int = 15,
                      x_admin_token: str = Header(default="")):
    """Dev aid: download a candidate xlsx/xls/pdf/html price file from Render and
    return its structure (sheet names + first rows, or PDF text/tables) so a
    parser can be written against the real layout. Token-protected; temporary."""
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    import io
    import httpx
    ua = {"User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 VigiEye/0.1")}
    try:
        with httpx.Client(timeout=120, headers=ua, follow_redirects=True) as c:
            r = c.get(url)
        content = r.content
        ct = r.headers.get("content-type", "")
        k = (kind or "").lower()
        if not k:
            low = str(r.url).lower()
            if low.endswith(".xlsx") or "openxml" in ct:
                k = "xlsx"
            elif low.endswith(".xls") or "ms-excel" in ct:
                k = "xls"
            elif low.endswith(".pdf") or "pdf" in ct:
                k = "pdf"
            elif content[:2] == b"PK":
                k = "xlsx"
            elif content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
                k = "xls"
            elif content[:4] == b"%PDF":
                k = "pdf"
            else:
                k = "html"
        # real-BIFF .xls (magic D0CF) can't be read without xlrd; many gov ".xls"
        # are actually HTML tables, so treat those as html.
        if k == "xls" and content[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            k = "html"
        out = {"status": r.status_code, "content_type": ct, "final_url": str(r.url),
               "length": len(content), "kind": k}
        if k == "xlsx":
            grid = prices_mod.read_xlsx(content, sheet, rows)
            out["preview"] = [[c[:45] for c in row] for row in grid]
        elif k == "xls":
            out["note"] = "binary BIFF .xls — needs conversion; no reader installed"
            out["head"] = content[:64].hex()
        elif k == "pdf":
            out["note"] = "pdf — table extraction disabled (no pdf lib installed)"
            out["pages_hint"] = content.count(b"/Type/Page")
        else:  # html or unknown text — surface tables via BeautifulSoup
            from bs4 import BeautifulSoup
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = content.decode("latin-1", "replace")
            soup = BeautifulSoup(text, "html.parser")
            tables = soup.find_all("table")
            out["tables"] = len(tables)
            if tables:
                trs = tables[0].find_all("tr")[:rows]
                out["preview"] = [[" ".join(td.get_text(" ", strip=True).split())[:45]
                                   for td in tr.find_all(["td", "th"])] for tr in trs]
            else:
                out["head"] = text[:3500]
        return out
    except Exception as e:
        return {"error": str(e), "type": type(e).__name__}


@app.get("/digest/preview", response_class=HTMLResponse)
def digest_preview(country: str | None = None, subject: str | None = None):
    """Render the weekly digest email from the current feed (live or sample)."""
    rows, _ = _current_updates(country, subject, None)
    scope = f"{country or 'EU'} · {subject or 'all subjects'}"
    return HTMLResponse(digest_mod.render_html(rows, scope_label=scope,
                                               app_url=settings.app_base_url))


@app.post("/admin/digest/send")
def admin_digest_send(to: str, country: str | None = None, subject: str | None = None,
                      x_admin_token: str = Header(default="")):
    """Send the digest to one address. Protected by ADMIN_TOKEN."""
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    rows, src = _current_updates(country, subject, None)
    if src != "live":
        raise HTTPException(status_code=503, detail=f"Digest not sent: the feed is {src}.")
    html = digest_mod.render_html(rows, scope_label=f"{country or 'EU'} · {subject or 'all subjects'}",
                                  app_url=settings.app_base_url)
    result = emailer.send(to, "Your VigiEye digest — this week", html)
    return {"sent_to": to, "items": len(rows), "high_impact": len(digest_mod.high_impact(rows)),
            "data_source": src, "email": result}


@app.post("/leads")
def capture_lead(body: LeadIn):
    if not any(l["email"] == body.email for l in _LEADS):
        _LEADS.append({"email": body.email, "source": body.source})
        log.info("[lead] %s (%s)", body.email, body.source)
    # Persist too, so early-access leads survive redeploys (was memory-only).
    try:
        store.init()
        store.subscriber_add(body.email, body.source or "landing")
    except Exception as e:
        log.warning("[lead] persist failed: %s", e)
    return {"status": "ok", "email": body.email}


# --- accounts / SSO ---------------------------------------------------------

def _current_user(session: str | None) -> dict | None:
    data = auth_mod.read_session(session)
    if not data:
        return None
    try:
        store.init()
        user = store.user_get(data["uid"])
    except Exception:
        user = None
    # fall back to the cookie claims if the DB is briefly unavailable
    return user or {"id": data["uid"], "email": data.get("email", ""),
                    "name": data.get("name", ""), "plan": "", "plan_status": ""}


@app.get("/auth/providers")
def auth_providers():
    return {"email": True, "google": settings.google_enabled,
            "microsoft": settings.microsoft_enabled, "apple": settings.apple_enabled,
            "auth_enabled": True}


class RegisterIn(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


def _set_session_cookie(resp, user: dict) -> None:
    base = settings.app_base_url.rstrip("/")
    resp.set_cookie(auth_mod.COOKIE_NAME, auth_mod.make_session(user),
                    max_age=settings.session_ttl_days * 86400, httponly=True,
                    secure=base.startswith("https"), samesite="lax")


@app.post("/auth/register")
def auth_register(body: RegisterIn):
    email = (body.email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return JSONResponse({"error": "Enter a valid email address."}, status_code=400)
    if len(body.password or "") < 8:
        return JSONResponse({"error": "Password must be at least 8 characters."}, status_code=400)
    try:
        store.init()
        if store.user_by_email(email):
            return JSONResponse(
                {"error": "An account with this email already exists — sign in instead."},
                status_code=409)
        salt, ph = auth_mod.hash_password(body.password)
        name = (body.name or "").strip() or email.split("@")[0]
        user = store.user_create_email(email, name, ph, salt)
    except Exception as e:
        log.warning("[auth] register failed: %s", e)
        return JSONResponse({"error": "Could not create the account right now."}, status_code=500)
    resp = JSONResponse({"ok": True})
    _set_session_cookie(resp, user)
    return resp


@app.post("/auth/login")
def auth_login_email(body: LoginIn):
    email = (body.email or "").strip().lower()
    try:
        store.init()
        user = store.user_by_email(email)
    except Exception:
        user = None
    if not user or not user.get("password_hash"):
        return JSONResponse(
            {"error": "No password account with that email. Try Google or Microsoft sign-in."},
            status_code=401)
    if not auth_mod.verify_password(body.password or "", user.get("password_salt", ""),
                                    user.get("password_hash", "")):
        return JSONResponse({"error": "Incorrect email or password."}, status_code=401)
    resp = JSONResponse({"ok": True})
    _set_session_cookie(resp, user)
    return resp


@app.get("/api/me")
def api_me(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    user = _current_user(session)
    if not user:
        return {"authenticated": False}
    return {"authenticated": True, "user": {
        "email": user.get("email", ""), "name": user.get("name", ""),
        "plan": user.get("plan", ""), "plan_status": user.get("plan_status", "")}}


@app.get("/auth/login/{provider}")
def auth_login(provider: str):
    if not auth_mod.provider_ok(provider):
        raise HTTPException(status_code=404, detail="Unknown or unconfigured provider.")
    state = auth_mod.make_state(provider)
    return RedirectResponse(auth_mod.authorize_url(provider, state), status_code=302)


@app.get("/auth/callback/{provider}")
def auth_callback(provider: str, code: str = "", state: str = "", error: str = ""):
    base = settings.app_base_url.rstrip("/")
    if error or not code or not auth_mod.check_state(provider, state):
        return RedirectResponse(f"{base}/app?login=failed", status_code=302)
    try:
        tokens = auth_mod.exchange_code(provider, code)
        info = auth_mod.fetch_userinfo(provider, tokens.get("access_token", ""))
        if not info.get("email") and tokens.get("id_token"):
            info = auth_mod.decode_id_token_claims(tokens["id_token"])
        if not info.get("email"):
            raise ValueError("no email from provider")
        store.init()
        user = store.user_upsert_oauth(provider, info["sub"], info["email"], info["name"])
    except Exception as e:
        log.warning("[auth] %s callback failed: %s", provider, e)
        return RedirectResponse(f"{base}/app?login=failed", status_code=302)
    resp = RedirectResponse(f"{base}/app?login=ok", status_code=302)
    resp.set_cookie(auth_mod.COOKIE_NAME, auth_mod.make_session(user),
                    max_age=settings.session_ttl_days * 86400, httponly=True,
                    secure=base.startswith("https"), samesite="lax")
    return resp


@app.get("/auth/logout")
def auth_logout():
    resp = RedirectResponse(f"{settings.app_base_url.rstrip('/')}/app", status_code=302)
    resp.delete_cookie(auth_mod.COOKIE_NAME)
    return resp


# --- billing (Stripe) -------------------------------------------------------

@app.get("/billing/plans")
def billing_plans():
    return {"billing_enabled": settings.billing_enabled,
            "pro_monthly": bool(settings.stripe_price_pro_monthly),
            "team_annual": bool(settings.stripe_price_team_annual)}


@app.post("/billing/checkout")
def billing_checkout(body: CheckoutIn,
                     session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    if not settings.billing_enabled:
        return JSONResponse({"error": "Billing is not enabled yet."}, status_code=200)
    user = _current_user(session)
    email = (user or {}).get("email") or body.email
    if not email:
        return JSONResponse({"error": "Please sign in first."}, status_code=401)
    try:
        store.init()
        customer_id = billing_mod.ensure_customer(
            email, (user or {}).get("name", ""), (user or {}).get("stripe_customer_id", ""))
        if user and user.get("id") and not user.get("stripe_customer_id"):
            store.user_set_stripe_customer(user["id"], customer_id)
        url = billing_mod.create_checkout_session(body.sku, customer_id, settings.app_base_url)
        return {"url": url}
    except ValueError:
        return JSONResponse({"error": "Unknown plan."}, status_code=400)
    except Exception as e:
        return JSONResponse({"error": f"Checkout unavailable: {e}"}, status_code=200)


@app.post("/billing/portal")
def billing_portal(session: str | None = Cookie(default=None, alias=auth_mod.COOKIE_NAME)):
    user = _current_user(session)
    if not user or not user.get("stripe_customer_id"):
        return JSONResponse({"error": "No billing account yet."}, status_code=400)
    try:
        return {"url": billing_mod.create_portal_session(
            user["stripe_customer_id"], settings.app_base_url)}
    except Exception as e:
        return JSONResponse({"error": f"Portal unavailable: {e}"}, status_code=200)


@app.post("/billing/webhook")
async def billing_webhook(request: Request):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    if not billing_mod.verify_webhook(payload, sig):
        raise HTTPException(status_code=400, detail="Bad signature.")
    import json as _json
    try:
        event = _json.loads(payload)
    except Exception:
        raise HTTPException(status_code=400, detail="Bad payload.")
    etype = event.get("type", "")
    obj = event.get("data", {}).get("object", {})
    try:
        store.init()
        customer = obj.get("customer", "")
        if etype.startswith("customer.subscription."):
            status = obj.get("status", "")
            if etype.endswith("deleted"):
                status = "canceled"
            items = (obj.get("items", {}) or {}).get("data", [])
            price_id = items[0].get("price", {}).get("id", "") if items else ""
            store.user_set_plan(customer, billing_mod.plan_name_for_price(price_id), status)
            gate_mod.on_subscription_event({**obj, "status": status})   # $4.99 reader subscriptions
        elif etype == "checkout.session.completed" and customer:
            store.user_set_plan(customer, "subscription", "active")
    except Exception as e:
        log.warning("[billing] webhook %s handling failed: %s", etype, e)
    return {"received": True}


@app.on_event("startup")
def _start_scheduler():
    """Refreshes, daily articles and newsletters run from the app itself (app/scheduler.py)."""
    from . import scheduler
    scheduler.start()
