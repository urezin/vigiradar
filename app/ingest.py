"""
Ingestion runner.

For each configured Source: fetch the feed, skip items already stored, summarise
the new ones (AI or heuristic), and persist. Returns a per-run stats dict.

Trigger it from the /admin/ingest endpoint or a scheduled job (Render Cron).
Designed to be safe to run repeatedly — dedup on item id makes it idempotent.
"""
from __future__ import annotations
from . import llm_router

import logging
import re
from datetime import datetime, timezone

from . import evidence, store, sources, scrapers, summarise

log = logging.getLogger("vigiradar.ingest")

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _to_date(published: str) -> str:
    """Best-effort parse of an RSS date to YYYY-MM-DD; fall back to today (UTC)."""
    p = (published or "").strip()
    # RFC-822: "Wed, 12 Aug 2026 09:00:00 GMT"
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})", p)
    if m:
        day, mon, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        if mon in _MONTHS:
            return f"{year:04d}-{_MONTHS[mon]:02d}-{day:02d}"
    # ISO: "2026-08-12..."
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", p)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _store_item(item: dict, src, s: dict, title: str) -> None:
    store.upsert({"id": item["id"], "country": item["country"], "authority": item["authority"],
                  "subject": s.get("subject") or src.default_subject, "impact": s.get("impact") or "low", "title": title,
                  "summary": s.get("summary") or "", "source_url": item["link"], "published": item["published"],
                  "date": _to_date(item["published"]), "mode": s.get("mode", "heuristic"), "reason": s.get("reason") or None})


def _ingest_source(src, fetch, kind: str, per_source: int, run_id: str) -> dict:
    """Read one source, store what is new and record the attempt, whatever its outcome."""
    started = datetime.now(timezone.utc).isoformat()
    n = {"fetched": 0, "new": 0, "excluded": 0, "deferred": 0}
    try:
        raw = fetch(src)
        n["fetched"] = len(raw)
        if getattr(src, "seed_hidden", False) and raw and not store.authority_seen(src.authority):
            # first run: remember what is already listed, hidden, so only later items appear as news
            for item in raw:
                _store_item(item, src, {"mode": "seed"}, item["title"])
            n["excluded"] = n["seeded"] = len(raw)
        else:
            for item in raw:
                if store.exists(item["id"]):
                    continue
                if item.get("screened"):
                    _store_item(item, src, {"mode": "screened", "reason": item["screened"]}, item["title"])
                    n["excluded"] += 1
                    continue
                if n["new"] >= per_source:
                    n["deferred"] += 1          # left for the next run, and counted so it is not silent
                    continue
                s = summarise.summarise_item(item, default_subject=src.default_subject)
                title = item["title"]
                if not s.get("relevant", True):
                    s = {**s, "mode": "irrelevant"}     # stored so it is not re-summarised; shown under Excluded items
                    n["excluded"] += 1
                else:
                    s = {**s, "reason": None}
                    if s.get("headline") and getattr(src, "language", "en") != "en" and s["headline"].lower() != title.lower():
                        title = f'{s["headline"]} ({src.authority})'
                _store_item(item, src, s, title)
                n["new"] += 1
    except Exception as e:
        log.warning("%s failed for %s: %s", kind, src.id, e)
        err = f"{type(e).__name__}: {e}"
        evidence.record_check(src, kind, run_id, started, "failed", error=err, **{k: n[k] for k in ("fetched", "new", "excluded", "deferred")})
        return {**n, "error": err}
    evidence.record_check(src, kind, run_id, started, "ok" if n["fetched"] else "empty",
                          **{k: n[k] for k in ("fetched", "new", "excluded", "deferred")})
    return n


def run_ingest(per_source: int = 15, only: list[str] | None = None) -> dict:
    """Run one ingestion pass. `per_source` caps new items summarised per source
    (bounds AI token spend). `only` optionally restricts to given source ids."""
    store.init()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    stats = {"run_id": run_id, "sources": 0, "fetched": 0, "new": 0, "errors": [], "by_source": {}}
    jobs = [(s, sources.fetch_raw_items, "feed") for s in sources.SOURCES] + [(s, scrapers.fetch_raw_items, "page") for s in scrapers.SCRAPERS]
    for src, fetch, kind in jobs:
        if only and src.id not in only:
            continue
        stats["sources"] += 1
        r = _ingest_source(src, fetch, kind, per_source, run_id)
        stats["fetched"] += r["fetched"]
        stats["new"] += r["new"]
        if r.get("error"):
            stats["errors"].append({"source": src.id, "error": r["error"]})
        else:
            stats["by_source"][src.id] = r
    stats["total_in_store"] = store.count()
    return stats


# --- English titles for items from non-English agencies --------------------------------

_NON_EN = {"FR", "ES", "IT", "DE", "NL", "SE", "DK", "FI", "EE", "CZ", "SK", "SI", "HU", "GR", "PL", "PT", "RO",
           "AT", "BE", "BG", "HR", "LV", "LT", "LU", "NO", "IS"}

_TR_PROMPT = """Translate these titles from European medicines agencies into English news headlines (faithful, max 16 words,
no added facts; keep product names). Also mark relevant=false for items that are not about medicines, medical devices,
clinical trials, pharmacovigilance, quality/GMP/GDP, pricing/reimbursement or pharma compliance (e.g. staff news, events,
website notices, building closures, job vacancies). For relevant=false give a reason of at most 15 words.

{items}

Return ONLY a JSON array: [{{"i": 0, "en": "...", "relevant": true, "reason": ""}}, ...]"""


def translate_titles(limit: int = 200, batch: int = 25) -> dict:
    """Give every stored item from a non-English agency an English headline (marks rows with mode suffix '~')."""
    import json
    from sqlalchemy import select, and_, not_
    from .config import settings
    stats = {"translated": 0, "irrelevant": 0, "errors": 0}
    if not settings.anthropic_api_key:
        return stats
    store.init()
    u = store.updates
    with store._engine.connect() as c:
        rows = [dict(r._mapping) for r in c.execute(
            select(u.c.id, u.c.title, u.c.authority, u.c.mode, u.c.country)
            .where(and_(u.c.country.in_(sorted(_NON_EN)), not_(u.c.mode.like("%~")), u.c.mode.notin_(store.HIDDEN)))
            .order_by(u.c.date.desc()).limit(limit))]
    import anthropic
    client = llm_router.client(settings.anthropic_api_key)
    for k in range(0, len(rows), batch):
        chunk = rows[k:k + batch]
        items = "\n".join(f'{i}. [{r["authority"]}] {r["title"]}' for i, r in enumerate(chunk))
        try:
            msg = client.messages.create(model=settings.anthropic_model, max_tokens=3000,
                                         messages=[{"role": "user", "content": _TR_PROMPT.format(items=items)}])
            raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            arr = json.loads(raw[raw.find("["): raw.rfind("]") + 1])
        except Exception as e:
            log.warning("title translation failed: %s", e)
            stats["errors"] += 1
            continue
        by_i = {a.get("i"): a for a in arr if isinstance(a, dict)}
        for i, r in enumerate(chunk):
            a = by_i.get(i) or {}
            en = (a.get("en") or "").strip()
            mode = (r.get("mode") or "heuristic")[:14] + "~"
            vals = {"mode": mode}
            if a.get("relevant") is False:
                vals["mode"] = "irrelevant"
                vals["reason"] = str(a.get("reason") or "").strip()[:200] or None
                stats["irrelevant"] += 1
            elif en and en.lower() != (r["title"] or "").lower() and not (r["title"] or "").endswith(f'({r["authority"]})'):
                vals["title"] = f'{en} ({r["authority"]})'[:500]
                stats["translated"] += 1
            store.amend(r["id"], vals, "Judged not relevant by AI when translating the title" if vals["mode"] == "irrelevant"
                        else "English headline added by AI translation", "VigiEye translation")
    return stats
