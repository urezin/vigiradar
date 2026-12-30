"""Evidence behind the monitoring record: source checks, record changes and items left out.

  source_checks    one row for every attempt to read a source, including failures and empty answers
  update_history   one row for every field changed on a stored item (old value, new value, reason)
  excluded items   rows in `updates` whose mode is in store.HIDDEN, with the reason they were left out

Both tables are append-only: the application never edits them and database triggers refuse it.
"""
from __future__ import annotations

import csv
import io
import logging
import zipfile
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func, insert, select

from . import auth as auth_mod
from . import store

log = logging.getLogger("vigiradar.evidence")
router = APIRouter()
NO_REASON = "Judged not relevant by AI (no reason was recorded at the time)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --- writing ----------------------------------------------------------------

def record_check(source, kind: str, run_id: str, started: str, status: str, *, fetched=0, new=0, excluded=0,
                 deferred=0, error: str = "") -> None:
    """Never raises: a logging problem must not stop ingestion, but it is written to the server log."""
    try:
        with store._engine.begin() as c:
            c.execute(insert(store.source_checks).values(
                run_id=run_id, source_id=source.id, country=source.country, authority=source.authority, kind=kind,
                checked_at=started, status=status, fetched=fetched, new=new, excluded=excluded, deferred=deferred,
                error=(error or "")[:300]))
    except Exception as e:
        log.error("source check NOT recorded for %s: %s", source.id, e)


# --- reading ----------------------------------------------------------------

def _between(col, start: str, end: str):
    return (col >= start) & (col < end + "T99")


def configured() -> list:
    from .scrapers import SCRAPERS
    from .sources import SOURCES
    return [*SOURCES, *SCRAPERS]


def checks_by_day(start: str, end: str, country: str | None = None) -> list[dict]:
    """One row per source and day. A day without any attempt is listed too: silence is not evidence."""
    store.init()
    t = store.source_checks
    with store._engine.connect() as c:
        first = {r[0]: r[1][:10] for r in c.execute(select(t.c.source_id, func.min(t.c.checked_at)).group_by(t.c.source_id))}
        stmt = select(t).where(_between(t.c.checked_at, start, end)).order_by(t.c.checked_at)
        if country:
            stmt = stmt.where(t.c.country == country)
        rows = [dict(r._mapping) for r in c.execute(stmt)]
    names = {s.id: (s.country, s.authority) for s in configured() if not country or s.country == country}
    grid: dict[tuple, dict] = {}
    for r in rows:
        names.setdefault(r["source_id"], (r["country"], r["authority"]))     # sources removed since
        g = grid.setdefault((r["source_id"], r["checked_at"][:10]),
                            {"checks": 0, "ok": 0, "empty": 0, "failed": 0, "new": 0, "excluded": 0, "deferred": 0, "last": "", "error": ""})
        g["checks"] += 1
        g[r["status"]] += 1
        for k in ("new", "excluded"):
            g[k] += r[k] or 0
        g["deferred"], g["last"] = r["deferred"] or 0, r["checked_at"]
        if r["error"]:
            g["error"] = r["error"]
    today = date.today().isoformat()
    out, d = [], date.fromisoformat(start)
    stop = min(date.fromisoformat(end), date.today())
    while d <= stop:
        day = d.isoformat()
        for sid, (cc, auth) in sorted(names.items(), key=lambda kv: (kv[1], kv[0])):
            g = grid.get((sid, day))
            if g:
                result = "Checked" if g["ok"] else ("Answered, no items" if g["empty"] else "Failed")
            elif sid not in first or day < first[sid]:
                result = "Before check logging started"
            else:
                result = "Not checked yet" if day == today else "Not checked"
            out.append({"day": day, "source_id": sid, "country": cc, "authority": auth, "result": result,
                        **(g or {"checks": 0, "ok": 0, "empty": 0, "failed": 0, "new": 0, "excluded": 0, "deferred": 0, "last": "", "error": ""})})
        d += timedelta(days=1)
    return out


def latest_status() -> dict:
    """Latest attempt per source, for the workspace banner."""
    store.init()
    t = store.source_checks
    with store._engine.connect() as c:
        last = select(func.max(t.c.id)).group_by(t.c.source_id)
        rows = [dict(r._mapping) for r in c.execute(select(t).where(t.c.id.in_(last)))]
    ids = {s.id for s in configured()}
    rows = [r for r in rows if r["source_id"] in ids]
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    ok = [r for r in rows if r["status"] == "ok" and r["checked_at"] >= since]
    return {"sources": len(ids), "answering": len(ok), "last_check": max((r["checked_at"] for r in rows), default=None),
            "problems": sorted(({"source_id": r["source_id"], "country": r["country"], "authority": r["authority"], "status": r["status"],
                                 "checked_at": r["checked_at"]} for r in rows if r not in ok), key=lambda r: (r["country"], r["source_id"]))}


def excluded(start: str, end: str, country: str | None = None, limit: int = 20000) -> list[dict]:
    store.init()
    from .takedowns import item_blocked, text_blocked
    u = store.updates
    stmt = select(u).where(_between(u.c.ingested_at, start, end)).order_by(u.c.ingested_at.desc(), u.c.id)
    if country:
        stmt = stmt.where(u.c.country == country)
    label = {"irrelevant": "Judged not relevant by AI", "screened": "Removed by a fixed filter",
             "seed": "Already listed when monitoring of this source began"}
    out = []
    with store._engine.connect() as c:
        for r in c.execute(stmt):
            r = dict(r._mapping)
            row = {k: r.get(k) for k in ("id", "ingested_at", "date", "country", "authority", "title", "source_url")}
            if r.get("mode") in store.HIDDEN:
                default = NO_REASON if r["mode"] == "irrelevant" else ""
                out.append({**row, "how": label[r["mode"]], "reason": r.get("reason") or default})
            elif item_blocked(r["id"]) or text_blocked(r.get("title"), r.get("summary")):
                out.append({**row, "title": "[withdrawn]", "source_url": "", "how": "Withdrawn by VigiEye", "reason": "Editorial correction"})
            if len(out) >= limit:
                break
    return out


def history(start: str, end: str, country: str | None = None, limit: int = 20000) -> list[dict]:
    store.init()
    from .takedowns import item_blocked, text_blocked
    h, u = store.update_history, store.updates
    stmt = (select(h, u.c.country, u.c.authority, u.c.title, u.c.summary).select_from(h.outerjoin(u, u.c.id == h.c.update_id))
            .where(_between(h.c.changed_at, start, end)).order_by(h.c.id).limit(limit))
    if country:
        stmt = stmt.where(u.c.country == country)
    with store._engine.connect() as c:
        rows = [dict(r._mapping) for r in c.execute(stmt)]
    return [r for r in rows if not item_blocked(r["update_id"]) and not text_blocked(r["title"], r["summary"], r["old_value"], r["new_value"])]


# --- customer access --------------------------------------------------------

def _paid(session: str | None) -> dict:
    from . import main as _main
    if not _main._plan_ok(session):
        raise HTTPException(status_code=403, detail="The monitoring evidence is available on paid plans.")
    return _main._current_user(session) or {}


def _period(start: str, end: str, days: int, longest: int = 366) -> tuple[str, str]:
    try:
        e = date.fromisoformat(end) if end else datetime.now(timezone.utc).date()
        s = date.fromisoformat(start) if start else e - timedelta(days=days - 1)
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must be YYYY-MM-DD.")
    if s > e:
        raise HTTPException(status_code=400, detail="The start date is after the end date.")
    if (e - s).days > longest:
        raise HTTPException(status_code=400, detail=f"Choose at most {longest} days at a time.")
    return s.isoformat(), e.isoformat()


_COOKIE = Cookie(default=None, alias=auth_mod.COOKIE_NAME)


@router.get("/api/excluded")
def api_excluded(start: str = "", end: str = "", country: str = "", session: str | None = _COOKIE):
    _paid(session)
    s, e = _period(start, end, 30)
    rows = excluded(s, e, country or None, 501)
    return {"start": s, "end": e, "items": rows[:500], "more": len(rows) > 500}


@router.get("/api/source-checks")
def api_checks(start: str = "", end: str = "", country: str = "", session: str | None = _COOKIE):
    _paid(session)
    s, e = _period(start, end, 7, 31)
    return {"start": s, "end": e, "status": latest_status(), "days": checks_by_day(s, e, country or None)}


def _cell(v):
    """Titles come from outside. Stop a spreadsheet from running one as a formula."""
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _csv(head: list[str], rows) -> bytes:
    b = io.StringIO()
    w = csv.writer(b)
    w.writerow(head)
    for r in rows:
        w.writerow([_cell(x) for x in r])
    return ("\ufeff" + b.getvalue()).encode("utf-8")


SUMMARY_TYPE = {"llm": "AI summary", "heuristic": "Source wording"}


def summary_type(mode: str | None) -> str:
    return SUMMARY_TYPE.get((mode or "").rstrip("~"), "Source wording")


@router.get("/app/evidence-pack.zip", include_in_schema=False)
def evidence_pack(start: str = "", end: str = "", country: str = "", session: str | None = _COOKIE):
    user = _paid(session)
    s, e = _period(start, end, 30)
    cc, cap = country or None, 20000
    rec, exc, his, chk = (store.monitoring_record(s, e, cc, limit=cap), excluded(s, e, cc, cap), history(s, e, cc, cap), checks_by_day(s, e, cc))
    cut = [n for n, r in (("captured", rec), ("excluded", exc), ("changes", his)) if len(r) >= cap]
    bad = sum(1 for r in chk if r["result"] in ("Failed", "Answered, no items", "Not checked"))
    unlogged = sum(1 for r in chk if r["result"] == "Before check logging started")
    note = f"""VigiEye evidence pack
Account: {user.get('email', '')}
Period (UTC): {s} to {e}
Country: {country or 'all'}
Exported (UTC): {datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
Complete: {'NO. Row limit reached in: ' + ', '.join(cut) + '. Export a shorter period.' if cut else 'yes, no row limit was reached'}

1-captured.csv        {len(rec)} items shown to users
2-excluded.csv        {len(exc)} items left out, with the reason
3-source-checks.csv   one line per source and day; {bad} source-days had a problem, {unlogged} are before logging began
4-changes.csv         {len(his)} field changes to stored items

How to read it
- Subject and impact filters are not applied here, so nothing is left out by a filter.
- Capture time is when VigiEye first stored the item. Changes made before change logging began are not listed.
- "Answered, no items" means the source replied but nothing could be read. It may have been blocked or redesigned.
- "Deferred" items were waiting for the next run because a run reads a limited number per source.
- The pack covers the official feed. Company news, guidelines and calendar pages are not included.
- A change on a source's page is not detected unless its title or address changes.
- The official source remains the authority. AI summaries and AI relevance decisions can be wrong.
"""
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("README.txt", note)
        f.writestr("1-captured.csv", _csv(
            ["Record ID", "Captured (UTC)", "Source date", "Country", "Authority", "Subject", "Impact", "Title", "Summary", "Summary type", "Official source"],
            ([r["id"], r["ingested_at"][:19], r["date"], r["country"], r["authority"], r["subject"], r["impact"], r["title"], r["summary"],
              summary_type(r["mode"]), r["source_url"]] for r in rec)))
        f.writestr("2-excluded.csv", _csv(
            ["Record ID", "Captured (UTC)", "Source date", "Country", "Authority", "Title", "How it was left out", "Reason", "Official source"],
            ([r["id"], r["ingested_at"][:19], r["date"], r["country"], r["authority"], r["title"], r["how"], r["reason"], r["source_url"]] for r in exc)))
        f.writestr("3-source-checks.csv", _csv(
            ["Day (UTC)", "Country", "Authority", "Source", "Result", "Attempts", "Succeeded", "Answered, no items", "Failed", "New items", "Excluded", "Deferred at last check", "Last attempt (UTC)", "Last error"],
            ([r["day"], r["country"], r["authority"], r["source_id"], r["result"], r["checks"], r["ok"], r["empty"], r["failed"], r["new"], r["excluded"], r["deferred"], r["last"][:19], r["error"]] for r in chk)))
        f.writestr("4-changes.csv", _csv(
            ["Changed (UTC)", "Record ID", "Country", "Authority", "Field", "Old value", "New value", "Reason", "Changed by"],
            ([r["changed_at"][:19], r["update_id"], r["country"], r["authority"], r["field"], r["old_value"], r["new_value"], r["reason"], r["actor"]] for r in his)))
    return Response(z.getvalue(), media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="vigieye-evidence_{s}_{e}.zip"', "Cache-Control": "no-store"})


class RestoreIn(BaseModel):
    reason: str
    by: str


@router.post("/admin/updates/{item_id}/restore", include_in_schema=False)
def restore(item_id: str, body: RestoreIn, x_admin_token: str = Header(default="")):
    """Put an excluded item back in the feed. Needs a name and a reason; both go into the change history."""
    from .config import settings
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")
    if len(body.reason.strip()) < 5 or len(body.by.strip()) < 2:
        raise HTTPException(status_code=400, detail="Give your name and a reason.")
    store.init()
    r = store.get_any(item_id)
    if not r or r.get("mode") not in store.HIDDEN:
        raise HTTPException(status_code=404, detail="No excluded item with that ID.")
    # "~" marks the item as already screened, so the next translation pass cannot exclude it again
    store.amend(item_id, {"mode": "llm~" if r["mode"] == "irrelevant" else "heuristic~", "reason": None},
                reason=body.reason.strip()[:300], actor=body.by.strip()[:80])
    from . import news_pages
    news_pages.clear_shared()
    return {"restored": item_id}
