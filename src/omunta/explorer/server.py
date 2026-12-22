"""``omunta-explorer`` – read-only block explorer.

It forwards an allow-list of GET endpoints of one node's read API and serves
a static single-page UI. It has no write path: ``POST /v1/submit`` and every
other method are refused. Everything shown is "as verified by the connected
node"; the UI says so and never presents hypothetical bounds as measured
security.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import urllib.error
import urllib.request

from ..http import HTTPError, Response, Router, serve, static_handler

STATIC = os.path.join(os.path.dirname(__file__), "static")
ALLOWED = re.compile(r"^/v1/(status|genesis|supply|quorum|guardians|evidence|events|peers|emissions|txs|rewards|rewards/diagnosis|economics|decentralization|consensus"
                     r"|registry/steps|registry/step/\d{1,12}|guardian/[0-9a-f]{64}|coin/[0-9a-f]{64}"
                     r"|address/[0-9a-z]{64,80}|tx/[0-9a-f]{64})$")
QUERY = re.compile(r"^[a-z_]+=[0-9a-z_]{1,64}(&[a-z_]+=[0-9a-z_]{1,64}){0,3}$")
log = logging.getLogger("omunta-explorer")


def build(node_url: str) -> Router:
    r = Router()
    base = node_url.rstrip("/")

    def fetch(path):
        try:
            with urllib.request.urlopen(base + path, timeout=10) as f:
                return 200, f.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()[:4096]

    async def proxy(req):
        if not ALLOWED.match(req.path):
            raise HTTPError(404, "not an explorer endpoint")
        qs = "&".join(f"{k}={v[0]}" for k, v in sorted(req.query.items()))
        if qs and not QUERY.match(qs):
            raise HTTPError(400, "bad query")
        try:
            status, body = await asyncio.to_thread(fetch, req.path + ("?" + qs if qs else ""))
        except OSError as e:
            raise HTTPError(502, f"node unreachable: {e}") from e
        try:
            json.loads(body)
        except ValueError:
            raise HTTPError(502, "node returned non-JSON")
        return Response(body, status, "application/json; charset=utf-8")

    r.routes.append(("GET", re.compile(r"^/v1/.*$"), proxy))
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(prog="omunta-explorer", description="Omunta read-only explorer")
    ap.add_argument("--node", default=os.environ.get("OMUNTA_NODE_API", "http://127.0.0.1:8645"))
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8660)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    def guard(req):
        if req.method != "GET":
            raise HTTPError(405, "the explorer is read-only")

    async def run():
        srv = await serve(build(a.node), a.bind, a.port, fallback=static_handler(STATIC), guard=guard)
        log.info("explorer on http://%s:%d (node %s)", a.bind, a.port, a.node)
        async with srv:
            await srv.serve_forever()
    asyncio.run(run())


if __name__ == "__main__":
    main()
