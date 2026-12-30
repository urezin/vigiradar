"""Automated checks for VigiEye's intended use: a dated, source-linked monitoring record.
Each test names the requirement (URS-xx) in docs/validation/README.md that it covers."""
import os
import tempfile

os.environ["VIGIRADAR_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("DATABASE_URL", None)
if os.getenv("TEST_DATABASE_URL"):          # run the same checks on Postgres (use a throwaway database)
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["DISABLE_SCHEDULER"] = "1"

import csv
import io
import json
import zipfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import articles, evidence, frameworks_data as fd, ingest, main, news_pages, official, scrapers, sources, store, takedowns

c = TestClient(main.app)


def _row(i="r1", **k):
    return {"id": i, "country": "BG", "authority": "BDA", "subject": "Signal management", "impact": "high", "title": "Test notice",
            "summary": "s", "source_url": "https://www.bda.bg/x", "published": "2026-12-01", "date": "2026-12-01", "mode": "heuristic", **k}


@pytest.fixture(autouse=True)
def clean():
    store._meta.drop_all(store._engine)     # evidence tables refuse DELETE, so start from new tables
    store._READY["v"] = False
    store.init()
    news_pages.clear_shared()


def test_urs01_empty_feed_is_reported_as_empty():
    j = c.get("/api/updates").json()
    assert j["updates"] == [] and j["source"] == "empty"


def test_urs01_outage_is_reported_not_filled(monkeypatch):
    monkeypatch.setattr(store, "count", lambda: 1 / 0)
    j = c.get("/api/updates").json()
    assert j["updates"] == [] and j["source"] == "unavailable"


def test_urs01_no_sample_content_in_workspace():
    t = open(os.path.join(os.path.dirname(main.__file__), "static", "app.html"), encoding="utf-8").read()
    assert "SAMPLE" not in t and "Streamlined national recall" not in t


def test_urs02_capture_is_timestamped_and_filterable():
    store.upsert(_row())
    store.upsert(_row("r2", country="SE"))
    day = store.monitoring_record("2020-01-01", "2099-01-01", country="BG")
    assert [r["id"] for r in day] == ["r1"] and day[0]["ingested_at"][:2] == "20"


def test_urs03_repeat_ingestion_does_not_duplicate(monkeypatch):
    item = {"id": "z", "source_id": "bda-news", "country": "BG", "authority": "BDA", "title": "PRAC highlights for companies",
            "link": "https://www.bda.bg/z", "description": "d", "published": "2026-12-01"}
    monkeypatch.setattr(sources, "fetch_raw_items", lambda s: [item])
    monkeypatch.setattr(ingest.summarise, "summarise_item", lambda i, default_subject: {"subject": default_subject, "impact": "med", "summary": "s", "relevant": True})
    ingest.run_ingest(only=["bda-news"])
    ingest.run_ingest(only=["bda-news"])
    assert store.count() == 1


def test_urs04_one_failing_source_is_logged_and_does_not_stop_others(monkeypatch):
    def f(s):
        if s.id == "bda-news":
            raise RuntimeError("down")
        return []
    monkeypatch.setattr(sources, "fetch_raw_items", f)
    r = ingest.run_ingest(only=["bda-news", "bda-industry"])
    assert r["sources"] == 2 and r["errors"][0]["source"] == "bda-news"


def test_urs05_links_only_to_official_sources():
    assert official.is_official("https://www.gov.cy/moh-phs/news/")
    assert official.is_official("https://via.tt.se/pressmeddelande/1/x?publisherId=3235477")
    assert not official.is_official("https://via.tt.se/pressmeddelande/1/x?publisherId=1")
    assert not official.is_official("https://ygeia-news.com/x")


def test_urs06_record_export_needs_a_paid_plan():
    assert c.get("/app/monitoring-record.csv").status_code == 403


def test_urs07_every_reference_fact_has_a_known_source():
    keys = [r[-1] for rows in fd.ACCESS.values() for r in rows] + [r[-1] for r in fd.LEGISLATION + fd.PACKAGE_CHANGES + fd.HTA_TIMELINE]
    assert keys and all(k in fd.SOURCES for k in keys)


def test_urs08_unconfirmed_cyprus_items_stay_out_of_the_record():
    t = c.get("/countries/cy").text
    assert "Reported, not confirmed" in t and "ygeia" not in t
    assert store.monitoring_record("2020-01-01", "2099-01-01") == []


def test_urs09_decided_pdufa_dates_are_hidden():
    assert takedowns.milestone_blocked({"kind": "pdufa", "company_slug": "immunitybio", "date": "2027-01-06"})


@pytest.mark.parametrize("p", ["/", "/countries", "/market-access", "/legislation", "/frameworks", "/analysis?type=opinion", "/news/market-access", "/sitemap.xml",
                               "/radar", *[f"/countries/{k.lower()}" for k in fd.COUNTRIES], *[f"/analysis/{a['slug']}" for a in articles.list_articles(9, "opinion")]])
def test_urs10_public_pages_open(p):
    assert c.get(p).status_code == 200


def test_urs10_unknown_country_is_404():
    assert c.get("/countries/zz").status_code == 404


def test_urs11_dates_in_romanian_addresses():
    assert scrapers._url_date("https://www.anm.ro/anunt-important-28-10-2026/") == "2026-10-28"


# --- evidence: excluded items, source checks, change history -------------------------------

TODAY = date.today().isoformat()


@pytest.fixture
def paid(monkeypatch):
    monkeypatch.setattr(main, "_plan_ok", lambda s: True)
    monkeypatch.setattr(main, "_current_user", lambda s: {"email": "tester@example.com"})


def _item(i, title="Notice for companies", **k):
    return {"id": i, "source_id": "bda-news", "country": "BG", "authority": "BDA", "title": title,
            "link": f"https://www.bda.bg/{i}", "description": "d", "published": TODAY, **k}


def _feed(monkeypatch, items, verdict=None):
    monkeypatch.setattr(sources, "fetch_raw_items", lambda s: items)
    monkeypatch.setattr(ingest.summarise, "summarise_item", lambda i, default_subject: {
        "subject": default_subject, "impact": "med", "summary": "s", "mode": "llm", **(verdict or {"relevant": True})})


def _pack():
    z = zipfile.ZipFile(io.BytesIO(c.get("/app/evidence-pack.zip").content))
    return {n: z.read(n).decode("utf-8-sig") for n in z.namelist()}


def test_urs12_ai_rejected_item_is_visible_with_its_reason(monkeypatch, paid):
    _feed(monkeypatch, [_item("a")], {"relevant": False, "reason": "Staff news"})
    ingest.run_ingest(only=["bda-news"])
    assert c.get("/api/updates").json()["updates"] == []
    r = c.get("/api/excluded").json()["items"]
    assert [(x["id"], x["reason"]) for x in r] == [("a", "Staff news")] and "AI" in r[0]["how"]


def test_urs12_item_rejected_during_translation_keeps_the_reason(monkeypatch, paid):
    store.upsert(_row(country="BG", mode="llm"))
    ans = json.dumps([{"i": 0, "en": "x", "relevant": False, "reason": "Job vacancy"}])

    class M:
        def create(self, **k):
            return type("R", (), {"content": [type("B", (), {"type": "text", "text": ans})()]})()
    monkeypatch.setattr(ingest.llm_router, "client", lambda k: type("C", (), {"messages": M()})())
    monkeypatch.setattr(type(main.settings), "anthropic_api_key", "k", raising=False)
    try:
        object.__setattr__(main.settings, "anthropic_api_key", "k")
        assert ingest.translate_titles()["irrelevant"] == 1
    finally:
        object.__setattr__(main.settings, "anthropic_api_key", "")
    assert c.get("/api/excluded").json()["items"][0]["reason"] == "Job vacancy"
    assert any(h["field"] == "mode" and h["new_value"] == "irrelevant" for h in evidence.history(TODAY, TODAY))


def test_urs12_fixed_filter_removals_are_kept(monkeypatch, paid):
    _feed(monkeypatch, [_item("n", screened="Procedural document")])
    ingest.run_ingest(only=["bda-news"])
    assert c.get("/api/excluded").json()["items"][0]["how"] == "Removed by a fixed filter"
    assert c.get("/news/item/u/n").status_code == 404


def test_urs12_restore_needs_token_name_and_reason_and_is_logged(monkeypatch):
    _feed(monkeypatch, [_item("a")], {"relevant": False, "reason": "x"})
    ingest.run_ingest(only=["bda-news"])
    body = {"reason": "Relevant to MAHs", "by": "QA reviewer"}
    assert c.post("/admin/updates/a/restore", json=body).status_code == 401
    monkeypatch.setattr(type(main.settings), "admin_token", "t", raising=False)
    try:
        object.__setattr__(main.settings, "admin_token", "t")
        h = {"X-Admin-Token": "t"}
        assert c.post("/admin/updates/a/restore", json={"reason": "", "by": ""}, headers=h).status_code == 400
        assert c.post("/admin/updates/a/restore", json=body, headers=h).status_code == 200
    finally:
        object.__setattr__(main.settings, "admin_token", "")
    assert [u["id"] for u in c.get("/api/updates").json()["updates"]] == ["a"]
    assert any(x["actor"] == "QA reviewer" and x["reason"] == "Relevant to MAHs" for x in evidence.history(TODAY, TODAY))


def test_urs13_every_attempt_is_recorded_with_its_outcome(monkeypatch):
    def f(s):
        if s.id == "bda-news":
            raise RuntimeError("down")
        return [] if s.id == "bda-industry" else [_item("q", country="SE", authority=s.authority)]
    _feed(monkeypatch, [])
    monkeypatch.setattr(sources, "fetch_raw_items", f)
    ingest.run_ingest(only=["bda-news", "bda-industry", "lakemedelsverket"])
    got = {r["source_id"]: r["result"] for r in evidence.checks_by_day(TODAY, TODAY) if r["checks"]}
    assert got == {"bda-news": "Failed", "bda-industry": "Answered, no items", "lakemedelsverket": "Checked"}
    s = evidence.latest_status()
    assert s["answering"] == 1 and {p["source_id"] for p in s["problems"]} == {"bda-news", "bda-industry"}


def test_urs13_missed_day_is_not_reported_as_checked():
    src = next(s for s in sources.SOURCES if s.id == "bda-news")
    old = (date.today() - timedelta(days=3)).isoformat()
    evidence.record_check(src, "feed", "r", old + "T05:00:00+00:00", "ok", fetched=1)
    got = [r["result"] for r in evidence.checks_by_day((date.today() - timedelta(days=4)).isoformat(), TODAY, "BG") if r["source_id"] == "bda-news"]
    assert got == ["Before check logging started", "Checked", "Not checked", "Not checked", "Not checked yet"]


def test_urs13_items_over_the_limit_are_counted_then_captured(monkeypatch):
    _feed(monkeypatch, [_item(str(i)) for i in range(3)])
    assert ingest.run_ingest(per_source=2, only=["bda-news"])["by_source"]["bda-news"]["deferred"] == 1
    ingest.run_ingest(per_source=2, only=["bda-news"])
    assert store.count() == 3


def test_urs14_change_keeps_capture_time_and_old_value():
    store.upsert(_row())
    t0 = store.get_any("r1")["ingested_at"]
    store.upsert(_row(title="Corrected"), reason="Correction", actor="Editor")
    store.upsert(_row(title="Corrected"))
    h = evidence.history(TODAY, TODAY)
    assert store.get_any("r1")["ingested_at"] == t0
    assert [(x["field"], x["old_value"], x["new_value"], x["reason"], x["actor"]) for x in h] == [("title", "Test notice", "Corrected", "Correction", "Editor")]


@pytest.mark.parametrize("table", ["update_history", "source_checks"])
@pytest.mark.parametrize("op", ["update", "delete"])
def test_urs14_evidence_cannot_be_edited_or_deleted(table, op):
    store.upsert(_row())
    store.amend("r1", {"title": "x"}, "r", "a")
    evidence.record_check(sources.SOURCES[0], "feed", "r", TODAY + "T01:00:00", "ok")
    t = getattr(store, table)
    with pytest.raises(Exception, match="append-only"):
        with store._engine.begin() as x:
            x.execute(t.delete() if op == "delete" else t.update().values(**{"reason" if table == "update_history" else "error": "z"}))


def test_urs15_evidence_needs_a_paid_plan():
    for p in ("/api/excluded", "/api/source-checks", "/app/evidence-pack.zip"):
        assert c.get(p).status_code == 403


def test_urs15_pack_holds_all_four_parts_and_is_safe_to_open(monkeypatch, paid):
    _feed(monkeypatch, [_item("a", title="=HYPERLINK(1) notice"), _item("b", screened="Procedural document")])
    ingest.run_ingest(only=["bda-news"])
    store.amend("a", {"impact": "high"}, "Review", "Editor")
    p = _pack()
    assert sorted(p) == ["1-captured.csv", "2-excluded.csv", "3-source-checks.csv", "4-changes.csv", "README.txt"]
    rows = list(csv.DictReader(io.StringIO(p["1-captured.csv"])))
    assert rows[0]["Title"].startswith("'=") and rows[0]["Summary type"] == "AI summary"
    assert "Procedural document" in p["2-excluded.csv"] and "Editor" in p["4-changes.csv"] and "Complete: yes" in p["README.txt"]


def test_urs15_translated_ai_summaries_are_labelled_as_ai():
    assert evidence.summary_type("llm~") == "AI summary" and evidence.summary_type("heuristic~") == "Source wording"
