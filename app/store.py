"""
Storage — persistent database via SQLAlchemy Core.

Uses DATABASE_URL when set (Render Postgres in production) and falls back to a
local SQLite file otherwise, so the same code runs locally and in the cloud with
durable history (no more resets on redeploy). Table + query interface is
unchanged, so callers (ingest, main) don't care which backend is behind it.
"""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone

from sqlalchemy import (create_engine, MetaData, Table, Column, String, Text, Float, Integer,
                        select, func, insert, delete, or_, text)


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        # Render/Heroku hand out postgres:// ; SQLAlchemy wants postgresql://
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url
    path = os.getenv("VIGIRADAR_DB", os.path.join(os.path.dirname(__file__), "vigieye.db"))
    return f"sqlite:///{path}"


_engine = create_engine(_database_url(), future=True, pool_pre_ping=True)
_meta = MetaData()

updates = Table(
    "updates", _meta,
    Column("id", String(32), primary_key=True),
    Column("country", String(8), nullable=False),
    Column("authority", String(120), nullable=False),
    Column("subject", String(80), nullable=False),
    Column("impact", String(8), nullable=False),
    Column("title", Text, nullable=False),
    Column("summary", Text, nullable=False),
    Column("source_url", Text),
    Column("published", Text),
    Column("date", String(10), nullable=False),
    Column("mode", String(16)),
    Column("ingested_at", String(40), nullable=False),     # first capture; never overwritten
    Column("reason", Text),                                 # why the item was left out, when it was
)

# Stored but not shown: "irrelevant" (AI decision), "screened" (fixed filter), "seed" (listed before monitoring began).
HIDDEN = ("irrelevant", "screened", "seed")

# Append-only evidence tables, see evidence.py.
source_checks = Table(
    "source_checks", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("run_id", String(40), nullable=False),
    Column("source_id", String(60), nullable=False, index=True),
    Column("country", String(8), nullable=False),
    Column("authority", String(120), nullable=False),
    Column("kind", String(10)),                             # feed | page
    Column("checked_at", String(40), nullable=False, index=True),
    Column("status", String(10), nullable=False),           # ok | empty | failed
    Column("fetched", Integer), Column("new", Integer), Column("excluded", Integer), Column("deferred", Integer),
    Column("error", Text),
)
update_history = Table(
    "update_history", _meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("update_id", String(32), nullable=False, index=True),
    Column("changed_at", String(40), nullable=False, index=True),
    Column("field", String(40), nullable=False),
    Column("old_value", Text), Column("new_value", Text),
    Column("reason", Text, nullable=False),
    Column("actor", String(80), nullable=False),
)

# Medicine price / reimbursement rows (per country). Full-refresh dataset.
prices = Table(
    "prices", _meta,
    Column("id", String(32), primary_key=True),
    Column("country", String(8), nullable=False),
    Column("product", Text, nullable=False),
    Column("form", Text),
    Column("presentation", Text),
    Column("cip13", String(20)),
    Column("price_eur", Float),
    Column("price_with_fee_eur", Float),
    Column("reimbursement", String(16)),
    Column("status", String(120)),
    Column("currency", String(8)),      # ISO-ish code; EUR unless a non-euro country
    Column("source_url", Text),
    Column("updated_at", String(40), nullable=False),
)

# Public calendar / digest subscribers (lead capture that survives redeploys).
subscribers = Table(
    "subscribers", _meta,
    Column("email", String(320), primary_key=True),
    Column("source", String(60)),
    Column("created_at", String(40), nullable=False),
    Column("unsubscribed", String(5)),
    Column("frequency", String(10)),          # "weekly" (default) | "daily"
)

# Accounts (SSO). id is deterministic from provider+subject so re-login updates
# the same row. Billing fields are filled in by the Stripe webhook.
users = Table(
    "users", _meta,
    Column("id", String(32), primary_key=True),
    Column("email", String(320)),
    Column("name", String(200)),
    Column("provider", String(20)),
    Column("provider_sub", String(255)),
    Column("stripe_customer_id", String(64)),
    Column("plan", String(40)),
    Column("plan_status", String(40)),
    Column("password_hash", String(128)),
    Column("password_salt", String(64)),
    Column("created_at", String(40), nullable=False),
    Column("updated_at", String(40), nullable=False),
)


_READY = {"v": False}
_INIT_LOCK = threading.Lock()


def init() -> None:
    """Create and migrate tables once per process (called on almost every request)."""
    if _READY["v"]:
        return
    with _INIT_LOCK:
        if _READY["v"]:
            return
        _meta.create_all(_engine)
        _migrate()
        _protect()
        _READY["v"] = True


def _protect() -> None:
    """Database triggers that refuse to edit or delete evidence rows."""
    try:
        with _engine.begin() as c:
            pg = _engine.dialect.name == "postgresql"
            if pg:
                c.execute(text("CREATE OR REPLACE FUNCTION vigieye_append_only() RETURNS trigger AS $$ BEGIN "
                               "RAISE EXCEPTION 'append-only table'; END $$ LANGUAGE plpgsql"))
            for t in ("source_checks", "update_history"):
                for op in ("UPDATE", "DELETE"):
                    name = f"{t}_no_{op.lower()}"
                    if not pg:
                        c.execute(text(f"CREATE TRIGGER IF NOT EXISTS {name} BEFORE {op} ON {t} "
                                       "BEGIN SELECT RAISE(ABORT, 'append-only table'); END"))
                    elif not c.execute(text("SELECT 1 FROM pg_trigger WHERE tgname = :n AND tgrelid = CAST(:t AS regclass)"),
                                       {"n": name, "t": t}).first():
                        c.execute(text(f"CREATE TRIGGER {name} BEFORE {op} ON {t} FOR EACH ROW EXECUTE FUNCTION vigieye_append_only()"))
    except Exception as e:
        logging.getLogger("vigiradar.store").error("evidence tables are NOT protected by triggers: %s", e)


def _migrate() -> None:
    """Add columns that create_all() won't add to a pre-existing table.
    Idempotent: 'IF NOT EXISTS' on Postgres; the plain-ADD fallback's duplicate
    error is swallowed on SQLite."""
    for stmt in ("ALTER TABLE updates ADD COLUMN IF NOT EXISTS reason TEXT",
                 "ALTER TABLE prices ADD COLUMN IF NOT EXISTS currency VARCHAR(8)",
                 "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR(128)",
                 "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_salt VARCHAR(64)",
                 "ALTER TABLE subscribers ADD COLUMN IF NOT EXISTS frequency VARCHAR(10)"):
        try:
            with _engine.begin() as c:
                c.execute(text(stmt))
        except Exception:
            try:
                with _engine.begin() as c:
                    c.execute(text(stmt.replace(" IF NOT EXISTS", "")))
            except Exception:
                pass


def exists(item_id: str) -> bool:
    with _engine.connect() as c:
        return c.execute(select(updates.c.id).where(updates.c.id == item_id)).first() is not None


def _change(c, old: dict, vals: dict, reason: str, actor: str) -> int:
    """Apply `vals` to a stored item and log each changed field, inside the caller's transaction."""
    diff = {k: v for k, v in vals.items() if k not in ("id", "ingested_at") and old.get(k) != v}
    if not diff:
        return 0
    c.execute(updates.update().where(updates.c.id == old["id"]).values(**diff))
    now = datetime.now(timezone.utc).isoformat()
    logged = [{"update_id": old["id"], "changed_at": now, "field": k, "old_value": old.get(k), "new_value": v,
               "reason": reason, "actor": actor} for k, v in diff.items()
              if not (k == "mode" and (old.get(k) or "").rstrip("~") == (v or "").rstrip("~"))]     # "~" is only a "seen" mark
    if logged:
        c.execute(insert(update_history), logged)
    return len(logged)


def upsert(row: dict, reason: str = "Item stored again with different content", actor: str = "VigiEye ingestion") -> None:
    """Store an item, or change it field by field. The first capture time is kept and every change is logged."""
    with _engine.begin() as c:
        old = c.execute(select(updates).where(updates.c.id == row["id"])).first()
        if old:
            _change(c, dict(old._mapping), row, reason, actor)
        else:
            c.execute(insert(updates).values(**row, ingested_at=datetime.now(timezone.utc).isoformat()))


def amend(item_id: str, vals: dict, reason: str, actor: str) -> int:
    with _engine.begin() as c:
        old = c.execute(select(updates).where(updates.c.id == item_id)).first()
        return _change(c, dict(old._mapping), vals, reason, actor) if old else 0


def get_any(item_id: str) -> dict | None:
    """One stored item, hidden or not. For admin use; public pages use get_update()."""
    with _engine.connect() as c:
        r = c.execute(select(updates).where(updates.c.id == item_id)).first()
    return dict(r._mapping) if r else None


def count() -> int:
    with _engine.connect() as c:
        return c.execute(select(func.count()).select_from(updates)).scalar_one()


def _visible(rows: list[dict]) -> list[dict]:
    """Drop withdrawn items (see takedowns.py)."""
    from .takedowns import item_blocked, text_blocked
    return [r for r in rows if not item_blocked(r.get("id")) and not text_blocked(r.get("title"), r.get("summary"))]


def query(country: str | None = None, subject: str | None = None,
          impact: str | None = None, limit: int = 200) -> list[dict]:
    stmt = select(updates.c.id, updates.c.country, updates.c.authority, updates.c.subject,
                  updates.c.impact, updates.c.title, updates.c.summary,
                  updates.c.source_url, updates.c.date, updates.c.mode)
    if country:
        stmt = stmt.where(updates.c.country == country)
    if subject:
        stmt = stmt.where(updates.c.subject == subject)
    if impact:
        stmt = stmt.where(updates.c.impact == impact)
    stmt = stmt.where((updates.c.mode.is_(None)) | (updates.c.mode.notin_(HIDDEN)))
    stmt = stmt.order_by(updates.c.date.desc(), updates.c.ingested_at.desc()).limit(limit)
    with _engine.connect() as c:
        return _visible([dict(r._mapping) for r in c.execute(stmt)])


def monitoring_record(start: str, end: str, country: str | None = None, subject: str | None = None,
                      impact: str | None = None, limit: int = 20000) -> list[dict]:
    """Every item VigiEye captured between two UTC dates (inclusive), oldest first, for a
    customer's dated record of regulatory surveillance. Dates are 'YYYY-MM-DD'."""
    stmt = select(updates.c.id, updates.c.ingested_at, updates.c.published, updates.c.date,
                  updates.c.country, updates.c.authority, updates.c.subject, updates.c.impact,
                  updates.c.title, updates.c.summary, updates.c.mode, updates.c.source_url)
    stmt = stmt.where(updates.c.ingested_at >= start, updates.c.ingested_at < end + "T99")
    if country:
        stmt = stmt.where(updates.c.country == country)
    if subject:
        stmt = stmt.where(updates.c.subject == subject)
    if impact:
        stmt = stmt.where(updates.c.impact == impact)
    stmt = stmt.where((updates.c.mode.is_(None)) | (updates.c.mode.notin_(HIDDEN)))
    stmt = stmt.order_by(updates.c.ingested_at.asc(), updates.c.id.asc()).limit(limit)
    with _engine.connect() as c:
        return _visible([dict(r._mapping) for r in c.execute(stmt)])


def authority_seen(authority: str) -> bool:
    with _engine.connect() as c:
        return c.execute(select(updates.c.id).where(updates.c.authority == authority).limit(1)).first() is not None


def get_update(item_id: str) -> dict | None:
    """Public read of one item; withdrawn items (takedowns.py) read as missing."""
    with _engine.connect() as c:
        r = c.execute(select(updates).where(updates.c.id == item_id)).first()
    if not r:
        return None
    d = dict(r._mapping)
    return None if d.get("mode") in HIDDEN or _visible([d]) == [] else d


def distinct_countries() -> list[str]:
    with _engine.connect() as c:
        return [r[0] for r in c.execute(select(updates.c.country).distinct().order_by(updates.c.country))]


# --- prices -----------------------------------------------------------------

def prices_replace_country(country: str, rows: list[dict]) -> int:
    """Full refresh for one country: drop its rows, then bulk-insert `rows`.
    De-dups on id within the batch (a CIP can appear twice) so the PK holds."""
    now = datetime.now(timezone.utc).isoformat()
    seen, payload = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        payload.append({**r, "updated_at": now})
    with _engine.begin() as c:
        c.execute(delete(prices).where(prices.c.country == country))
        for i in range(0, len(payload), 1000):     # chunked bulk insert
            chunk = payload[i:i + 1000]
            if chunk:
                c.execute(insert(prices), chunk)
    return len(payload)


def prices_count(country: str | None = None) -> int:
    stmt = select(func.count()).select_from(prices)
    if country:
        stmt = stmt.where(prices.c.country == country)
    with _engine.connect() as c:
        return c.execute(stmt).scalar_one()


def prices_query(country: str | None = None, search: str | None = None,
                 limit: int = 200) -> list[dict]:
    stmt = select(prices.c.country, prices.c.product, prices.c.form,
                  prices.c.presentation, prices.c.cip13, prices.c.price_eur,
                  prices.c.price_with_fee_eur, prices.c.reimbursement,
                  prices.c.status, prices.c.currency, prices.c.source_url)
    if country:
        stmt = stmt.where(prices.c.country == country)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(prices.c.product.ilike(like),
                              prices.c.presentation.ilike(like)))
    stmt = stmt.order_by(prices.c.product).limit(limit)
    with _engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(stmt)]


def prices_countries() -> list[str]:
    with _engine.connect() as c:
        return [r[0] for r in c.execute(
            select(prices.c.country).distinct().order_by(prices.c.country))]


# --- subscribers ------------------------------------------------------------

def subscriber_add(email: str, source: str = "calendar", frequency: str = "weekly") -> bool:
    """Add (or re-activate) a subscriber. Returns True if newly added. A daily
    subscription also covers the weekly email; it is never downgraded."""
    now = datetime.now(timezone.utc).isoformat()
    email = email.strip().lower()
    frequency = "daily" if frequency == "daily" else "weekly"
    with _engine.begin() as c:
        existing = c.execute(select(subscribers).where(subscribers.c.email == email)).first()
        if existing:
            vals = {"unsubscribed": ""}
            if frequency == "daily":
                vals["frequency"] = "daily"
            c.execute(subscribers.update().where(subscribers.c.email == email).values(**vals))
            return False
        c.execute(insert(subscribers).values(email=email, source=source[:60], created_at=now,
                                             unsubscribed="", frequency=frequency))
        return True


def subscriber_remove(email: str) -> None:
    with _engine.begin() as c:
        c.execute(subscribers.update().where(subscribers.c.email == email.strip().lower())
                  .values(unsubscribed="1"))


def subscribers_active(frequency: str | None = None) -> list[str]:
    """Active subscribers. frequency="daily" -> daily only; "weekly"/None -> everyone."""
    stmt = select(subscribers.c.email).where(or_(subscribers.c.unsubscribed == "",
                                                 subscribers.c.unsubscribed.is_(None)))
    if frequency == "daily":
        stmt = stmt.where(subscribers.c.frequency == "daily")
    with _engine.connect() as c:
        return [r[0] for r in c.execute(stmt)]


# --- users / accounts -------------------------------------------------------

import hashlib as _hashlib


def _user_id(provider: str, sub: str) -> str:
    return _hashlib.sha1(f"{provider}:{sub}".encode("utf-8", "ignore")).hexdigest()[:16]


def user_upsert_oauth(provider: str, sub: str, email: str, name: str) -> dict:
    """Create or refresh a user from an OAuth login; returns the full row."""
    now = datetime.now(timezone.utc).isoformat()
    uid = _user_id(provider, sub)
    with _engine.begin() as c:
        existing = c.execute(select(users).where(users.c.id == uid)).first()
        if existing:
            c.execute(users.update().where(users.c.id == uid).values(
                email=email, name=name, updated_at=now))
        else:
            c.execute(insert(users).values(
                id=uid, email=email, name=name, provider=provider, provider_sub=sub,
                stripe_customer_id="", plan="", plan_status="", created_at=now, updated_at=now))
    return user_get(uid) or {"id": uid, "email": email, "name": name}


def user_create_email(email: str, name: str, password_hash: str, salt: str) -> dict:
    """Create a new email/password account; returns the full row."""
    now = datetime.now(timezone.utc).isoformat()
    email = email.lower()
    uid = _user_id("email", email)
    with _engine.begin() as c:
        c.execute(insert(users).values(
            id=uid, email=email, name=name, provider="email", provider_sub=email,
            password_hash=password_hash, password_salt=salt,
            stripe_customer_id="", plan="", plan_status="",
            created_at=now, updated_at=now))
    return user_get(uid) or {"id": uid, "email": email, "name": name}


def _row(res) -> dict | None:
    return dict(res._mapping) if res else None


def user_get(uid: str) -> dict | None:
    with _engine.connect() as c:
        return _row(c.execute(select(users).where(users.c.id == uid)).first())


def user_by_email(email: str) -> dict | None:
    with _engine.connect() as c:
        return _row(c.execute(select(users).where(users.c.email == email.lower())).first())


def user_by_stripe_customer(customer_id: str) -> dict | None:
    with _engine.connect() as c:
        return _row(c.execute(
            select(users).where(users.c.stripe_customer_id == customer_id)).first())


def user_set_stripe_customer(uid: str, customer_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _engine.begin() as c:
        c.execute(users.update().where(users.c.id == uid).values(
            stripe_customer_id=customer_id, updated_at=now))


def user_set_plan(customer_id: str, plan: str, status: str) -> bool:
    """Set plan/status for the user with this Stripe customer id. Returns True
    if a matching user was updated."""
    now = datetime.now(timezone.utc).isoformat()
    with _engine.begin() as c:
        res = c.execute(users.update().where(users.c.stripe_customer_id == customer_id).values(
            plan=plan, plan_status=status, updated_at=now))
        return bool(res.rowcount)
