"""Reference pages: /countries, /countries/{code}, /market-access, /legislation and /frameworks.
Content lives in frameworks_data.py, where every fact names its source."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from . import frameworks_data as fd
from . import portal_pages as pp

router = APIRouter()
_e, _fmt = pp._e, pp._fmt

_CSS = """<style>
main.fw{padding-top:26px;padding-bottom:40px}.fw h1{font:800 36px/1.12 Georgia,'Times New Roman',serif;letter-spacing:-.01em}
.fw .lead{color:var(--mut);font-size:17.5px;max-width:720px;margin-top:8px}
.fw h2{font-size:21px;margin:34px 0 12px}.fw h2:first-child{margin-top:0}
.fw-rev{font-size:13px;color:var(--mut);margin-top:10px}
.cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.ccard{display:block;border:1px solid var(--line);border-radius:10px;padding:14px 16px;color:var(--ink);background:var(--bg)}
.ccard:hover,.ccard:focus-visible{border-color:var(--accent);text-decoration:none}
.ccard b{font-size:16.5px}.ccard p{font-size:13.5px;color:var(--mut);line-height:1.45;margin-top:4px}
.st{display:inline-block;font-size:12px;font-weight:600;border-radius:6px;padding:2px 8px;margin-top:9px;background:var(--soft);color:var(--mut)}
.st.ok{background:var(--lobg);color:var(--lo)}.st.warn{background:var(--mdbg);color:var(--md)}
.fbar{display:flex;gap:10px;flex-wrap:wrap;margin:20px 0 14px}
.fbar input,.fbar select{font:inherit;font-size:16px;padding:10px 12px;border:1px solid var(--line);border-radius:9px;background:var(--bg);color:var(--ink);min-height:44px}
.fbar input{flex:1;min-width:200px}
.tl{list-style:none;padding:0}.tl li{display:grid;grid-template-columns:170px 1fr;gap:4px 20px;padding:14px 0;border-top:1px solid var(--line)}
.tl .d{font-weight:700}.tl .next .d{color:var(--md)}.tl .done .d{color:var(--lo)}.tl p{color:var(--mut);font-size:15px}
@media(max-width:640px){.tl li{grid-template-columns:1fr}.fw h1{font-size:28px}}
.facts{display:grid;grid-template-columns:190px 1fr;border-top:1px solid var(--line)}
.facts dt,.facts dd{padding:12px 0;border-bottom:1px solid var(--line)}.facts dt{font-weight:700;padding-right:16px}
@media(max-width:640px){.facts{grid-template-columns:1fr}.facts dt{border-bottom:0;padding-bottom:0}.facts dd{padding-top:2px}}
.src{font-size:12.5px;color:var(--mut)}.src a{color:var(--mut);text-decoration:underline}
.tw{overflow-x:auto;border:1px solid var(--line);border-radius:10px}.tw table{width:100%;border-collapse:collapse;font-size:14.5px;min-width:640px}
.tw th,.tw td{text-align:left;padding:11px 14px;border-bottom:1px solid var(--line);vertical-align:top}.tw tr:last-child td{border-bottom:0}
.tw th{background:var(--soft);font-size:13px}
.warnbox{background:var(--mdbg);border-radius:10px;padding:14px 16px;font-size:15px;margin:0 0 6px}
.two{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:40px}.two>div{min-width:0}@media(max-width:900px){.two{grid-template-columns:minmax(0,1fr);gap:0}}
.steps{padding-left:20px}.steps li{margin:8px 0}
.start{padding:26px 0}.start .cgrid{grid-template-columns:repeat(4,minmax(0,1fr))}
@media(max-width:900px){.start .cgrid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:480px){.start .cgrid{grid-template-columns:1fr}}
</style>"""

_DISC = ("Reference information, not legal advice. Laws, codes and limits change: check the linked source, and the national "
         "code or authority, before you act.")


def _src(key: str) -> str:
    t, u = fd.SOURCES[key]
    return f'<div class="src">Source: <a href="{_e(u)}" target="_blank" rel="noopener">{_e(t)}</a></div>'


def _rev() -> str:
    return f'<p class="fw-rev">Content reviewed {_e(_fmt(fd.REVIEWED))}</p>'


def _render(title, desc, path, active, body):
    from . import news_pages as np_
    return np_._page(title, desc, path, f'{_CSS}{np_._ticker()}{np_._secbar(active)}<main class="wrap fw">{body}'
                                        f'<p class="note" style="margin-top:34px">{_DISC}</p></main>')


def _timeline(rows) -> str:
    return '<ul class="tl">' + "".join(
        f'<li class="{c}"><span class="d">{_e(d)}</span><div><b>{_e(h)}</b><p>{_e(t)}</p>{_src(s)}</div></li>' for d, c, h, t, s in rows) + "</ul>"


def _facts(rows) -> str:
    return '<dl class="facts">' + "".join(f"<dt>{_e(a)}</dt><dd>{_e(t)}{_src(s)}</dd>" for a, t, s in rows) + "</dl>"


def _live_countries() -> dict[str, int]:
    """How many configured news sources each country has (configuration, not a health check)."""
    from .scrapers import SCRAPERS
    from .sources import SOURCES
    n: dict[str, int] = {}
    for s in [*SOURCES, *SCRAPERS]:
        n[s.country] = n.get(s.country, 0) + 1
    return n


def _status(code: str, live: dict) -> tuple[str, str]:
    if live.get(code):
        return "ok", "News source set up"
    if code == "CY":
        return "warn", "Manual watch"
    return "", "No news source yet"


def _columns(section: str, words: tuple = ()) -> str:
    from . import news_pages as np_
    from .articles import list_articles
    arts = [a for a in list_articles(60, "opinion") if a.get("section") == section or any(w in a["slug"] for w in words)][:3]
    return "".join(f'<div style="padding:12px 0;border-top:1px solid var(--line)">{np_.article_card(a)}</div>' for a in arts)


def _news(section: str | None = None, country: str | None = None, n: int = 8) -> str:
    from . import news_pages as np_
    rows = [r for r in np_.stream(section=section, limit=900) if not country or r.get("country") == country][:n]
    return "".join(np_.river_item(r) for r in rows)


def start_here() -> str:
    cards = [("/countries", "Look up a country", "Agency, pricing, reimbursement and code limits for 31 countries."),
             ("/legislation", "Track the new EU pharma law", "What applies now, what starts in June 2027 and what waits until 2028."),
             ("/market-access", "Plan market access", "Joint HTA dates, national pricing routes and the latest decisions."),
             ("/frameworks", "Check a compliance rule", "The EFPIA Code by topic, with national hospitality limits.")]
    return (f'{_CSS}<section class="band start"><div class="wrap"><div class="cgrid">' + "".join(
        f'<a class="ccard" href="{h}"><b>{_e(t)}</b><p>{_e(d)}</p></a>' for h, t, d in cards) + "</div></div></section>")


def access_teaser() -> str:
    return (f'{_CSS}<div class="cgrid" style="margin:16px 0 22px">'
            '<a class="ccard" href="/market-access"><b>Market access hub</b><p>Joint HTA timeline and pricing routes by country.</p></a>'
            '<a class="ccard" href="/countries"><b>Country profiles</b><p>Who sets the price, who reimburses and under which law.</p></a></div>')


@router.get("/countries", response_class=HTMLResponse, include_in_schema=False)
def countries():
    live = _live_countries()
    cards = ""
    for code, c in sorted(fd.COUNTRIES.items(), key=lambda kv: kv[1]["name"]):
        cls, lab = _status(code, live)
        rev = "access" if code in fd.ACCESS else ""
        cards += (f'<a class="ccard" href="/countries/{code.lower()}" data-t="{_e((c["name"] + " " + c["agency"] + " " + c["assoc"]).lower())}" '
                  f'data-s="{cls or "none"} {rev}"><b>{c["flag"]} {_e(c["name"])}</b><p>{_e(c["agency"])}</p><span class="st {cls}">{lab}</span></a>')
    body = f"""<h1>Country profiles</h1><p class="lead">Who regulates, who sets the price, who reimburses and which industry code applies.</p>{_rev()}
<div class="fbar"><input id="cq" type="search" placeholder="Search country, agency or association" aria-label="Search countries">
<select id="cs" aria-label="Show"><option value="">All countries</option><option value="access">With market access facts</option>
<option value="ok">With a news source</option><option value="none">No news source yet</option></select></div>
<div class="cgrid" id="cg">{cards}</div><p class="note" id="cn" hidden>No country matches. Clear the search to see all.</p>
<script>(function(){{const q=document.getElementById('cq'),s=document.getElementById('cs'),n=document.getElementById('cn');
function f(){{let k=0;const v=q.value.trim().toLowerCase();document.querySelectorAll('#cg .ccard').forEach(e=>{{
const ok=(!v||e.dataset.t.includes(v))&&(!s.value||e.dataset.s.split(' ').includes(s.value));e.style.display=ok?'':'none';if(ok)k++;}});n.hidden=k>0;}}
q.addEventListener('input',f);s.addEventListener('change',f);}})();</script>"""
    return _render("Pharma country profiles: agencies, pricing, reimbursement and codes | VigiEye",
                   "Medicines agencies, pricing and reimbursement routes, EFPIA associations and hospitality limits for 31 European countries.",
                   "/countries", "countries", body)


@router.get("/countries/{code}", include_in_schema=False)
def country(code: str):
    cc = code.upper()
    c = fd.COUNTRIES.get(cc)
    if not c:
        raise HTTPException(404)
    if code != code.lower():
        return RedirectResponse(f"/countries/{code.lower()}", status_code=301)
    cls, lab = _status(cc, _live_countries())
    acc = fd.ACCESS.get(cc)
    acc_html = _facts(acc) if acc else ('<p>Not yet reviewed. We publish pricing and reimbursement facts only after checking them against a source.</p>')
    limit = _e(c["meal"]) or "Several figures or none listed. See the scorecard."
    kind = "full member" if c["status"] == "F" else "affiliate member"
    eu = "" if cc in ("CH", "UK") else ('<h2>EU rules that apply here</h2><p>The <a href="/legislation">new EU pharmaceutical legislation</a> and the '
                                        '<a href="/market-access">joint HTA timeline</a>' + (", as taken over through the EEA Agreement.</p>" if cc in ("NO", "IS") else ".</p>"))
    watch = ""
    if cc == "CY":
        rows = "".join(f'<li><span class="d">{_e(_fmt(d))}</span><div><b>{_e(t)}</b><p>{_e(x)}</p><div class="src">{_e(w)} · not confirmed on the official page</div></div></li>'
                       for d, w, t, x in fd.CYPRUS_WATCH)
        watch = f"""<h2>Cyprus watch</h2><p class="warnbox"><b>Reported, not confirmed.</b> The Cyprus authorities offer no feed we can read, so these items come
from a manual watch of public reports. Confirm each one with the Pharmaceutical Services or the HIO. They are not part of the VigiEye monitoring record.</p>
<ul class="tl">{rows}</ul><p style="margin-top:12px"><a href="https://www.gov.cy/moh-phs/news/" target="_blank" rel="noopener">Pharmaceutical Services news</a> ·
<a href="https://www.gesy.org.cy" target="_blank" rel="noopener">HIO / GeSY</a></p>"""
    news = _news(country=cc)
    body = f"""<p class="src"><a href="/countries">All countries</a></p><h1>{c["flag"]} {_e(c["name"])}</h1>
<p class="lead">{_e(c["agency"])} <span class="st {cls}">{lab}</span></p>{_rev()}<div class="two" style="margin-top:26px"><div>
<h2>Pricing, reimbursement and national law</h2>{acc_html}{watch}
{f'<h2>Latest from {_e(c["name"])}</h2>{news}' if news else ""}</div><div>
<h2>Regulator</h2><p><a href="{_e(c["agency_url"])}" target="_blank" rel="noopener">{_e(c["agency"])}</a></p>
<h2>Industry code</h2><p>{_e(c["assoc"])}, {kind} of EFPIA. Its national code applies alongside national law.</p>{_src("efpia-members")}
<h2>Hospitality limit per person</h2><p>{limit}</p>{_src("efpia-meals")}{eu}</div></div>"""
    return _render(f"{c['name']}: medicines regulation, pricing and compliance | VigiEye",
                   f"{c['name']} pharma profile: {c['agency']}, pricing and reimbursement, EFPIA code and latest regulatory news.",
                   f"/countries/{cc.lower()}", "countries", body)


@router.get("/market-access", response_class=HTMLResponse, include_in_schema=False)
def market_access():
    def cell(code, label):
        return next((t for a, t, _ in fd.ACCESS[code] if a == label), "")
    rows = ""
    for code in sorted((k for k in fd.ACCESS if len(fd.ACCESS[k]) > 1), key=lambda k: fd.COUNTRIES[k]["name"]):
        c = fd.COUNTRIES[code]
        rows += (f'<tr><td><a href="/countries/{code.lower()}">{c["flag"]} {_e(c["name"])}</a></td><td>{_e(cell(code, "Who sets prices") or cell(code, "Pricing method") or "Not yet reviewed")}</td>'
                 f'<td>{_e(cell(code, "Who reimburses") or cell(code, "HTA") or "Not yet reviewed")}</td></tr>')
    news = _news("market-access")
    body = f"""<h1>Market access hub</h1><p class="lead">Joint HTA dates, national pricing routes and the latest pricing and reimbursement news.</p>{_rev()}
<div class="two" style="margin-top:26px"><div><h2>EU joint clinical assessment</h2>{_timeline(fd.HTA_TIMELINE)}
<h2>Pricing and reimbursement routes</h2><div class="tw"><table><thead><tr><th>Country</th><th>Pricing</th><th>Reimbursement or HTA</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">Sources are on each country page. Other countries are added once checked. <a href="/countries">See all countries</a>.</p>
{f'<h2>Latest market access news</h2>{news}<p><a href="/news/market-access">All market access news</a></p>' if news else ""}</div>
<div><h2>Prepare a joint assessment</h2><ol class="steps"><li>Check whether and when your product comes into scope.</li><li>Ask affiliates which comparators and outcomes national payers will expect.</li>
<li>Review the trial against those questions before the protocol is final.</li><li>Decide early on indirect comparisons and registry data.</li><li>Plan the national dossiers in parallel. Price decisions stay national.</li></ol>
<h2>Opinion</h2>{_columns("market-access")}</div></div>"""
    return _render("Market access hub: EU HTA timeline, pricing and reimbursement | VigiEye",
                   "EU joint clinical assessment dates, national pricing and reimbursement routes, and market access news.", "/market-access", "market-access", body)


@router.get("/legislation", response_class=HTMLResponse, include_in_schema=False)
def legislation():
    body = f"""<h1>The new EU pharmaceutical legislation</h1><p class="lead">Regulation (EU) 2026/2648 and Directive (EU) 2026/2649 are in force. Here is what applies, and when.</p>{_rev()}
<div class="two" style="margin-top:26px"><div><h2>Timeline</h2>{_timeline(fd.LEGISLATION)}
<p class="note">Legal commentaries count some dates one day later. Use the date in the article itself for deadlines.</p><h2>Main changes</h2>{_facts(fd.PACKAGE_CHANGES)}</div>
<div><h2>Do this first</h2><ol class="steps"><li>Name an owner for shortage notifications in each country.</li><li>List products with a single source of supply.</li>
<li>Check which filings are planned before December 2028, and which protection rules they fall under.</li><li>Follow national transposition of the Directive in your markets.</li></ol>
<h2>Until then</h2><p>Directive 2001/83/EC and Regulation (EC) 726/2004 remain the working framework until the new rules apply.</p>
<h2>Opinion</h2>{_columns("regulatory", ("eu-pharma-law",))}</div></div>"""
    return _render("New EU pharma legislation 2026: timeline and changes | VigiEye",
                   "Regulation (EU) 2026/2648 and Directive (EU) 2026/2649: what applies now, in June 2027 and in December 2028.", "/legislation", "legislation", body)


@router.get("/frameworks", response_class=HTMLResponse, include_in_schema=False)
def frameworks():
    code = "".join(f"<tr><td><b>{_e(a)}</b><div class='src'>{_e(n)}</div></td><td>{_e(r)}</td><td>{_e(k)}</td></tr>" for a, n, r, k in fd.EFPIA_CODE)
    meals = "".join(f'<tr><td><a href="/countries/{k.lower()}">{c["flag"]} {_e(c["name"])}</a></td><td>{_e(c["assoc"])}</td><td>{_e(c["meal"]) or "See scorecard"}</td></tr>'
                    for k, c in sorted(fd.COUNTRIES.items(), key=lambda kv: kv[1]["name"]))
    body = f"""<h1>Compliance rules by topic and country</h1><p class="lead">What the EFPIA Code asks for, the evidence to keep, and the limits that change at the border.</p>{_rev()}
<h2>How the rules fit together</h2><p>National law comes first. The national industry code adds to it, and the EFPIA Code sets the common minimum for member companies.</p>
<h2>EFPIA Code of Practice</h2><div class="tw"><table><thead><tr><th>Topic</th><th>What the Code requires</th><th>VigiEye suggestion</th></tr></thead><tbody>{code}</tbody></table></div>{_src("efpia-code")}
<h2>Hospitality limits by country</h2><p style="margin-bottom:12px">The host country's limit applies. Check the tax basis as well as the amount.</p>
<div class="tw"><table><thead><tr><th>Country</th><th>National association</th><th>Limit per person</th></tr></thead><tbody>{meals}</tbody></table></div>{_src("efpia-meals")}
<h2>Opinion</h2>{_columns("quality", ("efpia",))}"""
    return _render("Pharma compliance frameworks: EFPIA Code and national limits | VigiEye",
                   "EFPIA Code of Practice by topic with evidence to keep, and national hospitality limits for European countries.", "/frameworks", "frameworks", body)


def sitemap_urls() -> list[tuple[str, str, str]]:
    return ([(u, "weekly", "0.9") for u in ("/countries", "/market-access", "/legislation", "/frameworks")]
            + [(f"/countries/{k.lower()}", "weekly", "0.7") for k in fd.COUNTRIES])
