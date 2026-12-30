"""Automated checks for VigiEye's intended use: a dated, source-linked monitoring record.
Each test names the requirement (URS-xx) in docs/validation/README.md that it covers."""
import os
import tempfile

os.environ["VIGIRADAR_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("DATABASE_URL", None)

import pytest
from fastapi.testclient import TestClient

from app import articles, frameworks_data as fd, ingest, main, news_pages, official, scrapers, sources, store, takedowns

c = TestClient(main.app)


def _row(i="r1", **k):
    return {"id": i, "country": "BG", "authority": "BDA", "subject": "Signal management", "impact": "high", "title": "Test notice",
            "summary": "s", "source_url": "https://www.bda.bg/x", "published": "2026-12-01", "date": "2026-12-01", "mode": "heuristic", **k}


@pytest.fixture(autouse=True)
def clean():
    store.init()
    with store._engine.begin() as x:
        x.execute(store.updates.delete())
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
