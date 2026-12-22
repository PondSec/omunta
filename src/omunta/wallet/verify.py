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
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress

from ..core import coins as C, genesis as G, params as P
from ..core.codec import MAX_WIRE, Reject, decode, encode, hexstr, integer, require
from ..core.quorum import geometry
from ..ledger import Ledger, SafetyHalt

STALE_AFTER = 3  # rounds without new registry steps


class NodeClient:
    def __init__(self, url: str, timeout: float = 15):
        self.url, self.timeout = url.rstrip("/"), timeout

    def get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=self.timeout) as r:
            raw = r.read(MAX_WIRE + 1)
            require(len(raw) <= MAX_WIRE, "node response exceeds the page limit")
            return json.loads(raw)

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
        self.progress = None
        self.last_sync = 0.0
        self.last_progress = 0.0
        self.error: str | None = None
        self.tx_cache: dict = {}
        self.spend_cache: dict = {}

    def _genesis(self) -> dict:
        path = os.path.join(self.dir, "genesis.json")
        if os.path.exists(path):
            with open(path, "rb") as f:
                g = G.read_file(f)
        else:
            g = self._fetch_genesis()
        require(G.validate(g)["chain"] == self.fingerprint,
                "node serves a genesis that does not match the wallet's pinned fingerprint")
        if not os.path.exists(path):
            fd, temporary = tempfile.mkstemp(prefix=".genesis-", dir=self.dir)
            try:
                with os.fdopen(fd, "wb") as f:
                    G.write_file(g, f)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temporary, path)
            finally:
                with suppress(FileNotFoundError):
                    os.unlink(temporary)
        return g

    def _fetch_genesis(self) -> dict:
        response = self.client.get("/v1/genesis")
        genesis = response["genesis"]
        if "operators_total" not in response:
            return genesis
        require(response.get("fingerprint") == self.fingerprint
                and type(genesis) is dict and "operators" not in genesis, "wrong paged genesis header")
        params = P.parse(genesis.get("params"))
        require(params.profile in P.AQ7_PROFILES, "paged genesis requires AQ7")
        seats = geometry(genesis.get("geometry"), params.quorum_rule).n
        require(integer(response["operators_total"], seats, seats), "wrong genesis operator count")
        declarations = []
        while len(declarations) < seats:
            offset = len(declarations)
            page = self.client.get(f"/v1/genesis/operators?from={offset}")
            rows = page.get("operators")
            require(page.get("fingerprint") == self.fingerprint and integer(page.get("from"), offset, offset)
                    and type(rows) is list and 0 < len(rows) <= min(G.DECLARATIONS_PER_PAGE, seats - offset),
                    "wrong genesis declaration page")
            declarations.extend(rows)
        return dict(genesis, operators=declarations)

    def sync(self) -> dict:
        """Fetch and verify new registry steps. Returns a sync-state summary."""
        try:
            if self.ledger is None:
                self.ledger = Ledger(self._genesis(), os.path.join(self.dir, "verified.sqlite3"))
                self.ledger.db.execute("CREATE TABLE IF NOT EXISTS wallet_spends(coin TEXT PRIMARY KEY, qc BLOB)")
            before = self.ledger.reg.step
            self._catch_up(before)
            if self.ledger.reg.step > before:
                self.last_progress = time.time()
            self.last_sync = time.time()
            self.error = None
        except SafetyHalt:
            self.error = "CONFLICT: two valid finality certificates disagree – stop using this network"
        except (Reject, OSError, ValueError, KeyError) as e:
            self.error = f"{type(e).__name__}: {e}"
        return self.state()

    def _catch_up(self, start):
        """Overlap at most one network page with CPU verification. Apply strictly in order."""
        def fetch(offset):
            return self.client.get(f"/v1/registry/records?from={offset}&limit=32")

        page = fetch(start)
        with ThreadPoolExecutor(max_workers=1) as reader:
            while True:
                offset = self.ledger.reg.step
                require(not page.get("blocked") and page["from"] == offset,
                        "registry page unavailable")
                records = page["records"]
                end = offset + len(records)
                require(page.get("next", end) == end and
                        all(r["body"]["step"] == offset + i for i, r in enumerate(records)),
                        "registry page gap")
                total = page["total"]
                require(type(total) is int and end <= total and (records or end == total),
                        "incomplete registry page")
                self.progress = (offset, total)
                pending = reader.submit(fetch, end) if end < total else None
                for rec in records:
                    self.ledger._apply_registry(rec)
                    self.progress = (self.ledger.reg.step, total)
                if pending is None:
                    return
                page = pending.result()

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
        # A certified handover can already have supplied every input.
        # Reuse only complete decisions and pass them through the same
        # validation and conflict tracking as remotely fetched proofs.
        led = self.ledger
        if led is not None and tid in led.completed:
            tx = led.txs[tid]
            info = {"tx": tx, "certificates": {
                c["id"]: led.spent[c["id"]]["qc"] for c in tx["inputs"]}}
        else:
            info = self.client.get(f"/v1/tx/{tid}")
        tx = info["tx"]
        require(C.tx_id(tx) == tid, "server returned a different transaction")
        C.check_tx(tx, self.ledger.chain)
        certs = dict(info["certificates"])
        while info.get("more"):
            nxt = info["next"]
            require(type(nxt) is int and info["from"] < nxt < len(tx["inputs"]), "certificate page cursor")
            info = self.client.get(f"/v1/tx/{tid}?from={nxt}")
            require(info["from"] == nxt and info["tx"] == tx and not certs.keys() & info["certificates"].keys(),
                    "inconsistent certificate pages")
            certs.update(info["certificates"])
        committed = {}
        for c in tx["inputs"]:
            q = certs.get(c["id"])
            if q is not None:
                try:
                    C.check_commit(q, self.ledger.config, self.ledger.chain, c, q["value"])
                    self._remember_spend(c, q)
                    committed[c["id"]] = q["value"]
                except Reject:
                    pass
        final = all(committed.get(c["id"]) == tid for c in tx["inputs"])
        failed = any(v != tid for v in committed.values())
        res = {"tx": tx, "final": final, "failed": failed, "committed": committed}
        if final or failed:
            self.tx_cache[tid] = res
        return res

    def _known_spend(self, coin):
        cid = coin["id"]
        qc = self.spend_cache.get(cid)
        if qc is None and self.ledger.db is not None:
            row = self.ledger.db.execute("SELECT qc FROM wallet_spends WHERE coin=?", (cid,)).fetchone()
            qc = decode(row[0]) if row else None
        if qc is not None:
            C.check_commit(qc, self.ledger.config, self.ledger.chain, coin, qc["value"])
        return qc

    def _remember_spend(self, coin, qc):
        old = self._known_spend(coin)
        if old is not None:
            if old["value"] != qc["value"]:
                self.ledger._halt(coin["id"], "wallet observed conflicting finality certificates", [old, qc])
                raise SafetyHalt(coin["id"])
            return
        if self.ledger.db is not None:
            self.ledger.db.execute("INSERT INTO wallet_spends VALUES (?,?)", (coin["id"], encode(qc)))
        self.spend_cache[coin["id"]] = qc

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
        tid = origin["refund"]["txid"]
        source_id = origin["refund"]["coin"]
        if t["failed"] and t["committed"].get(source_id) == tid:
            for source in t["tx"]["inputs"]:
                if source["id"] == source_id and C.refund_coin(tid, source) == coin:
                    return "verified"
        return "unverified-origin"

    def coins_of(self, key_ids: list) -> list:
        rows = {}
        for kid in dict.fromkeys(key_ids):
            require(hexstr(kid, 32), "wallet key id")
            for r in self._address_rows(kid):
                coin = r["coin"]
                try:
                    C.check_coin(coin)
                except Reject:
                    continue
                cid = coin["id"]
                try:
                    require(coin["owner"] == kid, "coin belongs to a different address")
                    origin = self.verify_coin(coin)
                except (Reject, OSError, KeyError, TypeError, ValueError):
                    origin = "unverified-origin"
                spend = "state-unknown"
                tid = r.get("spent_by")
                if hexstr(tid, 32):
                    try:
                        t = self._verified_tx(tid)
                        require(coin in t["tx"]["inputs"] and t["committed"].get(cid) == tid,
                                "spend proof does not certify this coin")
                        spend = ("spent-final" if t["final"] else
                                 "refunded" if t["failed"] else "spending-in-flight")
                    except (Reject, OSError, KeyError, TypeError, ValueError):
                        spend = "spent-unverified"
                elif tid is None and r.get("status") == "unspent":
                    try:
                        certified = self._known_spend(coin)
                    except Reject:
                        spend = "conflicting-data"
                    else:
                        if certified:
                            spend = "conflicting-data"
                        else:
                            spend = "unspent-per-node" if self.state()["sync"] == "synchronized" else "stale-node-data"
                row = {"coin": coin, "origin": origin, "state": spend}
                if cid in rows and row != rows[cid]:
                    rows[cid]["state"] = "conflicting-data"
                else:
                    rows[cid] = row
        return list(rows.values())

    def _address_rows(self, kid):
        after = ""
        while True:
            info = self.client.get(f"/v1/address/{kid}" + (f"?after={after}" if after else ""))
            require(info["owner"] == kid and not info.get("blocked"), "address page unavailable")
            yield from info["coins"]
            if not info.get("more"):
                return
            cursor = info["after"]
            require(hexstr(cursor, 32) and cursor > after and info["coins"]
                    and cursor == info["coins"][-1]["coin"]["id"], "address cursor")
            after = cursor
