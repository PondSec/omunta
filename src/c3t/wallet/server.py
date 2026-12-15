"""``c3t-wallet`` – local wallet web UI.

Security boundary
-----------------
* Binds to 127.0.0.1 by default. Binding elsewhere needs ``--unsafe-bind``.
  In Docker the container binds 0.0.0.0, but compose publishes the port only on
  the host's 127.0.0.1.
* Every /api request needs a random session token. It is printed once at
  startup as the URL fragment (``#token=…``), which browsers never send to a
  server, and is also written to ``<data>/wallet-ui.token`` (mode 0600).
* Host header allow-list (DNS rebinding) and, for POST, an Origin check plus a
  JSON content type (no simple cross-site form posts).
* The wallet locks automatically after ``--idle-lock`` seconds of inactivity.
* Private keys never leave this process: the API returns addresses, balances
  and signed-transaction ids only.
"""
from __future__ import annotations

import argparse
import asyncio
import hmac
import ipaddress
import logging
import os
import secrets
import time

from .. import __version__
from ..core import params as P
from ..core.codec import Reject
from ..http import HTTPError, Response, Router, jsonr, serve, static_handler
from .service import DEFAULT_FEE, WalletService

STATIC = os.path.join(os.path.dirname(__file__), "static")
log = logging.getLogger("c3t-wallet")


def _amount(v) -> int:
    if type(v) is int:
        return v
    if not isinstance(v, str):
        raise HTTPError(400, "amount must be a decimal string")
    return P.parse_amount(v)


class WalletApp:
    def __init__(self, svc: WalletService, token: str, allowed_hosts: set, idle_lock: int):
        self.svc, self.token, self.allowed_hosts, self.idle_lock = svc, token, allowed_hosts, idle_lock
        self.last_activity = time.time()
        self.router = self._routes()

    # ---------------------------------------------------------------- guard
    def guard(self, req):
        host = req.headers.get("host", "")
        if host not in self.allowed_hosts:
            raise HTTPError(421, "unexpected Host header")
        if not req.path.startswith("/api/"):
            return
        got = req.headers.get("x-c3t-token", "")
        if not hmac.compare_digest(got.encode(), self.token.encode()):
            raise HTTPError(401, "missing or wrong session token")
        if req.method != "GET":
            origin = req.headers.get("origin")
            if origin is not None and origin.split("://", 1)[-1] not in self.allowed_hosts:
                raise HTTPError(403, "cross-origin request refused")
            if not req.headers.get("content-type", "").startswith("application/json"):
                raise HTTPError(415, "JSON required")
        if self.svc.wallet is not None and time.time() - self.last_activity > self.idle_lock:
            self.svc.lock()
        self.last_activity = time.time()

    async def call(self, fn, *a, **kw):
        try:
            return await asyncio.to_thread(fn, *a, **kw)
        except Reject as e:
            raise HTTPError(400, str(e)) from e
        except OSError as e:
            raise HTTPError(502, f"node unreachable: {e}") from e

    # --------------------------------------------------------------- routes
    def _routes(self) -> Router:
        r, svc = Router(), self.svc

        @r.get("/api/state")
        async def state(req):
            return jsonr({"exists": svc.exists(), "unlocked": svc.wallet is not None, "version": __version__,
                          "network_fingerprint": svc.fingerprint, "node": svc.verifier.client.url,
                          "idle_lock_seconds": self.idle_lock, "default_fee": DEFAULT_FEE})

        @r.post("/api/create")
        async def create(req):
            if svc.exists():
                raise HTTPError(409, "a wallet already exists")
            code = await self.call(svc.create, req.json()["passphrase"])
            return jsonr({"recovery_code": code, "address": svc.need().address(0)})

        @r.post("/api/restore")
        async def restore(req):
            if svc.exists():
                raise HTTPError(409, "a wallet already exists")
            b = req.json()
            await self.call(svc.restore, b["code"], b["passphrase"])
            return jsonr({"ok": True})

        @r.post("/api/unlock")
        async def unlock(req):
            await self.call(svc.unlock, req.json()["passphrase"])
            return jsonr({"ok": True})

        @r.post("/api/lock")
        async def lock(req):
            svc.lock()
            return jsonr({"ok": True})

        @r.get("/api/overview")
        async def overview(req):
            return jsonr(await self.call(svc.overview))

        @r.get("/api/history")
        async def history(req):
            return jsonr({"items": await self.call(svc.history)})

        @r.get("/api/tx/{tid}")
        async def tx(req):
            return jsonr(await self.call(svc.tx_detail, req.params["tid"]))

        @r.post("/api/plan")
        async def plan(req):
            b = req.json()
            fee = _amount(b.get("fee", DEFAULT_FEE))
            p = await self.call(svc.plan, _amount(b["amount"]), fee)
            return jsonr({"inputs": len(p["inputs"]), "total": p["total"], "change": p["change"], "fee": fee})

        @r.post("/api/send")
        async def send(req):
            b = req.json()
            if b.get("confirm") is not True:
                raise HTTPError(400, "explicit confirmation required")
            return jsonr(await self.call(svc.send, b["to"], _amount(b["amount"]), _amount(b.get("fee", DEFAULT_FEE)),
                                         b.get("memo") or None, b.get("memo_key") or None))

        @r.post("/api/address")
        async def new_address(req):
            def go():
                w = svc.need()
                w.new_address(str(req.json().get("label", ""))[:40])
                w.save()
                return w.addresses()
            return jsonr({"addresses": await self.call(go)})

        @r.post("/api/guardian")
        async def link(req):
            await self.call(svc.link_guardian, str(req.json()["operator"]))
            return jsonr({"ok": True})

        @r.post("/api/backup")
        async def backup(req):
            def go():
                import tempfile
                with tempfile.TemporaryDirectory() as d:
                    path = svc.export_backup(os.path.join(d, "c3t-wallet-backup.json"), req.json()["passphrase"])
                    with open(path, "rb") as f:
                        return f.read()
            blob = await self.call(go)
            return Response(blob, 200, "application/json",
                            {"Content-Disposition": 'attachment; filename="c3t-wallet-backup.json"'})

        @r.get("/api/network")
        async def network(req):
            return jsonr(await self.call(svc.verifier.client.get, "/v1/status"))

        return r


def _hosts(bind: str, port: int, extra: list) -> set:
    names = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
    if bind not in ("127.0.0.1", "0.0.0.0", "::"):
        names.add(f"{bind}:{port}")
    for h in extra or []:
        names.add(h if ":" in h else f"{h}:{port}")
    return names


def main(argv=None):
    ap = argparse.ArgumentParser(prog="c3t-wallet", description="C³T Cash local wallet UI (test units only)")
    ap.add_argument("--data-dir", default=os.path.expanduser("~/.c3t"))
    ap.add_argument("--node", default=os.environ.get("C3T_NODE_API", "http://127.0.0.1:8645"))
    ap.add_argument("--network", default=os.environ.get("C3T_GENESIS_FINGERPRINT"),
                    help="pinned genesis fingerprint (required)")
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8650)
    ap.add_argument("--public-port", type=int, help="port as seen by the browser (Docker port mapping)")
    ap.add_argument("--allow-host", action="append", help="extra Host header value to accept")
    ap.add_argument("--unsafe-bind", action="store_true", help="allow a non-loopback bind address")
    ap.add_argument("--idle-lock", type=int, default=900)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not a.network:
        raise SystemExit("--network <genesis fingerprint> (or C3T_GENESIS_FINGERPRINT) is required")
    try:
        loopback = ipaddress.ip_address(a.bind).is_loopback
    except ValueError:
        loopback = a.bind == "localhost"
    if not loopback and not a.unsafe_bind:
        raise SystemExit("refusing to bind the wallet UI to a non-loopback address without --unsafe-bind")
    os.makedirs(a.data_dir, mode=0o700, exist_ok=True)
    svc = WalletService(os.path.join(a.data_dir, "wallet.json"), a.node, a.network,
                        os.path.join(a.data_dir, "wallet-verified"))
    token = secrets.token_urlsafe(32)
    tpath = os.path.join(a.data_dir, "wallet-ui.token")
    fd = os.open(tpath, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token + "\n")
    pub = a.public_port or a.port
    app = WalletApp(svc, token, _hosts(a.bind, a.port, a.allow_host) | _hosts("127.0.0.1", pub, a.allow_host),
                    a.idle_lock)

    async def run():
        srv = await serve(app.router, a.bind, a.port, fallback=static_handler(STATIC), guard=app.guard)
        log.info("wallet UI: http://127.0.0.1:%d/#token=<see %s>", pub, tpath)
        print(f"Open http://127.0.0.1:{pub}/#token={token}", flush=True)
        async with srv:
            await srv.serve_forever()
    asyncio.run(run())


if __name__ == "__main__":
    main()
