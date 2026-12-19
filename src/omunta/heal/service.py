"""Local reference implementation for a fixed, pinned 7 x 4 committee.

One writer per vault. SQLite compare-and-swap protects concurrent publication.
All checkpoint signing is external. No ledger keys are copied into the vault.
"""

import json, os, sqlite3, tempfile, secrets
from contextlib import closing
from pathlib import Path
from . import coding as ec
from .geometry import plan
from ..core.codec import require, fields, integer, hexstr, H, encode, decode, Reject
from ..core.certs import check_sigs
from ..core import pq
from ..ledger import Ledger
from .. import snapshot

DOMAIN = "OMUNTA/REGIONAL-RECOVERY/1"
LIMIT = 64 * 1024 * 1024


def serialize(s):
    b = json.dumps(
        s, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")
    require(0 < len(b) <= LIMIT, "checkpoint size")
    return b


def prepare(s, cfg, previous=None, budget=0):
    """Only call with a checkpoint exported and vetted by the local node."""
    require(integer(budget, 0, 2), "budget")
    require(previous is None or hexstr(previous, 32), "parent")
    b = serialize(s)
    parts = ec.encode(b, "MSR")
    return dict(
        domain=DOMAIN,
        chain=s["chain"],
        config=cfg.digest,
        step=s["step"],
        head=s["head"],
        previous=previous,
        budget=budget,
        code=ec.manifest(parts, b, "MSR"),
    )


def pin(body):
    return H([DOMAIN, "pin", body])


def statement(body):
    return [DOMAIN, "checkpoint", pin(body)]


def receipt(body, seat, r, nonce):
    return [DOMAIN, "stored", pin(body), seat, r, body["code"]["full"][r], nonce]


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        dirfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class Holder:
    """One local seat, with its own signer callback. Folders stand in for disks."""

    def __init__(self, root, seat, sign):
        self.root = Path(root)
        self.seat = seat
        self.sign = sign

    def path(self, body):
        return self.root / (pin(body) + ".part")

    def read(self, body, r):
        with self.path(body).open("rb") as f:
            data = f.read(128 * body["code"]["w"] + 1)
        ec.verify(body["code"], r, data)
        return data

    def store(self, body, r, data):
        ec.verify(body["code"], r, data)
        atomic_write(self.path(body), data)

    def attest(self, body, r, nonce):
        self.read(body, r)
        return self.sign(receipt(body, self.seat, r, nonce))

    def fetch(self, body, r, target=None):
        if target is None:
            return self.read(body, r)
        w = body["code"]["w"]
        with self.path(body).open("rb") as f:
            chunks = []
            for j in range(128):
                if not j & (1 << target):
                    f.seek(j * w)
                    chunks.append(f.read(w))
            return b"".join(chunks)


class CheckpointStore:
    def __init__(self, root, genesis, config, holders):
        self.genesis = genesis
        self.chain = Ledger(genesis).chain
        self.cfg = config
        self.geo = config.geometry
        require(
            self.geo.sizes == (4,) * 7
            and len(config.eligible) == 28
            and len(set(config.key_of.values())) == 28,
            "requires 7x4 distinct active keys",
        )
        self.regions = [group for _, group in self.geo.regions]
        require(
            all(h.seat == s for s, h in holders.items())
            and len({h.root.resolve() for h in holders.values()}) == len(holders),
            "holder mapping",
        )
        self.holders = holders
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "index.db"
        with closing(self.db()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS checkpoint (seq INTEGER PRIMARY KEY, id TEXT UNIQUE, body BLOB, sigs BLOB, activation BLOB)"
            )

    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def check(self, body, sigs):
        require(
            fields(body, "domain chain config step head previous budget code")
            and body["domain"] == DOMAIN
            and body["chain"] == self.chain
            and body["config"] == self.cfg.digest
            and integer(body["budget"], 0, 2)
            and integer(body["step"], 1)
            and hexstr(body["head"], 32)
            and (body["previous"] is None or hexstr(body["previous"], 32)),
            "context",
        )
        m = body["code"]
        require(
            fields(m, "codec bytes root w full halves")
            and m["codec"] == "MSR"
            and integer(m["bytes"], 1, LIMIT)
            and integer(m["w"], 1)
            and m["w"] == (m["bytes"] + 639) // 640
            and hexstr(m["root"], 48)
            and isinstance(m["full"], list)
            and len(m["full"]) == 7
            and all(hexstr(x, 48) for x in m["full"])
            and isinstance(m["halves"], dict)
            and set(m["halves"]) == set(map(str, range(7))),
            "repair map",
        )
        for i, row in m["halves"].items():
            require(
                isinstance(row, dict)
                and set(row) == set(m["halves"]) - {i}
                and all(hexstr(x, 48) for x in row.values()),
                "half digests",
            )
        require(
            self.geo.satisfied(check_sigs(self.cfg, sigs, statement(body))),
            "manifest quorum",
        )

    def current(self, expected):
        """Require an independent pin. A valid old signature does not establish freshness."""
        with closing(self.db()) as db:
            row = db.execute(
                "SELECT id,body,sigs,activation FROM checkpoint ORDER BY seq DESC LIMIT 1"
            ).fetchone()
        require(row is not None and row[0] == expected, "missing or stale pin")
        body = decode(row[1])
        require(pin(body) == expected, "wrong checkpoint")
        self.check(body, decode(row[2]))
        require(self.audit(body, decode(row[3]))["pass_check"], "activation")
        return body

    def audit(self, body, report):
        nonce = report["nonce"]
        require(hexstr(nonce, 32), "challenge")
        seats = set()
        c = [0] * 7
        for seat, r, sig in report["receipts"]:
            require(
                integer(r, 0, 6)
                and seat in self.regions[r]
                and seat not in seats
                and pq.verify(
                    self.cfg.key_of[seat], receipt(body, seat, r, nonce), sig
                ),
                "receipt",
            )
            seats.add(seat)
            c[r] += 1
        b = body["budget"]
        rule = plan(self.geo, c, 5, [b] * 7)
        rule.update(counts=c, pass_check=rule["pass_check"] and min(c) >= 2 + b)
        return rule

    def verify_state(self, s, body):
        require(
            prepare(s, self.cfg, body["previous"], body["budget"]) == body,
            "noncanonical or mixed checkpoint",
        )
        restored = Ledger(self.genesis, snapshot=s, trusted_configs=(self.cfg.digest,))
        try:
            require(
                restored.config().digest == self.cfg.digest
                and restored.supply()["conserved"],
                "ledger invariant",
            )
        finally:
            restored.close()

    def collect(self, body, online, feed=None, repair=True):
        """Read back and challenge existing copies. Fill gaps before releasing a report."""
        nonce = secrets.token_hex(32)
        live = set(online) & self.cfg.eligible & set(self.holders)
        copies = [{} for _ in range(7)]
        failed = set()

        def accept(r, seat, data=None):
            h = self.holders[seat]
            try:
                if data is not None:
                    h.store(body, r, data)
                sig = h.attest(body, r, nonce)
                require(
                    pq.verify(
                        self.cfg.key_of[seat], receipt(body, seat, r, nonce), sig
                    ),
                    "invalid receipt",
                )
                copies[r][seat] = sig
            except (OSError, ValueError):
                failed.add(seat)

        for r, group in enumerate(self.regions):
            for seat in group:
                if seat in live:
                    accept(r, seat)
        missing = [r for r, g in enumerate(copies) if not g]
        required = body["budget"] + 2
        writes = 0
        received = 0
        method = "audit"
        m = body["code"]

        def fetch(r, target=None):
            nonlocal received
            for seat in list(copies[r]):
                try:
                    value = self.holders[seat].fetch(body, r, target)
                    received += len(value)
                    if target is None:
                        ec.verify(m, r, value)
                    else:
                        require(
                            len(value) == 64 * m["w"]
                            and ec.digest(value) == m["halves"][str(target)][str(r)],
                            "helper",
                        )
                    return value
                except (OSError, ValueError):
                    failed.add(seat)
                    copies[r].pop(seat, None)
            raise Reject("no helper")

        if repair:
            parts = {} if feed is None else feed
            targets = [r for r in missing if any(s in live for s in self.regions[r])]
            if feed is not None:
                method = "stage"
            elif targets and len(missing) <= 2:
                if len(missing) == 1:
                    i = missing[0]
                    try:
                        parts[i] = ec.fast(
                            m, i, {r: fetch(r, i) for r in range(7) if r != i}
                        )
                        method = "MSR"
                    except (ValueError, OSError):
                        pass
                if not parts:
                    good = {}
                    for r in range(7):
                        if not copies[r]:
                            continue
                        try:
                            good[r] = fetch(r)
                        except (OSError, ValueError):
                            continue
                        if len(good) == 5:
                            break
                    if len(good) == 5:
                        parts = ec.rebuild(m, good)
                        method = "MDS"
            for r, group in enumerate(self.regions):
                if len(copies[r]) >= required:
                    continue
                if not any(s in live and s not in copies[r] for s in group):
                    continue
                if r not in parts and copies[r]:
                    try:
                        parts[r] = fetch(r)
                    except (ValueError, OSError):
                        continue
                    if method == "audit":
                        method = "local"
                if r not in parts:
                    continue
                for seat in group:
                    if len(copies[r]) >= required:
                        break
                    if seat in live and seat not in copies[r]:
                        accept(r, seat, parts[r])
                        writes += int(seat in copies[r])
        report = {
            "nonce": nonce,
            "receipts": [
                [s, r, sig]
                for r, g in enumerate(copies)
                for s, sig in sorted(g.items())
            ],
        }
        stats = self.audit(body, report)
        available = sum(bool(g) for g in copies)
        stats.update(
            status=(
                "covered"
                if stats["pass_check"]
                else ("degraded" if available >= 5 else "unavailable")
            ),
            available=available,
            method=method,
            writes=writes,
            read_bytes=received,
            quorum_possible=self.geo.satisfied(live),
            initial_missing=missing,
            failed_attempt_seats=len(failed),
        )
        return stats, report

    def publish(self, s, body, sigs, online):
        self.check(body, sigs)
        self.verify_state(s, body)
        previous = body["previous"]
        if previous is not None:
            old = self.current(previous)
            require(
                body["step"] > old["step"] and body["budget"] >= old["budget"],
                "nonadvancing or weaker",
            )
        stats, report = self.collect(body, online, ec.encode(serialize(s), "MSR"))
        require(stats["pass_check"], "insufficient live receipts")
        with closing(self.db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute(
                "SELECT id FROM checkpoint ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            require((latest[0] if latest else None) == previous, "stale publication")
            db.execute(
                "INSERT INTO checkpoint(id,body,sigs,activation) VALUES(?,?,?,?)",
                (pin(body), encode(body), encode(sigs), encode(report)),
            )
        return pin(body)

    def tick(self, expected, online):
        return self.collect(self.current(expected), online)[0]

    def watch(self, expected, online, stop, emit, interval=30):
        require(interval > 0, "interval")
        while not stop.is_set():
            emit(self.tick(expected(), online()))
            stop.wait(interval)

    def recover(self, expected, online, path, *, costs=None):
        body = self.current(expected)
        live = set(online) & set(self.holders)
        if costs is not None:
            from .routes import parallel_read

            good = parallel_read(self.regions, self.holders, live, body, costs)
        else:
            good = {}
            for r, group in enumerate(self.regions):
                for seat in group:
                    if seat not in live:
                        continue
                    try:
                        data = self.holders[seat].fetch(body, r)
                        ec.verify(body["code"], r, data)
                        good[r] = data
                        break
                    except (ValueError, OSError):
                        continue
                if len(good) == 5:
                    break
        require(len(good) == 5, "less than five verified regions")
        s = json.loads(ec.restore(body["code"], good))
        self.verify_state(s, body)
        require(not os.path.lexists(path), "restore only to fresh path")
        self.current(expected)
        # O_EXCL inside Ledger plus caller-owned fresh directory. Never replace a live ledger.
        return Ledger(
            self.genesis, str(path), snapshot=s, trusted_configs=(self.cfg.digest,)
        )

    def recover_to_peer(self, expected, online, path, peer, *, costs=None):
        """Offline catch-up against a trusted, stopped local full ledger. Keep staging isolated."""
        ledger = self.recover(expected, online, path, costs=costs)
        try:
            with peer.mu:
                start = ledger.reg.step
                require(
                    peer.chain == ledger.chain
                    and peer.config().digest == self.cfg.digest
                    and peer.reg.step >= start
                    and peer.records[start - 1]["qc"]["value"]
                    == ledger.records[start - 1]["qc"]["value"],
                    "peer anchor",
                )
                for i in range(start, peer.reg.step):
                    ledger._apply_registry(peer.records[i])
                    require(
                        ledger.config().digest == self.cfg.digest, "membership changed"
                    )
                for i, cid in enumerate(peer.coin_history):
                    if cid not in ledger.spent:
                        ledger._apply_coin(peer.coin_record(i))
                require(
                    ledger.reg.head == peer.reg.head
                    and ledger.unspent() == peer.unspent()
                    and ledger.completed == peer.completed
                    and ledger.supply() == peer.supply()
                    and ledger.supply()["conserved"]
                    and {k: v["txid"] for k, v in ledger.spent.items()}
                    == {k: v["txid"] for k, v in peer.spent.items()},
                    "catch-up mismatch",
                )
            self.current(expected)
            return ledger
        except BaseException:
            ledger.close()
            raise


# Keep historical lab scripts and external imports working.
Vault = CheckpointStore
