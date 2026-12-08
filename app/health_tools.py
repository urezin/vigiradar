"""Free health tools at /health-tools, funded by the site's AdSense Auto ads.

Each tool is one self-contained HTML file in app/health_tools/<slug>.html. Adding a
file is the whole publishing step: it appears on the index, in the sitemap, and
AdSenseMiddleware inserts the ad loader into its <head> like any public page.
The tools run entirely in the visitor's browser; nothing they enter is sent here.
"""
from __future__ import annotations

import html
import os
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

router = APIRouter()
DIR = os.path.join(os.path.dirname(__file__), "health_tools")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


def _meta(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        head = fh.read(6000)
    t = re.search(r"<title>(.*?)</title>", head, re.S | re.I)
    d = re.search(r'<meta\s+name="description"\s+content="(.*?)"', head, re.S | re.I)
    return {"title": html.unescape(t.group(1).strip()) if t else "",
            "desc": html.unescape(d.group(1).strip()) if d else ""}


def tools() -> list[dict]:
    out = []
    if os.path.isdir(DIR):
        for name in sorted(os.listdir(DIR)):
            slug = name[:-5]
            if name.endswith(".html") and _SLUG.match(slug):
                out.append({"slug": slug, **_meta(os.path.join(DIR, name))})
    return out


def sitemap_urls() -> list[tuple]:
    return [("/health-tools", "weekly", "0.7")] + [(f"/health-tools/{t['slug']}", "monthly", "0.6") for t in tools()]


NEEDS = [("period", "Period comfort", "Gentle moves for cramps", "#ff6f91", "#5a1a3a"),
         ("back", "Lower back relief", "Ease a stiff lower back", "#3d8bff", "#14305e"),
         ("neck", "Neck & shoulders", "Undo laptop neck", "#4fc3f7", "#0d3a5c"),
         ("sleep", "Sleep wind-down", "Switch off before bed", "#5b6cff", "#141a4a"),
         ("stress", "Stress reset", "6 calm minutes", "#9d8cff", "#2a1f5c"),
         ("pfloor", "Pelvic floor & deep core", "Breath and deep core", "#c86bfa", "#3b1458"),
         ("meno", "Menopause: strong & calm", "Strength for bones", "#e8789a", "#4a1a3a"),
         ("hips", "Tight hips after sitting", "Unlock stiff hips", "#7bd389", "#1d4d2a"),
         ("knee", "Knee-friendly strength", "Low knee strain", "#ffd166", "#6b4e05"),
         ("desk", "Desk break", "5 minutes standing", "#2ec4b6", "#0f4c47"),
         ("run", "Runners: hips & hamstrings", "Open the hips", "#ff8a3d", "#7a2c12"),
         ("fifty", "Strong & steady 50+", "Strength and balance", "#f2b134", "#6b4605"),
         ("morning", "Morning wake-up", "Feel awake in 5 minutes", "#ffb86b", "#7a3a12")]
_HUB = os.path.join(DIR, "_hub.tpl")
IMG = os.path.join(DIR, "img")


@router.get("/health-tools", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request):
    import json as _json
    host = request.headers.get("host", "vigi-eye.com")
    base = f"https://{host}"
    canon = f"{base}/" if host.endswith("core10health.com") else f"{base}/health-tools"
    needs = "".join(f'<a href="/health-tools/core10-pilates?s={k}" style="background:linear-gradient(160deg,{c1},{c2})">'
                    f'{html.escape(n)}<small>{html.escape(d)}</small></a>' for k, n, d, c1, c2 in NEEDS)
    with open(_HUB, encoding="utf-8") as fh:
        page = fh.read()
    page = (page.replace("__NEEDS__", needs).replace("__NEEDMAP__", _json.dumps({k: n for k, n, *_ in NEEDS}))
            .replace("__CANON__", canon).replace("__BASE__", base))
    return HTMLResponse(page, headers={"cache-control": "public, max-age=1800"})


@router.get("/health-tools/img/{name}", include_in_schema=False)
def img(name: str):
    if not re.match(r"^[a-z0-9-]+\.(jpg|png|webp)$", name):
        raise HTTPException(404)
    path = os.path.join(IMG, name)
    if not os.path.isfile(path):
        raise HTTPException(404)
    return FileResponse(path, headers={"cache-control": "public, max-age=604800"})


@router.get("/health-tools/{slug}", response_class=HTMLResponse, include_in_schema=False)
def tool(slug: str):
    if not _SLUG.match(slug):
        raise HTTPException(404)
    path = os.path.join(DIR, slug + ".html")
    if not os.path.isfile(path):
        raise HTTPException(404)
    with open(path, encoding="utf-8") as fh:
        return HTMLResponse(fh.read(), headers={"cache-control": "public, max-age=3600"})
