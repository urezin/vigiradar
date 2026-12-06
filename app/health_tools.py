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

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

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


@router.get("/health-tools", response_class=HTMLResponse, include_in_schema=False)
def index():
    from . import portal_pages as portal
    cards = "".join(
        f'<a class="ht" href="/health-tools/{t["slug"]}"><b>{html.escape(t["title"] or t["slug"])}</b>'
        f'<span>{html.escape(t["desc"])}</span></a>' for t in tools())
    body = ('<style>.htg{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;margin:18px 0}'
            '.ht{display:grid;gap:6px;padding:16px;border:1px solid #d9e2e6;border-radius:12px;text-decoration:none;color:inherit}'
            '.ht b{font-size:17px}.ht span{font-size:14px;color:#55656b}</style>'
            '<main class="wrap article"><h1>Free health tools</h1>'
            '<p>Simple, free tools for everyday health habits. They run in your browser, need no account, '
            'and keep your data on your device. General wellbeing information only, not medical advice.</p>'
            f'<div class="htg">{cards or "<p>New tools are added every day.</p>"}</div></main>')
    return portal._page("Free health tools | VigiEye", "Free browser-based health and fitness tools: no sign-up, "
                        "data stays on your device.", "/health-tools", body)


@router.get("/health-tools/{slug}", response_class=HTMLResponse, include_in_schema=False)
def tool(slug: str):
    if not _SLUG.match(slug):
        raise HTTPException(404)
    path = os.path.join(DIR, slug + ".html")
    if not os.path.isfile(path):
        raise HTTPException(404)
    with open(path, encoding="utf-8") as fh:
        return HTMLResponse(fh.read(), headers={"cache-control": "public, max-age=3600"})
