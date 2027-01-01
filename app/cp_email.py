"""
CompePharma Daily (email) and the owner's morning briefing.

CompePharma's data and editorial live in VigiEye's database, so its newsletter is rendered and
sent from here; links point to CompePharma (COMPEPHARMA_URL). Subscribers are kept in their own
table so a CompePharma sign-up never adds anyone to VigiEye's list.
"""
from __future__ import annotations
from . import llm_router

import hashlib
import hmac
import html
import json
import os
import re
from datetime import date, datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import Column, MetaData, String, Table, insert, select, update

from . import store
from .config import settings

router = APIRouter()
_meta = MetaData()
cp_subs = Table("cp_subscribers", _meta,
                Column("email", String(320), primary_key=True), Column("source", String(60)),
                Column("created_at", String(40)), Column("unsubscribed", String(4)))

CP = os.getenv("COMPEPHARMA_URL", "https://compepharma.com").rstrip("/")
# CompePharma's newsletter is sent as CompePharma (set CP_EMAIL_FROM once compepharma.com is verified in Resend)
CP_FROM = os.getenv("CP_EMAIL_FROM", "CompePharma <info@compepharma.com>")
CP_REPLY_TO = os.getenv("CP_EMAIL_REPLY_TO", "info@compepharma.com")


def _e(s) -> str:
    return html.escape(str(s or ""), quote=True)


def _base() -> str:
    return (settings.app_base_url or "https://vigi-eye.com").rstrip("/")


def init() -> None:
    _meta.create_all(store._engine)


def _token(email: str) -> str:
    key = (settings.admin_token or "vigieye").encode()
    return hmac.new(key, ("cp:" + email.lower()).encode(), hashlib.sha256).hexdigest()[:24]


class CpSub(BaseModel):
    email: str
    source: str = "compepharma"


@router.post("/cp/subscribe")
def cp_subscribe(body: CpSub):
    email = (body.email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or len(email) > 320:
        return JSONResponse({"error": "Enter a valid email address."}, status_code=400)
    init()
    with store._engine.begin() as c:
        if c.execute(select(cp_subs.c.email).where(cp_subs.c.email == email)).first():
            c.execute(update(cp_subs).where(cp_subs.c.email == email).values(unsubscribed=""))
        else:
            c.execute(insert(cp_subs).values(email=email, source=(body.source or "compepharma")[:60],
                                             created_at=datetime.now(timezone.utc).isoformat(), unsubscribed=""))
    return {"ok": True, "message": "You're in. The CompePharma email arrives on weekday mornings."}


@router.get("/cp/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
def cp_unsubscribe(email: str = "", t: str = ""):
    if not email or not hmac.compare_digest(t, _token(email)):
        return HTMLResponse("<p>Link not valid. Reply to any CompePharma email and we will remove you.</p>", status_code=400)
    init()
    with store._engine.begin() as c:
        c.execute(update(cp_subs).where(cp_subs.c.email == email.strip().lower()).values(unsubscribed="1"))
    return HTMLResponse(f'<div style="font:16px system-ui;max-width:560px;margin:60px auto"><h1>You are unsubscribed</h1>'
                        f'<p>You will not receive CompePharma Daily any more. <a href="{CP}/">Back to CompePharma</a></p></div>')


def cp_active() -> list[str]:
    init()
    with store._engine.connect() as c:
        return [r[0] for r in c.execute(select(cp_subs.c.email).where(cp_subs.c.unsubscribed == ""))]


# --- rendering ------------------------------------------------------------------------

_A = "color:#0b6b5f;font-weight:700;text-decoration:none"

# The guides on compepharma.com (guides_data.py in the compedpharma repo). One a day, in turn.
GUIDES = [
    ('pdufa-dates-explained',
     "PDUFA dates explained: how the FDA's deadline is set and why it moves",
     "How the FDA's goal date is set, what moves it, and what can happen on the day."),
    ('chance-of-approval-by-phase',
     'What are the odds? Success rates in drug development, phase by phase',
     'Where medicines fail, why phase 2 is the hardest step, and how to use averages with care.'),
    ('rnpv-explained',
     'Risk-adjusted value: how to price a medicine that does not exist yet',
     'One number from odds, cost, sales and time, with a full worked example.'),
    ('licensing-deals-biobucks',
     'Upfront, milestones, royalties: what a licensing deal is really worth',
     'Why a billion-dollar headline can mean forty million in the bank.'),
    ('biotech-cash-runway',
     'Cash runway: how long can a biotech keep going?',
     "Work it out from the accounts, and know what the company's own figure leaves out."),
    ('pipe-atm-registered-direct',
     'PIPE, ATM, registered direct: how small biotechs raise money, and who pays',
     'The ways listed biotechs sell shares, what warrants do, and how to count the dilution.'),
    ('eu-data-exclusivity-new-rules',
     'EU medicine exclusivity: the 8+2+1 rule, and what replaces it from December 2028',
     "Today's 8+2+1 rule, the new law published in December 2026, and how SPCs fit in."),
    ('us-drug-exclusivity',
     'US drug exclusivity: five, seven, twelve and three years explained',
     'The protections the FDA grants besides patents, and how they combine.'),
    ('medicare-drug-price-negotiation',
     'Medicare price negotiation: which drugs, which prices, from when',
     'When a medicine becomes eligible, what was agreed so far, and how to put it in a forecast.'),
    ('gross-to-net-explained',
     'Gross-to-net: why a $1,000 medicine may bring in $450',
     "Where the money goes between the US list price and the company's net sales."),
    ('drug-recall-classes',
     'Drug recalls: what class 1, 2 and 3 mean in the US and the EU',
     'How regulators grade a recall, how far it reaches, and what it means for the company.'),
    ('how-to-read-pharma-results',
     "How to read a drugmaker's quarterly results in ten minutes",
     'Where to look first, and which figures are there to flatter.'),
]


def _cp_news(days: int = 1) -> list[tuple[str, str, str]]:
    """Stories CompePharma published today or yesterday, from its RSS feed. Never blocks the email."""
    try:
        import httpx
        from datetime import timedelta
        from email.utils import parsedate_to_datetime
        from xml.etree import ElementTree as ET
        r = httpx.get(f"{CP}/feed.xml", timeout=15)
        since = date.today() - timedelta(days=days)
        out = []
        for i in ET.fromstring(r.content).iter("item"):
            u = i.findtext("link") or ""
            if u.startswith(CP + "/news/") and parsedate_to_datetime(i.findtext("pubDate")).date() >= since:
                out.append((i.findtext("title") or "", u, i.findtext("description") or ""))
        return out[:4]
    except Exception:
        return []


def render_cp_daily(email: str = "") -> tuple[str, str, int]:
    """Coming FDA dates, new official filings (each linked to the original document) and one guide."""
    from . import news_pages as np_
    from . import portal_pages as pp
    utm = "utm_source=cp_daily&utm_medium=email"
    day = lambda s: date.fromisoformat(str(s)[:10]).strftime("%d %b %Y")
    try:
        dates = json.loads(pp.api_ticker(limit=30, region="US").body).get("items", [])
        dates = [d for d in dates if not re.search(r"tobacco|medical devices|devices? panel|food advisory|cosmetic", str(d.get("title")), re.I)][:6]
    except Exception:
        dates = []
    try:
        biz = json.loads(np_.api_business_news(limit=60, days=3).body).get("items", [])
    except Exception:
        biz = []
    biz = [b for b in biz if str(b.get("source_url") or "").startswith("http")][:12]
    news = _cp_news()
    row = '<tr><td style="padding:9px 0;border-bottom:1px solid #dde4e3;font:15px/1.45 system-ui">'
    h = '<h2 style="font:800 19px system-ui;margin:26px 0 4px">'
    table = '<table style="width:100%;border-collapse:collapse">'
    sec = ""
    if news:
        sec += h + "From the newsroom</h2>" + table + "".join(
            f'{row}<a href="{_e(u)}?{utm}" style="{_A};font-size:17px">{_e(t)}</a><br>{_e(d)}</td></tr>' for t, u, d in news) + "</table>"
    if dates:
        sec += (h + "Coming FDA dates</h2>" + table + "".join(
            f'{row}<b>{_e(day(d["date"]))}</b> {_e(d.get("title"))}<br><span style="color:#56636b;font-size:13px">'
            f'{"Goal date (PDUFA)" if d.get("label") == "PDUFA" else "Advisory committee meeting" if "AdComm" in str(d.get("label")) else _e(d.get("label"))}</span></td></tr>'
            for d in dates) + f'</table><p><a href="{CP}/calendar?{utm}" style="{_A}">All coming dates</a></p>')
    if biz:
        sec += (h + "New official filings</h2>" + table + "".join(
            f'{row}<a href="{_e(b["source_url"])}" style="{_A}">{_e(b["title"])}</a><br>'
            f'<span style="color:#56636b;font-size:13px">{_e(b.get("publisher"))}, {_e(day(b["date"]))}</span></td></tr>'
            for b in biz) + "</table>")
    slug, title, short = GUIDES[date.today().toordinal() % len(GUIDES)]
    sec += (h + f'Guide of the day</h2><p style="font:15px/1.5 system-ui"><a href="{CP}/guides/{slug}?{utm}" style="{_A}">'
            f'{_e(title)}</a><br>{_e(short)}</p>')
    unsub = f"{_base()}/cp/unsubscribe?email={quote(email)}&t={_token(email)}" if email else "#"
    html_ = f"""<div style="max-width:660px;margin:auto;font:15px system-ui;color:#15202b">
<div style="background:#15202b;color:#fff;padding:18px 22px"><span style="font:800 24px system-ui;letter-spacing:-.02em">Compe<span style="color:#f2808a">Pharma</span></span>
<div style="color:#c5cfd6;font-size:13px;margin-top:4px">{_e(datetime.now(timezone.utc).strftime("%A %d %B %Y"))}</div></div>
<div style="padding:4px 22px 18px;border:1px solid #dde4e3;border-top:0">{sec}
<p style="margin-top:24px"><a href="{CP}/tools?{utm}" style="{_A}">Open the calculators</a></p>
<p style="font-size:12px;color:#56636b;margin-top:18px">Published by PQRA, Marousi, Athens. Filing titles are made with AI assistance: always read the original.
Goal dates are targets and can move. Not investment advice. <a href="{_e(unsub)}" style="color:#56636b">Unsubscribe</a></p></div></div>"""
    lead = news[0][0] if news else f"{dates[0].get('title')}, FDA date {day(dates[0]['date'])}" if dates else (biz[0]["title"] if biz else title)
    return f"CompePharma: {lead[:90]}", html_, len(news) + len(dates) + len(biz) + 1


# --- sending ---------------------------------------------------------------------------

def _auth(tok: str) -> None:
    if not settings.admin_token or not hmac.compare_digest(tok or "", settings.admin_token):
        raise HTTPException(401)


@router.post("/admin/portal/send-cp-daily")
def send_cp_daily(dry_run: bool = True, x_admin_token: str = Header(default="")):
    from . import emailer
    import time
    _auth(x_admin_token)
    emails = cp_active()
    if dry_run:
        s, _, n = render_cp_daily("")
        return {"dry_run": True, "would_send_to": len(emails), "subject": s, "items": n}
    sent, errors = 0, []
    for em in emails:
        s, h, _ = render_cp_daily(em)
        try:
            emailer.send(em, s, h, sender=CP_FROM, reply_to=CP_REPLY_TO)
            sent += 1
        except Exception as ex:
            errors.append(str(ex)[:120])
        time.sleep(0.6)
    return {"sent": sent, "errors": errors[:10]}


@router.post("/admin/portal/send-owner")
def send_owner(email: str = "", x_admin_token: str = Header(default="")):
    """The owner's morning: VigiEye Daily and CompePharma Daily, every day including weekends.
    The address comes from the OWNER_EMAIL GitHub secret (passed as ?email=) or the OWNER_EMAIL env var."""
    from . import emailer
    from .portal_pages import render_daily
    _auth(x_admin_token)
    email = (email or os.getenv("OWNER_EMAIL", "")).strip()
    if not email:
        return {"skipped": "no OWNER_EMAIL configured"}
    out = {"email_enabled": settings.email_enabled}
    s1, h1, n1 = render_daily(email)
    out["vigieye"] = emailer.send(email, s1, h1).get("status")
    s2, h2, n2 = render_cp_daily(email)
    out["compepharma"] = emailer.send(email, s2, h2, sender=CP_FROM, reply_to=CP_REPLY_TO).get("status")
    out["items"] = {"vigieye": n1, "compepharma": n2}
    try:
        s3, h3 = render_social_kit()
        if h3:
            out["social"] = emailer.send(email, s3, h3).get("status")
    except Exception as e:
        out["social"] = f"error: {str(e)[:100]}"
    return out


_SOCIAL_PROMPT = """You write LinkedIn posts for the founder of two pharma publications: VigiEye (EU/US regulatory,
pharmacovigilance, quality, market access) and CompePharma (calculators, data and guides on the business of pharma). Write up to 3 posts he can
paste today, each promoting a different article below (never two posts for one article). Each post: a strong first line, 3-5 short lines of genuine insight
taken only from the article title and standfirst (no invented facts or numbers), a question to invite comments, the link on
its own line, and 3 relevant hashtags. Professional, no emojis except at most one, no hype words.

ARTICLES:
{arts}

Return ONLY JSON: [{{"site":"VigiEye or CompePharma","post":"full post text with line breaks as \\n"}}]"""


def render_social_kit() -> tuple[str, str]:
    """Owner-only: three ready-to-paste LinkedIn posts promoting today's articles (organic traffic)."""
    from . import articles as art
    if not settings.anthropic_api_key:
        return "", ""
    today = date.today().isoformat()
    ve = [a for a in art.list_articles(20) if a.get("date") == today][:4]
    cp = [GUIDES[date.today().toordinal() % len(GUIDES)]]
    lines = [f"- VigiEye | {a['title']} | {a.get('dek', '')} | {_base()}/analysis/{a['slug']}?utm_source=linkedin" for a in ve]
    lines += [f"- CompePharma | {t} | {d} | {CP}/guides/{g}?utm_source=linkedin" for g, t, d in cp]
    if not lines:
        return "", ""
    import anthropic
    client = llm_router.client(settings.anthropic_api_key)
    msg = client.messages.create(model=settings.anthropic_model, max_tokens=2000,
                                 messages=[{"role": "user", "content": _SOCIAL_PROMPT.format(arts="\n".join(lines))}])
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    posts = json.loads(raw[raw.find("["): raw.rfind("]") + 1])
    blocks = "".join(f'<div style="border:1px solid #e3e6eb;border-radius:6px;padding:14px 16px;margin:14px 0">'
                     f'<div style="font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#64748b">{_e(p.get("site"))}</div>'
                     f'<div style="white-space:pre-wrap;font:14px/1.5 system-ui;margin-top:6px">{_e(p.get("post"))}</div></div>'
                     for p in posts if isinstance(p, dict))
    html_ = (f'<div style="max-width:660px;margin:auto;font:15px system-ui;color:#0d1321"><p style="font:800 20px system-ui">'
             f'Today\'s LinkedIn posts</p><p style="color:#64748b">Ready-to-paste posts promoting today\'s VigiEye and '
             f'CompePharma articles. Edit freely; links carry utm_source=linkedin so you can see the traffic.</p>{blocks}</div>')
    return f"Your LinkedIn posts for {date.today().strftime('%d %b')}", html_
