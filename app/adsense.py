"""
Google AdSense for this site: ONE ad unit at the top of each public page, nothing else.

A small ASGI middleware that
  * keeps the AdSense account meta tag in <head> (site verification) and serves /ads.txt, and
  * inserts a single responsive display ad unit right after <body> on every public HTML page,
so no page template has to be edited. Private areas (the logged-in app, admin, APIs) are excluded:
ads never appear inside the product.

Auto ads are deliberately NOT used any more: they let Google place as many ads as it likes, anywhere
on the page. To keep it to the one top unit, Auto ads must also stay OFF for vigi-eye.com in the
AdSense account (Ads > By site > vigi-eye.com > Auto ads), because Google applies Auto ads to any page
that loads the AdSense script while they are switched on there.

Settings (environment variables, no code change needed):
  ADSENSE_CLIENT    publisher id (ca-pub-...); empty string turns all AdSense output off.
  ADSENSE_TOP_SLOT  data-ad-slot id of the display ad unit created in AdSense (Ads > By ad unit).
                    While it is unset, no ad is shown at all (only the verification tag and ads.txt).
"""
from __future__ import annotations

import os
import re

ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT", "ca-pub-4782116626518435").strip()
ADSENSE_TOP_SLOT = os.environ.get("ADSENSE_TOP_SLOT", "5578955572").strip()

_BODY_OPEN = re.compile(rb"<body\b[^>]*>", re.IGNORECASE)


def _head_snippet() -> bytes:
    return f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">'.encode()


def _top_unit() -> bytes:
    c, s = ADSENSE_CLIENT, ADSENSE_TOP_SLOT
    return (f'<div class="ve-top-ad" style="max-width:970px;margin:8px auto;text-align:center;min-height:90px">'
            f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={c}" '
            f'crossorigin="anonymous"></script>'
            f'<ins class="adsbygoogle" style="display:block" data-ad-client="{c}" data-ad-slot="{s}" '
            f'data-ad-format="horizontal" data-full-width-responsive="true"></ins>'
            f'<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>'
            f'</div>').encode()


def _ads_txt() -> bytes:
    pub = ADSENSE_CLIENT.replace("ca-", "", 1)
    return f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n".encode()


def inject(body: bytes) -> bytes:
    """Add the verification tag to <head> and, if a slot is configured, the single top ad unit."""
    if b"google-adsense-account" not in body:
        i = body.lower().find(b"</head>")
        if i != -1:
            body = body[:i] + _head_snippet() + body[i:]
    if ADSENSE_TOP_SLOT and b"adsbygoogle.js" not in body:
        m = _BODY_OPEN.search(body)
        if m:
            body = body[:m.end()] + _top_unit() + body[m.end():]
    return body


class AdSenseMiddleware:
    def __init__(self, app, exclude: tuple[str, ...] = ()):
        self.app = app
        self.exclude = tuple(exclude)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not ADSENSE_CLIENT:
            return await self.app(scope, receive, send)
        path = scope.get("path") or "/"
        if path == "/ads.txt" and scope.get("method") in ("GET", "HEAD"):
            body = _ads_txt()
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                    (b"content-length", str(len(body)).encode()),
                                    (b"cache-control", b"public, max-age=86400")]})
            await send({"type": "http.response.body", "body": body if scope["method"] == "GET" else b""})
            return
        if any(path == p or path.startswith(p.rstrip("/") + "/") for p in self.exclude):
            return await self.app(scope, receive, send)

        start: dict | None = None
        chunks: list[bytes] = []
        is_html = False

        async def _send(msg):
            nonlocal start, is_html
            if msg["type"] == "http.response.start":
                ctype = dict(msg.get("headers") or []).get(b"content-type", b"")
                enc = dict(msg.get("headers") or []).get(b"content-encoding", b"")
                is_html = ctype.startswith(b"text/html") and not enc and msg.get("status", 200) == 200
                if not is_html:
                    return await send(msg)
                start = msg
                return
            if not is_html:
                return await send(msg)
            chunks.append(msg.get("body", b""))
            if msg.get("more_body"):
                return
            body = inject(b"".join(chunks))
            headers = [(k, v) for k, v in (start.get("headers") or []) if k.lower() != b"content-length"]
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": body})

        await self.app(scope, receive, _send)
