"""
VigiEye news layer: the pharma regulatory news portal.

Three kinds of item, shown together and sorted into four sections
(Pharmacovigilance, Regulatory, Market access, Compliance) plus Industry:

  official  regulator / HTA / enforcement notices (EMA, FDA, MHRA, HMA, EC, WHO, G-BA,
            HAS, ICER, DOJ, national agencies). Stored in the existing `updates` table by
            the radar ingest and summarised in VigiEye's own words.
  company   company press releases filed with the SEC (8-K/6-K exhibits), plus European
            issuers' own releases (newsroom / wire feeds), about approvals, CHMP opinions,
            CRLs, designations, pricing, reimbursement, HTA, warning letters. Stored here
            with VigiEye's own AI summary and a link to the release.
  press     trade-press headlines (BioPharma Dive, Fierce, Endpoints, STAT...). Headline,
            publisher, date and link ONLY. No summary or text is copied.
"""
from __future__ import annotations
from . import llm_router

import hashlib
import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Column, MetaData, String, Table, Text, delete, insert, or_, select

from . import store
from .config import settings

log = logging.getLogger("vigiradar.news")
_meta = MetaData()

news = Table(
    "portal_news", _meta,
    Column("id", String(24), primary_key=True),
    Column("kind", String(10), nullable=False),          # company | press
    Column("section", String(20), nullable=False),
    Column("publisher", String(120), nullable=False),
    Column("country", String(8)),
    Column("title", Text, nullable=False),
    Column("summary", Text),                             # company only (VigiEye's words)
    Column("url", Text, nullable=False),
    Column("date", String(10), nullable=False),
    Column("company", Text),
    Column("ticker", String(16)),
    Column("tags", Text),                                # json list
    Column("ingested_at", String(40), nullable=False),
)

SECTIONS = {
    "regulatory": "Regulatory",
    "clinical-trials": "Clinical trials",
    "pharmacovigilance": "Pharmacovigilance",
    "quality": "Quality & compliance",
    "market-access": "Market access",
    "industry": "Industry",
}
SECTION_BLURB = {
    "clinical-trials": "Clinical trials legislation and practice: EU CTR and CTIS, ICH E6(R3) GCP, FDA clinical guidance, "
                       "ACT EU, inspections, and newly registered industry Phase 3 trials.",
    "pharmacovigilance": "Safety signals, PRAC recommendations, DHPCs, Drug Safety Update, MedWatch and risk minimisation.",
    "regulatory": "Approvals, CHMP opinions, FDA decisions, guidelines, designations and regulatory policy.",
    "market-access": "HTA, pricing and reimbursement: EU HTA Regulation, G-BA, HAS, NICE, ICER, IRA and payers.",
    "quality": "GMP and GDP, inspections, quality-defect recalls, warning letters, data integrity and enforcement.",
    "industry": "Deals, pipeline readouts and company news from across biotech and pharma.",
}
SECTION_ALIAS = {"compliance": "quality"}


def norm_section(s: str | None) -> str:
    s = s or "industry"
    return SECTION_ALIAS.get(s, s)

_KW = {
    "clinical-trials": ("clinical trial", "clinical-trial", "ctis", "ctr ", "regulation (eu) no 536/2014", "536/2014",
                        "good clinical practice", "gcp", "e6(r3)", "ich e6", "investigator", "trial sponsor", "sponsors",
                        "act eu", "decentralised", "decentralized", "informed consent", "ethics committee", "ide ",
                        "investigational new drug", " ind ", "clinicaltrials.gov", "trial authorisation", "trial application",
                        "first-in-human", "eu ct number", "cta ", "trial protocol"),
    "pharmacovigilance": ("pharmacovigilance", "safety signal", "signal", "prac", "dhpc", "drug safety update",
                          "adverse", "side effect", "psur", "risk management plan", "rmp", "pass ", "boxed warning",
                          "safety communication", "medwatch", "risk minimi", "contraindicat", "vigilance",
                          "suspected", "#medsafetyweek", "black box", "safety review",
                          "pharmakovigilanz", "farmacovigilanza", "pharmacovigilance", "sécurité", "seguridad"),
    "market-access": ("reimburs", "pricing", "price", "hta", "health technology assessment", "joint clinical assessment",
                      "g-ba", "iqwig", "amnog", "nutzenbewertung", "has ", "haute autorité", "nice ", "icer",
                      "payer", "formulary", "medicare negotiation", "inflation reduction act", " ira ", "rebate",
                      "cost-effectiveness", "value assessment", "market access", "tender", "eunethta", "pbm",
                      "most favored nation", "mfn", "tariff", "remboursement", "prix"),
    "quality": ("gmp", "good manufacturing", "good distribution", "gdp ", "quality defect", "recall", "field safety",
                "contaminat", "sterility", "out of specification", "batch", "lot ", "nitrosamine", "impurit",
                "qualified person", "manufacturing site", "inspection", "warning letter", "form 483", "483",
                   "enforcement", "settle", "fraud", "kickback", "false claims", "sentenced", "indicted", "pleaded",
                   "guilty", "fine", "penalt", "doj", "oig", "data integrity", "non-compliance", "noncompliance",
                   "falsified", "counterfeit", "promotion", "off-label", "sunshine", "transparency", "anti-bribery",
                   "whistleblower", "consent decree", "import alert", "compliance"),
    "regulatory": ("approv", "fda", "ema", "chmp", "opinion", "authoris", "authoriz", "guideline", "guidance",
                   "designation", "breakthrough", "fast track", "orphan", "priority review", "pdufa", "complete response",
                   "crl", "label", "indication", "submission", "bla", "nda", "maa", "clinical trial", "regulation",
                   "mhra", "commission", "variation", "biosimilar", "accelerated", "conditional", "ctis", "ich"),
}
_AUTH_SECTION = {"mhra drug safety update": "pharmacovigilance", "mhra alerts": "quality",
                 "fda medwatch": "pharmacovigilance", "g-ba": "market-access", "has": "market-access",
                 "icer": "market-access", "us department of justice": "quality"}
_SUBJECT_SECTION = {"Signal management": "pharmacovigilance", "PSUR / PBRER": "pharmacovigilance",
                    "RMP & PASS": "pharmacovigilance", "Shortages & recalls": "quality",
                    "GVP modules": "pharmacovigilance", "Market access": "market-access",
                    "Compliance & enforcement": "quality", "Falsified medicines": "quality",
                    "Labelling & SmPC": "regulatory", "Clinical trials (CTR)": "clinical-trials",
                    "Fees & guidance": "regulatory"}


def classify(title: str, text: str = "", default: str = "industry") -> str:
    t = f" {title} {text} ".lower()
    scores = {k: sum(1 for w in words if w in t) for k, words in _KW.items()}
    # title hits count double
    tl = f" {title} ".lower()
    for k, words in _KW.items():
        scores[k] += sum(1 for w in words if w in tl)
    best = max(scores, key=lambda k: (scores[k], k != "regulatory"))
    return best if scores[best] > 0 else default


# --- business beats (used by CompePharma, the pharma business portal) ---------------
BIZ_BEATS = {
    "deals": "Deals & M&A",
    "financing": "Financing",
    "launches": "Approvals & launches",
    "marketing": "Marketing & sales",
    "manufacturing": "Manufacturing & supply",
    "pricing": "Pricing & policy",
    "legal": "Legal & litigation",
    "earnings": "Earnings",
    "pipeline": "Pipeline & R&D",
    "industry": "Industry",
}
_FIN_KW = ("public offering", "underwritten offering", "private placement", "registered direct", "at-the-market",
           "ipo", "initial public offering", "series a", "series b", "series c", "series d", "seed round",
           "financing", "raises $", "raised $", "convertible notes", "senior notes", "credit facility", "term loan",
           "royalty financing", "royalty monetization", "pipe ", "warrants", "equity investment", "venture", "funding round")
_BIZ_KW = {
    "deals": ("acquire", "acquisition", "merger", "buyout", "takeover", "definitive agreement", "license agreement",
              "licensing deal", "licenses", "partnership", "collaboration", "deal", "upfront", "milestone payment",
              "divest", "spin-off", "spinoff", "joint venture", "option to", "royalty"),
    "launches": ("approv", "launch", "clearance", "authoris", "authoriz", "chmp", "pdufa", "label expansion",
                 "first patient", "available in", "commercial availability"),
    "marketing": ("marketing", "sales force", "salesforce", "promotion", "advert", "campaign", "dtc", "direct-to-consumer",
                  "commercial", "brand", "rep ", "reps", "hcp engagement", "omnichannel", "uptake", "prescri"),
    "manufacturing": ("manufactur", "plant", "facility", "site", "cdmo", "cmo", "supply", "shortage", "capacity",
                      "recall", "gmp", "warning letter", "483", "inspection", "api ", "biologics capacity", "fill-finish"),
    "pricing": ("price", "pricing", "ira", "inflation reduction act", "medicare", "medicaid", "rebate", "pbm",
                "most favored", "mfn", "tariff", "reimburs", "hta", "nice", "g-ba", "payer", "340b", "cost"),
    "legal": ("lawsuit", "sued", "court", "litigation", "patent", "settle", "verdict", "jury", "antitrust",
              "ftc", "doj", "fraud", "kickback", "class action", "injunction", "ruling", "appeal"),
    "earnings": ("quarter", "q1 ", "q2 ", "q3 ", "q4 ", "earnings", "revenue", "sales grew", "guidance", "financial results",
                 "net income", "full-year", "fiscal"),
    "pipeline": ("phase 1", "phase 2", "phase 3", "phase i", "trial", "readout", "data", "topline", "study",
                 "endpoint", "pivotal", "preclinical", "candidate"),
}


def _hit(w: str, t: str) -> bool:
    w = w.strip()
    if len(w) <= 4:      # short tokens (ira, hta, nice, cmo, 483...) must be whole words
        return re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", t) is not None
    return w in t


def biz_beat(title: str, text: str = "") -> str:
    t = f" {title} {text} ".lower()
    tl = f" {title} ".lower()
    if any(_hit(w, tl) for w in _FIN_KW) or sum(1 for w in _FIN_KW if _hit(w, t)) >= 2:
        return "financing"
    scores = {k: sum(1 for w in ws if _hit(w, t)) + 2 * sum(1 for w in ws if _hit(w, tl)) for k, ws in _BIZ_KW.items()}
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "industry"


def section_for_update(r: dict) -> str:
    a = (r.get("authority") or "").lower()
    if a in _AUTH_SECTION:
        return _AUTH_SECTION[a]
    by_kw = classify(r.get("title", ""), r.get("summary", ""), "")
    subj = _SUBJECT_SECTION.get(r.get("subject") or "", "regulatory")
    # keyword evidence beats the coarse subject, except PV subjects which are reliable
    if subj == "pharmacovigilance" and r.get("subject") in ("Signal management", "PSUR / PBRER", "RMP & PASS"):
        return subj
    if by_kw:
        return by_kw
    # no topical evidence: a source's default subject is not proof of a safety story
    return "regulatory" if subj == "pharmacovigilance" else subj


_JUNK_TITLES = re.compile(r"^(participaci[oó]n p[uú]blica|campa[nñ]as institucionales|notas informativas|"
                          r"agenda|newsletter|suscr|rss|contact|home|inicio|accueil|actualit[eé]s)\b", re.I)


def is_junk(r: dict) -> bool:
    t = (r.get("title") or "").strip()
    return len(t.split()) < 4 or bool(_JUNK_TITLES.match(t))


def init() -> None:
    _meta.create_all(store._engine)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _id(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:20]


def _upsert(row: dict) -> bool:
    with store._engine.begin() as c:
        if c.execute(select(news.c.id).where(news.c.id == row["id"])).first():
            return False
        c.execute(insert(news).values(**{**row, "ingested_at": _now()}))
    return True


# --- trade press headlines ------------------------------------------------------

PRESS_FEEDS = [
    ("biopharmadive", "BioPharma Dive", "https://www.biopharmadive.com/feeds/news/"),
    ("fiercepharma", "Fierce Pharma", "https://www.fiercepharma.com/rss/xml"),
    ("fiercebiotech", "Fierce Biotech", "https://www.fiercebiotech.com/rss/xml"),
    ("endpoints", "Endpoints News", "https://endpts.com/feed/"),
    ("statnews", "STAT", "https://www.statnews.com/feed/"),
    ("pharmatimes", "PharmaTimes", "https://pharmatimes.com/feed/"),
    ("pharmaphorum", "pharmaphorum", "https://pharmaphorum.com/rss.xml"),
    ("pmlive", "PMLiVE", "https://pmlive.com/feed/"),
    ("valueinhealth", "Value in Health (ISPOR)", "https://www.valueinhealthjournal.com/current.rss"),
]
_FORCE_SECTION = {"valueinhealth": "market-access"}

_UA = {"User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0 Safari/537.36 VigiEye/0.2 (+https://vigi-eye.com)"),
       "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"}

# STAT covers broad health policy; keep its biopharma items only
_STAT_KEEP = ("fda", "drug", "biotech", "pharma", "trial", "vaccine", "approval", "cms", "medicare", "price",
              "ema", "gene", "cell therapy", "obesity", "glp-1", "cancer")


def _date_of(entry) -> str:
    for k in ("published_parsed", "updated_parsed"):
        v = getattr(entry, k, None) or (entry.get(k) if isinstance(entry, dict) else None)
        if v:
            try:
                return date(v.tm_year, v.tm_mon, v.tm_mday).isoformat()
            except Exception:
                pass
    return date.today().isoformat()


def ingest_press(max_per_feed: int = 40) -> dict:
    import feedparser
    import httpx
    init()
    stats = {"feeds": 0, "new": 0, "errors": []}
    with httpx.Client(timeout=30, headers=_UA, follow_redirects=True) as client:
        for fid, publisher, url in PRESS_FEEDS:
            try:
                parsed = feedparser.parse(client.get(url).content)
            except Exception as e:
                stats["errors"].append(f"{fid}: {e}")
                continue
            stats["feeds"] += 1
            for e in parsed.entries[:max_per_feed]:
                title = re.sub(r"\s+", " ", (getattr(e, "title", "") or "")).strip()
                link = (getattr(e, "link", "") or "").strip()
                if not title or not link.startswith("http"):
                    continue
                desc = re.sub(r"<[^>]+>", " ", getattr(e, "summary", "") or "")
                if fid == "statnews" and not any(k in f"{title} {desc}".lower() for k in _STAT_KEEP):
                    continue
                if _upsert({"id": _id("press", link), "kind": "press",
                            "section": _FORCE_SECTION.get(fid) or classify(title, desc[:400], "industry"),
                            "publisher": publisher,
                            "country": None, "title": title[:300], "summary": None, "url": link,
                            "date": _date_of(e), "company": None, "ticker": None, "tags": None}):
                    stats["new"] += 1
    return stats


# --- ISPOR (HEOR / market access) ------------------------------------------------------

ISPOR_PAGES = ["https://www.ispor.org/", "https://www.ispor.org/heor-resources/news-top"]
_ISPOR_LINK = re.compile(r'<a[^>]+href="((?:https://www\.ispor\.org)?/heor-resources/news-top/news/view/'
                         r'(\d{4})/(\d{2})/(\d{2})/[^"]+)"[^>]*>(.*?)</a>', re.S)


def ingest_ispor() -> dict:
    """ISPOR's own HEOR news items (headline + link; ISPOR has no RSS feed)."""
    import html as _h
    import httpx
    init()
    stats = {"found": 0, "new": 0, "errors": []}
    seen = set()
    with httpx.Client(timeout=30, headers={"User-Agent": "VigiEye regulatory monitor (+https://vigi-eye.com)"},
                      follow_redirects=True) as client:
        for page in ISPOR_PAGES:
            try:
                body = client.get(page).text
            except Exception as e:
                stats["errors"].append(f"{page}: {e}")
                continue
            for href, y, m, d, inner in _ISPOR_LINK.findall(body):
                url = href if href.startswith("http") else "https://www.ispor.org" + href
                title = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
                if url in seen or len(title) < 15:
                    continue
                seen.add(url)
                stats["found"] += 1
                if _upsert({"id": _id("ispor", url), "kind": "press", "section": "market-access", "publisher": "ISPOR",
                            "country": "INT", "title": title[:300], "summary": None, "url": url,
                            "date": f"{y}-{m}-{d}", "company": None, "ticker": None, "tags": None}):
                    stats["new"] += 1
    return stats


# --- newly registered industry Phase 3 trials (ClinicalTrials.gov API v2) ------------------

CTGOV = "https://clinicaltrials.gov/api/v2/studies"


def ingest_ctgov(days: int = 7, max_items: int = 60) -> dict:
    """Industry-sponsored Phase 3 interventional studies first posted in the last `days` days."""
    from urllib.parse import urlencode
    import httpx
    init()
    since = (date.today() - timedelta(days=days)).isoformat()
    q = {"filter.advanced": f"AREA[Phase]PHASE3 AND AREA[LeadSponsorClass]INDUSTRY AND AREA[StudyType]INTERVENTIONAL "
                            f"AND AREA[StudyFirstPostDate]RANGE[{since},MAX]",
         "fields": "NCTId,BriefTitle,LeadSponsorName,Condition,Phase,StudyFirstPostDate,OverallStatus,InterventionName",
         "pageSize": str(min(max_items, 100)), "sort": "StudyFirstPostDate:desc", "format": "json"}
    r = httpx.get(f"{CTGOV}?{urlencode(q)}", timeout=40, headers={"User-Agent": "VigiEye regulatory monitor"})
    r.raise_for_status()
    studies = r.json().get("studies", []) or []
    new = 0
    for st in studies:
        ps = st.get("protocolSection", {})
        ident = ps.get("identificationModule", {})
        nct = ident.get("nctId")
        title = ident.get("briefTitle") or ""
        sponsor = (ps.get("sponsorCollaboratorsModule", {}).get("leadSponsor") or {}).get("name", "")
        conds = ", ".join((ps.get("conditionsModule", {}).get("conditions") or [])[:3])
        posted = (ps.get("statusModule", {}).get("studyFirstPostDateStruct") or {}).get("date", "")[:10] or date.today().isoformat()
        interv = ", ".join(i.get("name", "") for i in (ps.get("armsInterventionsModule", {}).get("interventions") or [])[:3])
        if not nct or not title:
            continue
        if _upsert({"id": _id("ctgov", nct), "kind": "trial", "section": "clinical-trials", "publisher": "ClinicalTrials.gov",
                    "country": "US", "title": f"New Phase 3 trial: {title}"[:300],
                    "summary": f"{sponsor}. Condition: {conds or 'n/a'}. Intervention: {interv or 'n/a'}. {nct}.",
                    "url": f"https://clinicaltrials.gov/study/{nct}", "date": posted, "company": sponsor, "ticker": None,
                    "tags": None}):
            new += 1
    return {"studies": len(studies), "new": new}


# --- company announcements from SEC filings -----------------------------------------

SEC_FTS = "https://efts.sec.gov/LATEST/search-index"
_SEC_QUERIES = ['"FDA approval"', '"approved by the U.S. Food and Drug Administration"', '"Complete Response Letter"',
                '"CHMP"', '"European Commission" approval', '"marketing authorisation"', '"Breakthrough Therapy designation"',
                '"Fast Track designation"', '"Orphan Drug Designation"', '"Priority Review"', '"accelerated approval"',
                '"clinical hold"', '"warning letter"', '"Form 483"', '"reimbursement" FDA', '"label expansion"',
                '"Refuse to File"', '"Advisory Committee"',
                # market access: pricing, reimbursement, HTA and coverage decisions announced by companies
                '"reimbursement decision"', '"reimbursement approval"', '"pricing and reimbursement"',
                '"National Institute for Health and Care Excellence"', '"NICE" recommends',
                '"Scottish Medicines Consortium"', '"G-BA"', '"added benefit" AMNOG',
                '"Haute Autorité de Santé"', '"Joint Clinical Assessment"', '"AIFA" reimbursement',
                '"PBAC"', '"Canada\'s Drug Agency"', '"pCPA"', '"CADTH"',
                '"New Technology Add-on Payment"', '"Transitional Pass-Through"', '"National Coverage Determination"',
                '"permanent J-code"', '"Medicare coverage"', '"formulary" coverage', '"Medicare Drug Price Negotiation"',
                # business side (for CompePharma): deals, launches, manufacturing
                '"definitive agreement" pharmaceutical', '"license agreement" pharmaceutical', '"commercial launch"',
                '"manufacturing facility"', '"acquisition" biopharmaceutical',
                # financing (CompePharma only)
                '"underwritten public offering" biopharmaceutical', '"private placement" pharmaceutical',
                '"initial public offering" biopharmaceutical', '"Series B" financing therapeutics',
                '"credit facility" pharmaceutical', '"royalty" "financing agreement"', '"registered direct offering"']

_CO_PROMPT = """Below is a press release a pharma/biotech company issued (SEC filing or its own news release). Write a short news brief
for regulatory, pharmacovigilance, market-access and compliance professionals.

Return ONLY JSON: {{"headline":"factual news headline, max 110 chars, in your own words",
"summary":"2-3 sentences in your own words: what happened, product and indication, regulator/body, date",
"section":"one of pharmacovigilance|regulatory|clinical-trials|market-access|quality|industry; use market-access
whenever the main news is a pricing, reimbursement, HTA or coverage outcome (NICE, SMC, G-BA/AMNOG, HAS, AIFA, EU JCA,
PBAC, Canada's Drug Agency/pCPA, CMS coverage, NTAP, pass-through, J-code, Medicare negotiation, payer or formulary
decisions, national reimbursement or price listing), even if the release also mentions an approval",
"financing":true if the release is mainly about raising money (IPO, public or registered offering, private placement,
venture round, loan, credit facility, royalty financing), else false,
"newsworthy":true or false (false only for executive/board appointments, conference-presentation notices and
investor-event announcements; financings, deals, launches, approvals, manufacturing, pricing, legal and earnings
ARE newsworthy)}}.
Use only facts in the text. Do not copy sentences from it.

TEXT:
{text}"""


def _ai_brief(text: str) -> dict | None:
    if not settings.anthropic_api_key:
        return None
    try:
        import anthropic
        client = llm_router.client(settings.anthropic_api_key)
        msg = client.messages.create(model=settings.anthropic_model, max_tokens=500,
                                     messages=[{"role": "user", "content": _CO_PROMPT.format(text=text[:9000])}])
        raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        return json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    except Exception as e:
        log.warning("[news] AI brief failed: %s", e)
        return None


def ingest_company(days: int = 4, max_docs: int = 80) -> dict:
    """Company press releases (8-K EX-99) mentioning regulatory events, last `days` days."""
    from urllib.parse import urlencode
    from . import portal_data as pd
    init()
    start = (date.today() - timedelta(days=days)).isoformat()
    end = date.today().isoformat()
    hits = {}
    errors = []
    for q in _SEC_QUERIES:
        try:
            qs = urlencode({"q": q, "forms": "8-K,6-K", "dateRange": "custom", "startdt": start, "enddt": end})
            j = pd._http_get(f"{SEC_FTS}?{qs}", timeout=60).json()
            for h in (j.get("hits") or {}).get("hits") or []:
                src_ = h["_source"]
                desc_ = f'{src_.get("file_description") or ""} {h["_id"]}'.lower()
                if (src_.get("file_type") or "").upper().startswith("EX-99") and \
                        not any(x in desc_ for x in ("presentation", "deck", "slides")):
                    hits[h["_id"]] = h
        except Exception as e:
            errors.append(f"{q}: {e}")
        time.sleep(0.25)
    stats = {"hits": len(hits), "new": 0, "skipped": 0, "not_newsworthy": 0, "ai": bool(settings.anthropic_api_key),
             "errors": errors}
    with store._engine.connect() as c:
        have = {r[0] for r in c.execute(select(news.c.id).where(news.c.kind.in_(["company", "skip"])))}
    done = 0
    for hid, h in sorted(hits.items(), key=lambda kv: kv[1]["_source"].get("file_date", ""), reverse=True):
        nid = _id("co", hid)
        if nid in have:
            stats["skipped"] += 1
            continue
        if done >= max_docs:
            break
        src = h["_source"]
        try:
            adsh, fn = hid.split(":", 1)
            cik = (src.get("ciks") or ["0"])[0].lstrip("0")
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fn}"
            text = pd.clean_exhibit(pd._html_text(pd._http_get(url, timeout=60).text))
        except Exception as e:
            stats["errors"].append(f"{hid}: {e}")
            continue
        done += 1
        time.sleep(0.15)
        disp = (src.get("display_names") or [""])[0]
        cm = re.match(r"^(.*?)\s*\(([A-Z0-9.\-, ]+)\)\s*\(CIK", disp)
        company = (cm.group(1) if cm else disp.split("(CIK")[0]).strip()
        company = company.title() if company.isupper() else company
        ticker = cm.group(2).split(",")[0].strip() if cm else ""
        headline = pd.extract_headline(text)
        brief = _ai_brief(text)
        if brief is not None and not brief.get("newsworthy", True):
            stats["not_newsworthy"] += 1
            with store._engine.begin() as c:   # remember it so it isn't fetched again
                c.execute(insert(news).values(id=nid, kind="skip", section="industry", publisher=company,
                                              title=headline[:300] or "-", url=url, date=src.get("file_date", end),
                                              ingested_at=_now()))
            continue
        if brief:
            title = (brief.get("headline") or headline)[:300]
            summary = (brief.get("summary") or "")[:900]
            section = norm_section(brief.get("section"))
            section = section if section in SECTIONS else classify(headline, text[:1500])
        else:
            # no AI: only clean headlines that clearly announce a regulatory event
            title, summary, section = headline[:300], None, classify(headline, text[:1500])
            hl = headline.lower()
            if (len(headline) < 30 or "contact" in hl or "financial results" in hl or "quarter" in hl
                    or not re.search(r"fda|approv|chmp|pdufa|designation|ema\b|european commission|"
                                     r"marketing authori[sz]ation|complete response|clinical hold|warning letter|"
                                     r"reimburse|priority review|breakthrough|fast track|orphan|nice\b|g-ba|"
                                     r"\bhta\b|coverage|pricing|ntap|pass-through|j-code|formulary", hl)):
                with store._engine.begin() as c:
                    c.execute(insert(news).values(id=nid, kind="skip", section="industry", publisher=company,
                                                  title=headline[:300] or "-", url=url,
                                                  date=src.get("file_date", end), ingested_at=_now()))
                stats["not_newsworthy"] += 1
                continue
        if not title:
            continue
        is_fin = bool(brief and brief.get("financing")) or biz_beat(title, "") == "financing"
        _upsert({"id": nid, "kind": "company", "section": "industry" if is_fin else section, "publisher": company,
                 "country": None if "6-K" in str(src.get("form") or src.get("root_forms") or "") else "US",
                 "title": title, "summary": summary, "url": url, "date": src.get("file_date", end),
                 "company": company, "ticker": ticker, "tags": json.dumps(["financing"]) if is_fin else None})
        stats["new"] += 1
    return stats


# --- queries --------------------------------------------------------------------

def latest(section: str | None = None, kinds: list[str] | None = None, limit: int = 30, since: str | None = None,
           offset: int = 0) -> list[dict]:
    init()
    s = select(news).where(news.c.kind != "skip")
    if section:
        s = s.where(news.c.section == section)
    if kinds:
        s = s.where(news.c.kind.in_(kinds))
    if since:
        s = s.where(news.c.date >= since)
    s = s.order_by(news.c.date.desc(), news.c.ingested_at.desc()).offset(offset).limit(limit)
    with store._engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(s)]


def get(nid: str) -> dict | None:
    init()
    with store._engine.connect() as c:
        r = c.execute(select(news).where(news.c.id == nid)).first()
        return dict(r._mapping) if r else None


# --- company releases outside the SEC (European issuers) -----------------------------------
# Many European companies (Roche, Ipsen, Zealand, Ascendis, Pharming...) never file with the SEC, so their
# pricing, reimbursement and HTA announcements were missed. These are the companies' own releases, read from
# their newsroom or the wire they publish on. `eu_only` keeps just European datelines on general wire feeds,
# because US issuers on those wires are already covered by their 8-K filings.
EU_RELEASE_FEEDS = [
    # (id, label, url, eu_only)
    ("gnw-pharma", "GlobeNewswire", "https://www.globenewswire.com/RssFeed/industry/4577-Pharmaceuticals/"
     "feedTitle/GlobeNewswire%20-%20Industry%20News%20on%20Pharmaceuticals", True),
    ("gnw-biotech", "GlobeNewswire", "https://www.globenewswire.com/RssFeed/industry/4573-Biotechnology/"
     "feedTitle/GlobeNewswire%20-%20Industry%20News%20on%20Biotechnology", True),
    ("gnw-reimb", "GlobeNewswire", "https://www.globenewswire.com/RssFeed/keyword/reimbursement", False),
    ("roche", "Roche", "https://www.roche.com/med_news_xml.xml", False),
]
_EU_PLACES = ("austria", "belgium", "bulgaria", "croatia", "cyprus", "czech", "denmark", "estonia", "finland",
              "france", "germany", "greece", "hungary", "ireland", "italy", "latvia", "lithuania", "luxembourg",
              "malta", "netherlands", "poland", "portugal", "romania", "slovakia", "slovenia", "spain", "sweden",
              "norway", "switzerland", "united kingdom", "england", "scotland", "iceland", "serbia",
              "copenhagen", "bagsv", "paris", "lyon", "munich", "berlin", "frankfurt", "darmstadt", "basel", "zurich",
              "geneva", "lausanne", "amsterdam", "leiden", "utrecht", "brussels", "mechelen", "ghent", "stockholm",
              "gothenburg", "uppsala", "lund", "helsinki", "turku", "oslo", "madrid", "barcelona", "milan", "rome",
              "dublin", "london", "cambridge, uk", "oxford", "vienna", "warsaw", "budapest", "athens", "lisbon",
              "hellerup", "hørsholm", "horsholm", "aarhus", "odense", "marseille", "nantes", "strasbourg")
_SKIP_TITLE = re.compile(r"(to (present|participate|host|report|announce) |investor (conference|event)|fireside|"
                         r"webcast|conference call|capital markets day|annual general|general meeting|"
                         r"managers'? transactions|insider|share buy-?back|transactions in own shares|"
                         r"financial calendar|total number of (shares|voting)|major shareholder|"
                         r"notification of|transparency notification|disclosure in|ex[- ]dividend|bond issue|"
                         r"nomination committee|changes to the board)", re.I)


def _is_european(text: str) -> bool:
    head = (text or "")[:260].lower()
    dl = head.split("(globe newswire)")[0] if "(globe newswire)" in head else head[:140]
    return any(p in dl for p in _EU_PLACES)


# Newsrooms without a usable RSS feed: read the company's own release list.
_HTML = {**_UA, "Accept": "text/html,application/xhtml+xml,application/json,*/*"}
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                       "nov", "dec"), 1)}


def _parse_day(s: str, dmy: bool = True) -> str:
    """'19 Oct 2026', '10 November, 2026', 'October 16, 2026', '12/11/2026' (d/m/y) or ISO -> YYYY-MM-DD."""
    s = (s or "").strip()
    try:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*,?\s+(\d{4})", s)
        if m and m[2].lower() in _MONTHS:
            return date(int(m[3]), _MONTHS[m[2].lower()], int(m[1])).isoformat()
        m = re.search(r"([A-Za-z]{3})[a-z]*\s+(\d{1,2}),?\s+(\d{4})", s)
        if m and m[1].lower() in _MONTHS:
            return date(int(m[3]), _MONTHS[m[1].lower()], int(m[2])).isoformat()
        m = re.search(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", s)
        if m:
            a, b = int(m[1]), int(m[2])
            return date(int(m[3]), b, a).isoformat() if dmy else date(int(m[3]), a, b).isoformat()
    except ValueError:
        pass
    return date.today().isoformat()


def _ucb(body: str) -> list[dict]:
    # Each teaser holds its own date and title just before its link; the featured top item has neither,
    # so date/title are only taken from the teaser itself and otherwise read from the release page.
    out, seen, prev = [], set(), 0
    for m in re.finditer(r'href="(/newsroom/press-releases/article/[^"#?]+)"', body):
        win = body[max(prev, m.start() - 1600): m.start()]
        prev = m.end()
        if m[1] in seen:
            continue
        seen.add(m[1])
        d = re.findall(r'class="created">([^<]+)</div>', win)
        t = re.findall(r'teaser--title">(.*?)</span>', win, re.S)
        out.append({"date": _parse_day(d[-1]) if d else None, "title": t[-1] if t else "",
                    "url": "https://www.ucb.com" + m[1]})
    return out


def _lundbeck(body: str) -> list[dict]:
    out = []
    for m in re.finditer(r'cmp-latestnews__meta-item">([^<]+)</span>.*?<a href="(https://news\.cision\.com/[^"]+)"'
                         r'[^>]*cmp-latestnews__title[^>]*>(.*?)</a>', body, re.S):
        out.append({"date": _parse_day(m[1]), "title": m[3], "url": m[2]})
    return out


def _richter(body: str) -> list[dict]:
    out = []
    for blk in (json.loads(body).get("Blocks") or []):
        for it in blk.get("Items") or []:
            if it.get("Title") and it.get("ItemUrl"):
                out.append({"date": _parse_day(it.get("NewsDate") or ""), "title": it["Title"],
                            "url": "https://www.gedeonrichter.com" + it["ItemUrl"], "lead": it.get("Lead") or ""})
    return out


NEWSROOMS = [
    # (id, company, list url, parser)
    ("ucb", "UCB", "https://www.ucb.com/newsroom/press-releases", _ucb),
    ("lundbeck", "H. Lundbeck A/S", "https://www.lundbeck.com/global/investors/releases", _lundbeck),
    ("richter", "Gedeon Richter", "https://www.gedeonrichter.com/api/HQ/news/getnewslistitems/"
     "deed288b-33e7-4756-849a-ff52066d6f02?Page=1&MaxCount=12&IsDescending=true&Year=0&SiteName=&DatabaseName="
     "&SC_LANG=en&sc_site=HQ", _richter),
]


def _release_candidates(stats: dict, max_per_feed: int):
    """Yield uniform release records from the wire/newsroom feeds and the scraped newsrooms."""
    import feedparser
    from . import portal_data as pd
    for fid, label, url, eu_only in EU_RELEASE_FEEDS:
        try:
            parsed = feedparser.parse(pd._http_get(url, timeout=40, headers=_UA).content)
        except Exception as e:
            stats["errors"].append(f"{fid}: {e}")
            continue
        stats["feeds"] += 1
        for e in parsed.entries[:max_per_feed]:
            contrib = (e.get("contributors") or [{}])[0].get("name") if hasattr(e, "get") else ""
            yield {"src": fid, "title": getattr(e, "title", "") or "", "url": (getattr(e, "link", "") or "").strip(),
                   "date": _date_of(e),
                   "text": pd._html_text(getattr(e, "summary", "") or getattr(e, "description", "") or ""),
                   "company": contrib or getattr(e, "dc_contributor", "") or getattr(e, "author", "") or label,
                   "lang": (getattr(e, "language", "") or getattr(e, "dc_language", "") or "en").lower(),
                   "eu_only": eu_only}
    for rid, company, url, parse in NEWSROOMS:
        try:
            items = parse(pd._http_get(url, timeout=40, headers=_HTML).text)
        except Exception as e:
            stats["errors"].append(f"{rid}: {e}")
            continue
        stats["feeds"] += 1
        if not items:
            stats["errors"].append(f"{rid}: no releases found (page layout changed?)")
        for it in items[:max_per_feed]:
            yield {"src": rid, "title": pd._html_text(it["title"] or ""), "url": it["url"], "date": it["date"],
                   "text": it.get("lead") or "", "company": company, "lang": "en", "eu_only": False}


def ingest_eu_releases(max_per_feed: int = 40, max_docs: int = 40) -> dict:
    from . import portal_data as pd
    init()
    stats = {"feeds": 0, "items": 0, "new": 0, "skipped": 0, "not_newsworthy": 0, "errors": []}
    with store._engine.connect() as c:
        have = {r[0] for r in c.execute(select(news.c.id).where(news.c.kind.in_(["company", "skip"])))}
    done = 0
    for r in _release_candidates(stats, max_per_feed):
        title = re.sub(r"\s+", " ", r["title"] or "").strip()
        link = r["url"]
        if not link.startswith("http"):
            continue
        stats["items"] += 1
        nid = _id("eu", link)
        if nid in have:
            continue
        have.add(nid)
        company = (r["company"] or "").strip()[:120]
        page = None
        if not title or not r["date"]:      # listing gave no title/date: read them from the release page
            try:
                page = pd._http_get(link, timeout=40, headers=_HTML).text
            except Exception as ex:
                stats["errors"].append(f"{r['src']}: {ex}")
                continue
            if not title:
                m = re.search(r'property="og:title"\s+content="([^"]+)"', page) or re.search(r"<title>([^<]+)", page)
                title = re.sub(r"\s*\|\s*[^|]{1,40}$", "", pd._html_text(m[1])).strip() if m else ""
            if not r["date"]:
                body = pd._html_text(page)
                m = re.search(r"\b(\d{1,2}\s+[A-Z][a-z]+,?\s+20\d\d|[A-Z][a-z]+\s+\d{1,2},\s+20\d\d)\b", body)
                r["date"] = _parse_day(m[1]) if m else date.today().isoformat()
        if not title:
            continue
        if r["date"] < (date.today() - timedelta(days=21)).isoformat():   # no back-filling old releases
            stats["skipped"] += 1
            continue
        if (_SKIP_TITLE.search(title) or not re.search(r"[A-Za-z]{3}", title) or not r["lang"].startswith("en")
                or (r["eu_only"] and not _is_european(r["text"]))):
            stats["skipped"] += 1
            continue
        if done >= max_docs:
            continue
        text = r["text"]
        if len(text) < 600:      # short teaser: read the release itself
            try:
                page = page or pd._http_get(link, timeout=40, headers=_HTML).text
                text = pd._html_text(page)[:12000]
            except Exception as ex:
                stats["errors"].append(f"{r['src']}: {ex}")
        done += 1
        day = r["date"]
        brief = _ai_brief(f"{title}\n\n{text}")
        if brief is None:
            hl = title.lower()
            ok = re.search(r"approv|chmp|reimburse|pricing|nice\b|g-ba|\bhta\b|coverage|recommend|"
                           r"marketing authori[sz]ation|complete response|designation|recall|ntap", hl)
            brief = {"headline": title, "summary": None, "section": classify(title, text[:1500]),
                     "newsworthy": bool(ok), "financing": False}
        if not brief.get("newsworthy", True):
            stats["not_newsworthy"] += 1
            with store._engine.begin() as c:
                c.execute(insert(news).values(id=nid, kind="skip", section="industry", publisher=company,
                                              title=title[:300], url=link, date=day, ingested_at=_now()))
            continue
        section = norm_section(brief.get("section"))
        section = section if section in SECTIONS else classify(title, text[:1500])
        is_fin = bool(brief.get("financing")) or biz_beat(title, "") == "financing"
        if _upsert({"id": nid, "kind": "company", "section": "industry" if is_fin else section,
                    "publisher": company, "country": None,
                    "title": (brief.get("headline") or title)[:300],
                    "summary": (brief.get("summary") or None) and brief["summary"][:900],
                    "url": link, "date": day, "company": company, "ticker": None,
                    "tags": json.dumps(["financing"]) if is_fin else None}):
            stats["new"] += 1
    return stats


def run_all() -> dict:
    out = {}
    # Trade press and ISPOR are no longer ingested or shown (owner's rule: VigiEye writes every story itself and
    # links only official sources). Existing rows are retired.
    try:
        from sqlalchemy import update as _upd
        with store._engine.begin() as c:
            c.execute(_upd(news).where(news.c.kind == "press").values(kind="skip"))
    except Exception:
        log.exception("retiring press rows failed")
    for name, fn in (("ctgov", ingest_ctgov), ("company", ingest_company), ("eu_releases", ingest_eu_releases)):
        t0 = time.time()
        try:
            out[name] = fn()
        except Exception as e:
            log.exception("news ingest %s failed", name)
            out[name] = {"error": f"{type(e).__name__}: {e}"}
        out[name]["seconds"] = round(time.time() - t0, 1)
    return out
