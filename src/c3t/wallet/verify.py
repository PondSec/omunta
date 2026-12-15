"""Wallet-side verification: never trust a single server.

The wallet keeps its own verified copy of the registry chain (every step's
COMMIT certificate is checked locally, starting from the pinned genesis).
For its own coins it verifies:

* origin: claim coins against the locally verified registry; transaction
  outputs against the COMMIT certificates of *all* inputs of the creating tx;
* spends: COMMIT certificates for its outgoing transactions.

"Unspent" can never be proven by one server (absence of a certificate is not
provable); it is labelled accordingly. A payment is shown as *finalized* only
after the wallet itself verified COMMIT certificates for every input.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request

from ..core import coins as C, genesis as G, params as P
from ..core.codec import Reject, decode, encode, require
from ..ledger import Ledger, SafetyHalt

STALE_AFTER = 3  # rounds without new registry steps


class NodeClient:
    def __init__(self, url: str, timeout: float = 15):
        self.url, self.timeout = url.rstrip("/"), timeout

    def get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=self.timeout) as r:
            return json.loads(r.read())

    def post(self, path, data):
        req = urllib.request.Request(self.url + path, data=json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read()
            try:
                return json.loads(body)
            except ValueError:
                return {"error": f"HTTP {e.code}"}


class Verifier:
    def __init__(self, data_dir: str, node_url: str, fingerprint: str):
        self.dir = data_dir
        os.makedirs(data_dir, mode=0o700, exist_ok=True)
        self.client = NodeClient(node_url)
        self.fingerprint = fingerprint
        self.ledger: Ledger | None = None
        self.last_sync = 0.0
        self.last_progress = 0.0
        self.error: str | None = None
        self.tx_cache: dict = {}

    def _genesis(self) -> dict:
        path = os.path.join(self.dir, "genesis.json")
        if os.path.exists(path):
            g = decode(open(path, "rb").read())
        else:
            g = self.client.get("/v1/genesis")["genesis"]
        G.validate(g)
        require(G.fingerprint(g) == self.fingerprint,
                "node serves a genesis that does not match the wallet's pinned fingerprint")
        if not os.path.exists(path):
            with open(path, "wb") as f:
                f.write(encode(g))
        return g

    def sync(self) -> dict:
        """Fetch and verify new registry steps. Returns a sync-state summary."""
        try:
            if self.ledger is None:
                self.ledger = Ledger(self._genesis(), os.path.join(self.dir, "verified.sqlite3"))
            before = self.ledger.reg.step
            while True:
                page = self.client.get(f"/v1/registry/records?from={self.ledger.reg.step}&limit=32")
                for rec in page["records"]:
                    self.ledger._apply_registry(rec)
                if not page["records"] or self.ledger.reg.step >= page["total"]:
                    break
            if self.ledger.reg.step > before:
                self.last_progress = time.time()
            self.last_sync = time.time()
            self.error = None
        except SafetyHalt:
            self.error = "CONFLICT: two valid finality certificates disagree – stop using this network"
        except (Reject, OSError, ValueError, KeyError) as e:
            self.error = f"{type(e).__name__}: {e}"
        return self.state()

    def state(self) -> dict:
        if self.ledger is None:
            return {"sync": "not-synchronized", "error": self.error}
        led = self.ledger
        rs = led.params.round_seconds
        expected = led.slot(time.time())
        lag = expected - led.reg.s["last_slot"]
        if led.halted:
            sync = "conflict"
        elif self.error:
            sync = "unreachable"
        elif lag > STALE_AFTER:
            sync = "verified-but-possibly-stale"
        else:
            sync = "synchronized"
        return {"sync": sync, "error": self.error, "verified_step": led.reg.step, "last_slot": led.reg.s["last_slot"],
                "expected_slot": expected, "lag_rounds": lag, "round_seconds": rs, "profile": led.params.profile,
                "network": led.genesis["network"], "fingerprint": led.chain, "halted": dict(led.halted)}

    # ------------------------------------------------------------ coin views
    def _verified_tx(self, tid: str):
        if tid in self.tx_cache:
            return self.tx_cache[tid]
        info = self.client.get(f"/v1/tx/{tid}")
        tx = info["tx"]
        require(C.tx_id(tx) == tid, "server returned a different transaction")
        C.check_tx(tx, self.ledger.chain)
        certs = info["certificates"]
        committed = {}
        for c in tx["inputs"]:
            q = certs.get(c["id"])
            if q is not None:
                try:
                    C.check_commit(q, self.ledger.config, self.ledger.chain, c, q["value"])
                    committed[c["id"]] = q["value"]
                except Reject:
                    pass
        final = all(committed.get(c["id"]) == tid for c in tx["inputs"])
        failed = any(v != tid for v in committed.values())
        res = {"tx": tx, "final": final, "failed": failed, "committed": committed}
        if final or failed:
            self.tx_cache[tid] = res
        return res

    def verify_coin(self, coin: dict) -> str:
        """Return 'verified' if the coin's origin is certified, else a reason."""
        C.check_coin(coin)
        origin = coin["origin"]
        kind = next(iter(origin))
        if kind == "claim":
            return "verified" if self.ledger.coins.get(coin["id"]) == coin else "unverified-origin"
        if kind == "tx":
            t = self._verified_tx(origin["tx"]["txid"])
            outs = C.output_coins(t["tx"])
            return "verified" if t["final"] and coin in outs else "unverified-origin"
        t = self._verified_tx(origin["refund"]["txid"])
        ok = t["failed"] and t["committed"].get(origin["refund"]["coin"]) == origin["refund"]["txid"]
        return "verified" if ok else "unverified-origin"

    def coins_of(self, key_ids: list) -> list:
        rows = []
        for kid in key_ids:
            info = self.client.get(f"/v1/address/{kid}")
            for r in info["coins"]:
                coin = r["coin"]
                try:
                    origin = self.verify_coin(coin)
                except (Reject, OSError, KeyError, ValueError):
                    origin = "unverified-origin"
                spend = r["status"]
                if r.get("spent_by"):
                    try:
                        t = self._verified_tx(r["spent_by"])
                        spend = "spent-final" if t["final"] else "refunded" if t["failed"] else "spending-in-flight"
                    except (Reject, OSError, KeyError, ValueError):
                        spend = "spent-unverified"
                elif spend == "unspent":
                    spend = "unspent-per-node"
                rows.append({"coin": coin, "origin": origin, "state": spend})
        return rows
