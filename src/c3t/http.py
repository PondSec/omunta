"""Minimal, bounded asyncio HTTP/1.1 server (no third-party dependencies).

Used for the node's local read API, the wallet's local UI and the explorer.
Bounded request line, headers and bodies; strict Content-Length; no
keep-alive pipelining tricks; security headers on every response.
"""
from __future__ import annotations

import asyncio
import json
import mimetypes
import os
import re
from urllib.parse import parse_qs, unquote, urlsplit

MAX_HEADER = 16 * 1024
MAX_BODY = 2 * 1024 * 1024
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                               "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class HTTPError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class Request:
    def __init__(self, method, path, query, headers, body, peer):
        self.method, self.path, self.query, self.headers, self.body, self.peer = method, path, query, headers, body, peer
        self.params: dict = {}

    def json(self):
        try:
            return json.loads(self.body or b"null")
        except ValueError as e:
            raise HTTPError(400, "invalid JSON") from e

    def arg(self, name, default=None):
        v = self.query.get(name)
        return v[0] if v else default


class Response:
    def __init__(self, body=b"", status=200, ctype="application/json", headers=None):
        self.body, self.status, self.ctype, self.headers = body, status, ctype, headers or {}


def jsonr(obj, status=200, headers=None) -> Response:
    return Response(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode(), status,
                    "application/json; charset=utf-8", headers)


class Router:
    def __init__(self):
        self.routes = []

    def add(self, method: str, pattern: str, fn):
        rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")
        self.routes.append((method, rx, fn))

    def get(self, pattern):
        return lambda fn: (self.add("GET", pattern, fn), fn)[1]

    def post(self, pattern):
        return lambda fn: (self.add("POST", pattern, fn), fn)[1]

    def match(self, method, path):
        allowed = False
        for m, rx, fn in self.routes:
            g = rx.match(path)
            if g:
                if m == method:
                    return fn, {k: unquote(v) for k, v in g.groupdict().items()}
                allowed = True
        raise HTTPError(405 if allowed else 404, "method not allowed" if allowed else "not found")


def static_handler(root: str):
    root = os.path.realpath(root)

    async def serve(req: Request) -> Response:
        rel = req.path.lstrip("/") or "index.html"
        full = os.path.realpath(os.path.join(root, rel))
        if not full.startswith(root + os.sep) or not os.path.isfile(full):
            full = os.path.join(root, "index.html")   # single-page app fallback
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if full.endswith(".js"):
            ctype = "text/javascript"
        with open(full, "rb") as f:
            return Response(f.read(), 200, ctype + ("; charset=utf-8" if ctype.startswith("text") else ""))
    return serve


async def _read_request(reader, peer):
    head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 15)
    if len(head) > MAX_HEADER:
        raise HTTPError(431, "headers too large")
    lines = head.decode("latin-1").split("\r\n")
    try:
        method, target, version = lines[0].split(" ")
    except ValueError as e:
        raise HTTPError(400, "bad request line") from e
    if not version.startswith("HTTP/1."):
        raise HTTPError(505, "HTTP/1.x only")
    headers = {}
    for ln in lines[1:]:
        if ln:
            k, _, v = ln.partition(":")
            headers[k.strip().lower()] = v.strip()
    n = int(headers.get("content-length", "0") or "0")
    if n < 0 or n > MAX_BODY:
        raise HTTPError(413, "body too large")
    body = await asyncio.wait_for(reader.readexactly(n), 15) if n else b""
    u = urlsplit(target)
    return Request(method.upper(), u.path, parse_qs(u.query), headers, body, peer)


def serve(router: Router, host: str, port: int, *, fallback=None, guard=None):
    """Start the server; ``guard(req)`` may raise HTTPError (auth, origin)."""
    async def handle(reader, writer):
        peer = writer.get_extra_info("peername")
        try:
            req = await _read_request(reader, peer)
            try:
                if guard:
                    guard(req)
                try:
                    fn, params = router.match(req.method, req.path)
                except HTTPError:
                    if fallback is None or req.method != "GET" or req.path.startswith("/v1/") \
                            or req.path.startswith("/api/"):
                        raise
                    fn, params = fallback, {}
                req.params = params
                resp = await fn(req)
            except HTTPError as e:
                resp = jsonr({"error": e.message}, e.status)
            except (ValueError, KeyError, TypeError) as e:
                resp = jsonr({"error": str(e)[:300]}, 400)
        except HTTPError as e:
            resp = jsonr({"error": e.message}, e.status)
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, asyncio.LimitOverrunError, ConnectionError):
            writer.close()
            return
        hdrs = dict(SECURITY_HEADERS)
        hdrs.update(resp.headers)
        out = [f"HTTP/1.1 {resp.status} {'OK' if resp.status < 400 else 'Error'}",
               f"Content-Type: {resp.ctype}", f"Content-Length: {len(resp.body)}", "Connection: close"]
        out += [f"{k}: {v}" for k, v in hdrs.items()]
        try:
            writer.write(("\r\n".join(out) + "\r\n\r\n").encode("latin-1") + resp.body)
            await writer.drain()
        except ConnectionError:
            pass
        writer.close()

    return asyncio.start_server(handle, host, port, limit=MAX_HEADER + 1024)
