"""Heal profile inside omuntad: distributed checkpoints over the authenticated P2P protocol.

Off by default (``[heal] enabled = false``). When enabled the node advertises
the versioned capability ``heal/2`` in its hello; heal messages are only sent
to, and only accepted from, sessions that advertised it. Peers without the
capability never see a heal message and keep working unchanged.

Threading and priorities
------------------------
Nothing here runs network waits or file work on the consensus event loop
or under the ledger lock. The only ledger access is an in-memory snapshot
taken in the same tick in which a checkpoint step is applied (``ledger.mu``
held for a memory copy, no I/O). Encoding, hashing, disk writes, reads and
the staging restore run in worker threads (``asyncio.to_thread``). Heal
frames use the lowest send priority with their own queue bound, so votes,
proposals and payments always go first; repair bytes have their own token
bucket, and every remote request has a timeout and is cancellable.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from ..core.codec import H, Reject, decode, encode, hexstr, integer, require
from ..core import pq
from . import coding as ec
from . import manifest as HM
from . import stream

log = logging.getLogger("omunta.heal")

TYPES = frozenset(("heal_propose", "heal_sign", "heal_store", "heal_ack", "heal_stored", "heal_release",
                   "heal_get_latest", "heal_latest", "heal_get", "heal_part", "heal_links"))


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        _sync_directory(path.parent)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _install_verified_fragment(staged: Path, destination: Path) -> None:
    os.replace(staged, destination)
    _sync_directory(destination.parent)
    _sync_directory(destination.parent.parent)


# ===================================================================== store
LEFTOVER_GRACE = 900               # seconds before an unreferenced fragment directory is removed
MAX_PARTIAL_FRAGMENTS = 16
PARTIAL_IDLE_SECONDS = 900
HOLD_FILE = "hold-checkpoints"   # operator maintenance hold (also used by the process probe)


@dataclass
class PartialFragment:
    have: set[int] = field(default_factory=set)
    touched: float = field(default_factory=time.monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    discarding: bool = False


def _read_fragment_chunk(path, index):
    with path.open("rb") as source:
        source.seek(index * HM.CHUNK)
        return source.read(HM.CHUNK)


class Store:
    """Fragments, replicated bundles and the restore job of one node.

    ``bundles/*.json`` are the replicated, self-verifying source of truth;
    ``index.db`` is only a cache and is rebuilt from them when missing or
    damaged. The job file makes restores crash-safe and idempotent."""

    def __init__(self, root: str):
        self.root = Path(root)
        for d in ("fragments", "bundles", "staging", "quarantine", "partial"):
            (self.root / d).mkdir(parents=True, exist_ok=True, mode=0o700)
        _sync_directory(self.root)
        _sync_directory(self.root.parent)
        self._discard_interrupted_uploads()
        self.index = self.root / "index.db"
        self.verified: set[str] = set()
        try:
            self._open_index()
        except sqlite3.DatabaseError:
            self.index.rename(self.root / "quarantine" / f"index-{int(time.time())}.db")
            self._open_index()
        self.rebuild_index()

    def _discard_interrupted_uploads(self) -> None:
        # The holder's chunk bitmap was in memory. A new process cannot
        # acknowledge any of those chunks without receiving them again.
        for path in (self.root / "partial").glob("*.tmp"):
            pin, separator, name = path.stem.partition(".")
            layout, region_separator, region = name.partition(".")
            if not (separator and region_separator and hexstr(pin, 32) and hexstr(layout, 32)
                    and region in {"0", "1", "2", "3", "4", "5", "6"}):
                continue
            try:
                path.unlink(missing_ok=True)
            except OSError:
                log.warning("could not discard interrupted Heal upload")

    def _open_index(self):
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS bundles(pin TEXT PRIMARY KEY, step INTEGER, layout TEXT)")
            db.execute("PRAGMA quick_check").fetchone()

    def rebuild_index(self) -> int:
        rows = []
        for f in sorted((self.root / "bundles").glob("*.json")):
            try:
                b = decode(f.read_bytes())
                rows.append((HM.pin(b["body"]), b["body"]["step"], HM.layout_id(b["layout"])))
            except (Reject, OSError, KeyError, TypeError, ValueError):
                f.rename(self.root / "quarantine" / f.name)
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute("DELETE FROM bundles")
            db.executemany("INSERT OR REPLACE INTO bundles VALUES(?,?,?)", rows)
        return len(rows)

    # ------------------------------------------------------------ bundles
    def save_bundle(self, bundle: dict) -> str:
        p = HM.pin(bundle["body"])
        atomic_write(self.root / "bundles" / f"{p}.json", encode(bundle))
        with closing(sqlite3.connect(self.index)) as db, db:
            db.execute("INSERT OR REPLACE INTO bundles VALUES(?,?,?)",
                       (p, bundle["body"]["step"], HM.layout_id(bundle["layout"])))
        self.verified.add(p)
        return p

    def bundle(self, p: str) -> dict | None:
        f = self.root / "bundles" / f"{p}.json"
        try:
            return decode(f.read_bytes())
        except (OSError, Reject):
            return None

    def pins(self) -> list[tuple[int, str]]:
        with closing(sqlite3.connect(self.index)) as db:
            return sorted(db.execute("SELECT step, pin FROM bundles").fetchall(), reverse=True)

    def latest(self, check) -> dict | None:
        for _, p in self.pins():
            b = self.bundle(p)
            if b is None:
                continue
            if p not in self.verified:
                try:
                    check(b)
                except (Reject, KeyError, TypeError, ValueError):
                    continue
                self.verified.add(p)
            return b
        return None

    # ---------------------------------------------------------- fragments
    def frag_path(self, p: str, lid: str, r: int) -> Path:
        require(hexstr(p, 32) and hexstr(lid, 32) and integer(r, 0, 6), "fragment id")
        return self.root / "fragments" / p / f"{lid}.{r}.part"

    def has(self, p, lid, r) -> bool:
        return self.frag_path(p, lid, r).exists()

    def held(self) -> list:
        out = []
        for d in (self.root / "fragments").iterdir():
            for f in d.glob("*.part"):
                lid, r, _ = f.name.split(".")
                out.append([d.name, lid, int(r)])
        return sorted(out)

    def partial_path(self, p, lid, r) -> Path:
        self.frag_path(p, lid, r)  # validate all components before using the path
        return self.root / "partial" / f"{p}.{lid}.{r}.tmp"

    def write_chunk(self, p, lid, r, i, size, data) -> None:
        tmp = self.partial_path(p, lid, r)
        mode = "r+b" if tmp.exists() else "w+b"
        with open(tmp, mode) as f:
            if mode == "w+b":
                f.truncate(size)
            f.seek(i * HM.CHUNK)
            f.write(data)

    def finish_fragment(self, layout: dict, r: int) -> str:
        """Verify and sync the staged fragment before atomically installing it."""
        p, lid = layout["pin"], HM.layout_id(layout)
        tmp = self.partial_path(p, lid, r)
        with open(tmp, "r+b") as f:
            digest = stream.verify_fragment(layout["code"], r, f)
            os.fsync(f.fileno())
        dest = self.frag_path(p, lid, r)
        dest.parent.mkdir(parents=True, exist_ok=True)
        _install_verified_fragment(tmp, dest)
        return digest

    def store_fragment(self, layout: dict, r: int, data: bytes) -> None:
        ec.verify(layout["code"], r, data)
        atomic_write(self.frag_path(layout["pin"], HM.layout_id(layout), r), data)

    def store_fragment_file(self, layout: dict, r: int, source: Path) -> str:
        dest = self.frag_path(layout["pin"], HM.layout_id(layout), r)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staged = Path(tmp) / "fragment"
            with source.open("rb") as original, staged.open("w+b") as output:
                shutil.copyfileobj(original, output, length=HM.CHUNK)
                output.flush()
                digest = stream.verify_fragment(layout["code"], r, output)
                os.fsync(output.fileno())
            _install_verified_fragment(staged, dest)
        return digest

    def read_fragment(self, layout: dict, r: int) -> bytes:
        size = 128 * layout["code"]["w"]
        with self.frag_path(layout["pin"], HM.layout_id(layout), r).open("rb") as f:
            data = f.read(size + 1)
        ec.verify(layout["code"], r, data)
        return data

    def verify_fragment_file(self, layout: dict, r: int) -> str:
        path = self.frag_path(layout["pin"], HM.layout_id(layout), r)
        with path.open("rb") as source:
            return stream.verify_fragment(layout["code"], r, source)

    def read_chunk(self, p, lid, r, i) -> bytes:
        return _read_fragment_chunk(self.frag_path(p, lid, r), i)

    def read_half_chunk(self, p, lid, r, target, i) -> bytes:
        """Chunk i of the MSR helper half (rows with bit ``target`` = 0)."""
        path = self.frag_path(p, lid, r)
        with path.open("rb") as f:
            size = os.fstat(f.fileno()).st_size
            require(size > 0 and size % 128 == 0, "fragment size")
            w = size // 128
            remaining = min(HM.CHUNK, 64 * w - i * HM.CHUNK)
            row, offset = divmod(i * HM.CHUNK, w)
            rows = [j for j in range(128) if not j & (1 << target)]
            data = bytearray()
            while remaining > 0:
                n = min(remaining, w - offset)
                f.seek(rows[row] * w + offset)
                block = f.read(n)
                require(len(block) == n, "short helper half")
                data.extend(block)
                remaining -= n
                row += 1
                offset = 0
        return bytes(data)

    def gc(self, retain: int, protect: set = frozenset()) -> list[str]:
        """Keep the newest ``retain`` released bundles (never fewer than two:
        the newest and the last fallback). Older fragments and bundles go
        only after a newer *released and verified* bundle is stored."""
        retain = max(2, int(retain))
        pins = self.pins()
        keep = {p for _, p in pins[:retain]} | set(protect)
        removed = []
        for _, p in pins[retain:]:
            if p in keep:
                continue
            shutil.rmtree(self.root / "fragments" / p, ignore_errors=True)
            try:
                (self.root / "bundles" / f"{p}.json").unlink()
            except FileNotFoundError:
                pass
            removed.append(p)
        if removed:
            with closing(sqlite3.connect(self.index)) as db, db:
                db.executemany("DELETE FROM bundles WHERE pin=?", [(p,) for p in removed])
        now = time.time()
        for d in (self.root / "fragments").iterdir():
            if d.name in keep or (self.root / "bundles" / f"{d.name}.json").exists():
                continue
            try:
                young = now - d.stat().st_mtime < LEFTOVER_GRACE
            except FileNotFoundError:
                continue
            if not young:   # a fresh directory may be a push whose release is still on its way
                shutil.rmtree(d, ignore_errors=True)   # unreferenced leftovers of aborted attempts
        return removed

    # ---------------------------------------------------------------- job
    def job(self) -> dict | None:
        try:
            return json.loads((self.root / "job.json").read_text())
        except (OSError, ValueError):
            return None

    def set_job(self, job: dict | None) -> None:
        if job is None:
            try:
                (self.root / "job.json").unlink()
            except FileNotFoundError:
                pass
            return
        atomic_write(self.root / "job.json", json.dumps(job, sort_keys=True).encode())

    def apply_staged(self, ledger_path: str) -> dict | None:
        """Idempotent swap of a verified staging ledger into place. Runs before
        the ledger is opened; a crash at any point repeats or skips safely."""
        job = self.job()
        if not job or job.get("state") != "staged":
            return job
        staged = Path(job["path"])
        live = Path(ledger_path)
        if staged.exists():
            q = self.root / "quarantine" / f"replaced-{int(time.time())}"
            q.mkdir(parents=True, exist_ok=True)
            for ext in ("", "-wal", "-shm"):
                src = Path(str(live) + ext)
                if src.exists():
                    os.replace(src, q / (src.name))
            os.replace(staged, live)
            dirfd = os.open(live.parent, os.O_RDONLY)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        elif not live.exists():
            job["state"] = "failed"
            job["error"] = "staged ledger vanished"
            self.set_job(job)
            return job
        job["state"] = "swapped"
        job["swapped_at"] = time.time()
        self.set_job(job)
        return job


# ================================================================== helpers
class Bucket:
    def __init__(self, rate: float):
        self.rate, self.tokens, self.t = rate, rate, time.monotonic()

    async def take(self, n: int) -> None:
        while True:
            now = time.monotonic()
            self.tokens = min(self.rate, self.tokens + (now - self.t) * self.rate)
            self.t = now
            if self.tokens >= min(n, self.rate):
                self.tokens -= n
                return
            await asyncio.sleep((min(n, self.rate) - self.tokens) / self.rate)


def proposer_rank(chain: str, step: int, eligible) -> list[str]:
    return sorted(eligible, key=lambda s: H([HM.DOMAIN, "proposer", chain, step, s]))


def check_restored(ledger, snap, body, cfg) -> None:
    """Restored ledger reproduces the manifest and the ledger invariants."""
    HM.body_matches_snapshot(body, snap, cfg)
    require(ledger.reg.step == body["step"] and ledger.reg.head == body["head"], "restored head")
    require(ledger.config().digest == cfg.digest and ledger.supply()["conserved"], "restored invariants")


def ledger_view(ledger) -> dict:
    """Comparable state: head, spent coins with txids, UTXOs, open multi-input
    transactions, fees, reserves and supply, mandate (registry state root)."""
    from ..core.registry import Registry
    with ledger.mu:
        return {"step": ledger.reg.step, "head": ledger.reg.head, "root": Registry.state_root(ledger.reg),
                "spent": {k: v["txid"] for k, v in ledger.spent.items()},
                "unspent": sorted(ledger.unspent()), "completed": dict(ledger.completed),
                "failed": sorted(ledger.failed),
                "open": sorted(t for t in ledger.txs if t not in ledger.completed and t not in ledger.failed),
                "supply": ledger.supply(), "halted": dict(ledger.halted)}


def stage_restore(genesis: dict, cfg, body: dict, data: bytes | Path, path: Path, attestations: list) -> dict:
    """Worker thread: decode, verify, build in an isolated new path, close,
    reopen (full replay and re-verification) and compare."""
    from ..ledger import Ledger
    if isinstance(data, Path):
        with data.open("rb") as source:
            snap = json.load(source)
    else:
        snap = json.loads(data)
    snap["attestations"] = attestations     # quorum state attestations travel in the bundle
    HM.body_matches_snapshot(body, snap, cfg)
    require(not path.exists(), "restore only into a fresh path")
    path.parent.mkdir(parents=True, exist_ok=True)
    first = Ledger(genesis, str(path), snapshot=snap, trusted_configs=(cfg.digest,))
    try:
        check_restored(first, snap, body, cfg)
        a = ledger_view(first)
    finally:
        first.close()
    # The snapshot and first ledger both retain parsed certificates. Release
    # them before the independent replay opens and builds a second ledger.
    del first, snap
    again = Ledger(genesis, str(path))
    try:
        b = ledger_view(again)
    finally:
        again.close()
    require(a == b, "reopened staging ledger differs")
    return {"step": a["step"], "head": a["head"], "coins": len(a["spent"]), "conserved": a["supply"]["conserved"]}


def stage_recovery_candidate(genesis, cfg, body, data, path, attestations):
    """Reuse one private candidate slot after failed or interrupted restores."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    return stage_restore(genesis, cfg, body, data, path, attestations)


def _update_recovery_file(path: Path, offset: int, data: bytes, size: int) -> None:
    """Keep already downloaded chunks while bounding the staging file's size."""
    with path.open("r+b" if path.exists() else "w+b") as output:
        output.truncate(size)
        if data:
            output.seek(offset)
            output.write(data)


async def _complete_file_operation(operation, *args, **kwargs):
    task = asyncio.create_task(asyncio.to_thread(operation, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


def _check_recovery_file(path, layout, region, index=None):
    with path.open("rb") as fragment:
        if index is None:
            stream.verify_fragment(layout["code"], region, fragment)
        else:
            fragment.seek(index * HM.CHUNK)
            HM.check_chunk(layout, region, index, fragment.read(HM.CHUNK))


def _check_helper_file(path, layout, target, region):
    with path.open("rb") as source:
        stream.verify_helper(layout["code"], target, region, source)


# ================================================================== service
class HealService:
    def __init__(self, daemon, cfg: dict):
        self.d = daemon
        self.cfg = cfg
        self.enabled = bool(cfg.get("enabled"))
        self.store: Store | None = daemon.heal_store
        if self.store is None:
            self.enabled = False
        self.interval = max(1, int(cfg.get("interval", 4)))
        self.budget = int(cfg.get("budget", 0))
        self.timeout = float(cfg.get("request_timeout", 5.0))
        self.rate = Bucket(max(1, int(cfg.get("repair_rate_mib", 4))) * 1024 * 1024)
        self.facts: dict[int, dict] = {}
        self.seen_step = -1
        self.pending: dict[str, dict] = {}      # pin -> proposer state
        self.partial: dict[tuple, PartialFragment] = {}
        self.waiters: dict[tuple, asyncio.Future] = {}
        self.latest_replies: dict[str, dict] = {}
        self.early: dict[str, tuple] = {}
        self.pulling: dict[str, float] = {}
        self.rtt: dict[str, float] = {}
        self.tasks: set = set()
        self.stats = {"proposed": 0, "released": 0, "stored": 0, "served_bytes": 0, "fetched_bytes": 0,
                      "repairs": 0, "audits": 0, "audit_failures": 0, "wan_bytes_out": 0, "wan_bytes_in": 0,
                      "restore": None, "last_release_step": None, "redundant_at": None,
                      "own_fragment_step": None}
        self.verified_manifests: set[str] = set()
        self.next_audit = 0.0
        self.restoring = False

    # ------------------------------------------------------------ plumbing
    def caps(self) -> list:
        if not self.enabled:
            return []
        return [HM.CAP] + ([HM.CAP_COMPACT] if self.cfg.get("compact") else [])

    def handles(self, msg) -> bool:
        return self.enabled and msg.get("t") in TYPES

    @property
    def node(self):
        return self.d.node

    @property
    def ledger(self):
        return self.d.node.ledger

    def _spawn(self, coro):
        t = asyncio.ensure_future(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)
        t.add_done_callback(lambda x: x.cancelled() or not x.exception() or
                            log.warning("heal task failed: %r", x.exception()))
        return t

    def start(self):
        if not self.enabled:
            return
        try:
            HM.require_geometry(self.ledger.config())
        except Reject as e:
            log.error("heal disabled: %s", e)
            self.enabled = False
            return
        job = self.store.job()
        if self.d.lost_ledger and (job is None or job.get("state") not in ("staged", "swapped")):
            self.restoring = True
            self.node.sync_paused = True
            self._spawn(self.restore())
        elif job and job.get("state") == "swapped":
            self.stats["restore"] = dict(job)

    async def stop(self):
        for t in list(self.tasks):
            t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    def seat_conns(self) -> dict:
        """seat -> live heal-capable session of its current occupant."""
        reg = self.ledger.reg
        out = {}
        for seat, info in reg.s["seats"].items():
            occ = info.get("occupant")
            key = reg.s["ops"].get(occ, {}).get("p2p") if occ is not None else None
            c = self.d.p2p.conns.get(key) if key else None
            if c is not None and not c.closed and HM.CAP in self.d.p2p.peer_caps(c):
                out[seat] = c
        return out

    def cap_conns(self) -> list:
        return [c for c in self.d.p2p.conns.values() if not c.closed and HM.CAP in self.d.p2p.peer_caps(c)]

    def send(self, conn, msg) -> bool:
        ok = self.d.p2p.send(conn, msg)
        if ok:
            self.stats["wan_bytes_out"] += len(encode(msg))
        return ok

    def own_seat(self):
        return self.node.seat() if self.node.signer is not None else None

    def can_sign(self) -> bool:
        s = self.node.signer
        return s is not None and s.locked is None and s.paused is None and self.own_seat() in self.ledger.config().eligible

    def region_of(self, seat) -> int | None:
        for i, (_, group) in enumerate(self.ledger.config().geometry.regions):
            if seat in group:
                return i
        return None

    def check(self, bundle):
        return HM.check_bundle(bundle, self.ledger.config(), self.ledger.chain, int(time.time()))

    # ---------------------------------------------------------------- tick
    def tick(self, now: float) -> None:
        if not self.enabled or self.restoring:
            return
        led = self.ledger
        step = led.reg.step
        if step != self.seen_step:
            self.seen_step = step
            if step >= self.interval and step % self.interval == 0:
                self._checkpoint_step(step)
        for st in [s for s in self.facts if s < step - 4 * self.interval]:
            del self.facts[st]
        if now >= self.next_audit:
            self.next_audit = now + max(5, int(self.cfg.get("audit_seconds", 30)))
            self._spawn(self.audit())

    def _previous(self, step):
        """Predecessor = newest *released* checkpoint this node holds below
        ``step``. Never derived from unreleased local facts: a node that
        restarted (empty facts) would otherwise sign a different lineage at
        every later checkpoint and the manifest quorum could split for good."""
        for st, p in self.store.pins():
            if st < step and self._held_release(p):
                return p
        return None

    def _held_release(self, p) -> bool:
        if p in self.store.verified:
            return True
        b = self.store.bundle(p)
        if b is None:
            return False
        try:
            self.check(b)
        except (Reject, KeyError, TypeError, ValueError):
            return False
        self.store.verified.add(p)
        return True

    def _agreed(self, body, local):
        """Local facts adjusted to the proposer's predecessor when that is a
        released checkpoint this node holds (or none, if it holds none).
        Every state field must still match exactly; None means no signature."""
        if local is None:
            return None
        if local == body:
            return local
        if any(local[k] != body[k] for k in HM.BODY_FIELDS if k != "previous"):
            return None
        prev = body["previous"]
        if prev is None:
            ok = local["previous"] is None
        else:
            row = [st for st, p in self.store.pins() if p == prev]
            ok = bool(row) and row[0] < body["step"] and self._held_release(prev)
        return dict(local, previous=prev) if ok else None

    def _checkpoint_step(self, step):
        try:
            facts = HM.local_facts(self.ledger, self._previous(step), self.budget)
        except Reject as e:
            log.debug("no checkpoint facts at %d: %s", step, e)
            return
        self.facts[step] = facts
        if not self.can_sign() or (self.store.root / HOLD_FILE).exists():
            return                     # maintenance hold: facts kept, nothing proposed or co-signed
        for p, (b, conn) in list(self.early.items()):
            if b["step"] <= step:
                del self.early[p]
                if self._agreed(b, facts) is not None and not conn.closed:
                    self._spawn(self._m_propose({"body": b}, conn))
        cfg = self.ledger.config()
        rank = proposer_rank(self.ledger.chain, step, cfg.eligible)
        me = self.own_seat()
        if me in rank[:2]:
            from .. import snapshot as SN
            snap = SN.export(self.ledger, compact=False)     # memory copy in this tick, no I/O
            delay = 0.0 if rank[0] == me else 3 * self.ledger.params.round_seconds
            self._spawn(self.propose(facts, snap, delay))

    def _local(self, step):
        return self.facts.get(step) or {}

    # ------------------------------------------------------------ proposer
    async def propose(self, body, snap, delay):
        if delay:
            await asyncio.sleep(delay)
            if any(st == body["step"] for st, _ in self.store.pins()):
                return
        with tempfile.TemporaryDirectory(dir=self.store.root / "staging") as tmp:
            layout, parts = await _complete_file_operation(HM.make_layout_files, body, snap, Path(tmp))
            await self._release_proposal(body, snap["anchor"], layout, parts)

    async def _release_proposal(self, body, anchor, layout, parts):
        p = layout["pin"]
        st = {"body": body, "sigs": {}, "atts": {}, "receipts": {}, "layout": layout, "acks": {}}
        self.pending[p] = st
        self.stats["proposed"] += 1
        try:
            msig, asig = self.node.signer.sign_checkpoint(body, body)   # body is this node's own facts
            me = self.own_seat()
            st["sigs"][me], st["atts"][me] = msig, asig
            for c in self.seat_conns().values():
                self.send(c, {"t": "heal_propose", "body": body})
            cfg = self.ledger.config()
            deadline = time.monotonic() + 4 * self.ledger.params.round_seconds
            while not cfg.geometry.satisfied(set(st["sigs"])) and time.monotonic() < deadline:
                await asyncio.sleep(0.1)
            require(cfg.geometry.satisfied(set(st["sigs"])), "manifest quorum not reached")
            sigs = [[s, st["sigs"][s]] for s in sorted(st["sigs"])]
            atts = [[s, st["atts"][s]] for s in sorted(st["atts"])]
            nonce, expires = secrets.token_hex(32), int(time.time()) + HM.RECEIPT_TTL
            conns = self.seat_conns()
            jobs = []
            for r, (_, group) in enumerate(cfg.geometry.regions):
                for seat in group:
                    if seat == me:
                        jobs.append(self._self_store(layout, parts[r], r, nonce, expires, st))
                    elif seat in conns:
                        jobs.append(self._push(conns[seat], seat, body, sigs, layout, parts[r], r, nonce, expires, st))
            results = await asyncio.gather(*jobs, return_exceptions=True)
            for res in results:
                if isinstance(res, BaseException):
                    log.info("heal push failed: %r", res)
            receipts = [st["receipts"][s] for s in sorted(st["receipts"])]
            counts = HM.check_receipts(cfg, self.ledger.chain, body, layout, receipts, int(time.time()))
            rule = HM.coverage(cfg, counts, body["budget"])
            if not rule["pass_check"]:
                log.warning("checkpoint %d withheld: coverage %s", body["step"], counts)
                return
            bundle = {"body": body, "sigs": sigs, "attestations": atts, "layout": layout, "receipts": receipts,
                      "anchor": anchor}
            self.check(bundle)
            await asyncio.to_thread(self.store.save_bundle, bundle)
            self.stats["released"] += 1
            self.stats["last_release_step"] = body["step"]
            for c in self.cap_conns():
                self.send(c, {"t": "heal_release", "pin": p, "step": body["step"]})
            await asyncio.to_thread(self.store.gc, int(self.cfg.get("retain", 2)))
            log.info("checkpoint %d released, pin %s, receipts %s", body["step"], p[:16], counts)
        finally:
            self.pending.pop(p, None)

    async def _self_store(self, layout, source, r, nonce, expires, st):
        digest = await _complete_file_operation(self.store.store_fragment_file, layout, r, source)
        me = self.own_seat()
        sig = self.node.signer.sign_storage_receipt(layout["pin"], me, r, HM.layout_id(layout),
                                                     digest, nonce, expires)
        st["receipts"][me] = [me, r, nonce, expires, sig]

    async def _push(self, conn, seat, body, sigs, layout, source, r, nonce, expires, st):
        lid = HM.layout_id(layout)
        n = len(layout["chunks"][r])
        skey = ("stored", layout["pin"], lid, seat)
        stored = asyncio.get_running_loop().create_future()
        self.waiters[skey] = stored      # registered first: the receipt can overtake the last ack
        try:
            await self._push_chunks(conn, seat, body, sigs, layout, source, r, nonce, expires, lid, n)
            st["receipts"][seat] = await asyncio.wait_for(stored, self.timeout * 2)
        except asyncio.TimeoutError:
            log.info("heal push to %s: no receipt", seat)
        finally:
            self.waiters.pop(skey, None)

    async def _push_chunks(self, conn, seat, body, sigs, layout, source, r, nonce, expires, lid, n):
        for i in range(n):
            chunk = await _complete_file_operation(_read_fragment_chunk, source, i)
            key = ("ack", layout["pin"], lid, r, i, seat)
            fut = asyncio.get_running_loop().create_future()
            self.waiters[key] = fut
            try:
                await self.rate.take(len(chunk))
                msg = {"t": "heal_store", "body": body, "sigs": sigs, "layout": layout, "r": r, "i": i,
                       "nonce": nonce, "expires": expires, "data": chunk.hex()}
                for _ in range(20):
                    if self.send(conn, msg):
                        break
                    await asyncio.sleep(0.2)      # backpressure: queue full, consensus first
                else:
                    raise asyncio.TimeoutError("send queue stayed full")
                if i < n - 1:
                    await asyncio.wait_for(fut, self.timeout * 2)
            finally:
                self.waiters.pop(key, None)

    # ------------------------------------------------------------ messages
    async def on_message(self, msg, conn):
        if HM.CAP not in self.d.p2p.peer_caps(conn):
            return       # only explicitly compatible sessions
        self.stats["wan_bytes_in"] += len(encode(msg))
        try:
            await getattr(self, "_m_" + msg["t"][5:])(msg, conn)
        except (Reject, KeyError, TypeError, ValueError, OSError) as e:
            log.debug("heal %s rejected: %s", msg.get("t"), e)

    async def _m_propose(self, msg, conn):
        body = msg["body"]
        HM.check_body(body)
        if not self.can_sign():
            return
        local = self.facts.get(body["step"])
        if local is None and body["step"] > self.ledger.reg.step and len(self.early) < 8:
            self.early[HM.pin(body)] = (body, conn)    # answered once this node certified the step itself
            return
        local = self._agreed(body, local)
        if local is None:
            return          # never sign a state this node did not certify locally
        m, a = self.node.signer.sign_checkpoint(body, local)
        self.send(conn, {"t": "heal_sign", "pin": HM.pin(body), "seat": self.own_seat(), "m": m, "a": a})

    async def _m_sign(self, msg, conn):
        st = self.pending.get(msg["pin"])
        if st is None:
            return
        cfg = self.ledger.config()
        seat = msg["seat"]
        require(seat in cfg.eligible and self.d._seat_of_conn(conn) == seat, "signer session")
        from .. import snapshot as SN
        b = st["body"]
        require(pq.verify(cfg.key_of[seat], HM.statement(b), msg["m"]), "manifest signature")
        require(pq.verify(cfg.key_of[seat], SN.attestation_message(b["chain"], b["step"], b["head"], b["root"],
                                                                     b["coins"], b["configs"]), msg["a"]),
                "attestation signature")
        st["sigs"][seat], st["atts"][seat] = msg["m"], msg["a"]

    async def _m_store(self, msg, conn):
        body, layout, r, i = msg["body"], msg["layout"], msg["r"], msg["i"]
        HM.check_body(body)
        cfg = self.ledger.config()
        require(body["chain"] == self.ledger.chain and body["config"] == cfg.digest, "store context")
        me = self.own_seat()
        require(self.can_sign() and self.region_of(me) == r, "not a holder of this region")
        p = HM.pin(body)
        if p not in self.verified_manifests:
            HM.check_manifest_sigs(cfg, body, msg["sigs"])
            self.verified_manifests.add(p)
        HM.check_layout(layout, body)
        require(integer(msg["expires"]) and hexstr(msg["nonce"], 32), "store nonce")
        require(type(msg["data"]) is str and len(msg["data"]) <= 2 * HM.CHUNK, "chunk size")
        data = bytes.fromhex(msg["data"])
        HM.check_chunk(layout, r, i, data)
        lid = HM.layout_id(layout)
        key = (p, lid, r)
        if key not in self.partial:
            require(len(self.partial) < MAX_PARTIAL_FRAGMENTS, "too many partial fragments")
            self.partial[key] = PartialFragment()
        part = self.partial[key]
        async with part.lock:
            require(self.partial.get(key) is part and not part.discarding, "partial fragment closed")
            try:
                size = 128 * layout["code"]["w"]
                await _complete_file_operation(self.store.write_chunk, p, lid, r, i, size, data)
                part.have.add(i)
                self.send(conn, {"t": "heal_ack", "pin": p, "lid": lid, "r": r, "i": i, "seat": me})
                if len(part.have) == len(layout["chunks"][r]):
                    digest = await _complete_file_operation(self.store.finish_fragment, layout, r)
                    del self.partial[key]
                    sig = self.node.signer.sign_storage_receipt(p, me, r, lid, digest, msg["nonce"], msg["expires"])
                    self.stats["stored"] += 1
                    self.send(conn, {"t": "heal_stored", "pin": p, "lid": lid, "seat": me,
                                     "receipt": [me, r, msg["nonce"], msg["expires"], sig]})
            finally:
                part.touched = time.monotonic()

    async def _expire_partial(self, now):
        for key, part in list(self.partial.items()):
            if (self.partial.get(key) is not part or part.discarding or part.lock.locked()
                    or now - part.touched < PARTIAL_IDLE_SECONDS):
                continue
            part.discarding = True
            try:
                path = self.store.partial_path(*key)
                await _complete_file_operation(path.unlink, missing_ok=True)
            except OSError:
                log.warning("could not discard idle partial Heal fragment")
            else:
                del self.partial[key]
            finally:
                part.discarding = False

    async def _m_ack(self, msg, conn):
        fut = self.waiters.get(("ack", msg["pin"], msg["lid"], msg["r"], msg["i"], msg["seat"]))
        if fut is not None and not fut.done() and self.d._seat_of_conn(conn) == msg["seat"]:
            fut.set_result(True)

    async def _m_stored(self, msg, conn):
        fut = self.waiters.get(("stored", msg["pin"], msg["lid"], msg["seat"]))
        if fut is not None and not fut.done() and self.d._seat_of_conn(conn) == msg["seat"]:
            fut.set_result(msg["receipt"])

    async def _m_release(self, msg, conn):
        """Announcement of a released pin; the full bundle is pulled once."""
        if "bundle" not in msg:
            p = msg["pin"]
            require(hexstr(p, 32) and integer(msg["step"]), "release announcement")
            if self.store.bundle(p) is not None or time.time() - self.pulling.get(p, 0) < 20:
                return
            self.pulling[p] = time.time()
            self.send(conn, {"t": "heal_get_latest", "nonce": "00" * 32, "want": p, "pull": True})
            return
        bundle = msg["bundle"]
        p = HM.pin(bundle["body"])
        self.pulling.pop(p, None)
        if self.store.bundle(p) is not None:
            return
        self.check(bundle)
        await asyncio.to_thread(self.store.save_bundle, bundle)
        await asyncio.to_thread(self.store.gc, int(self.cfg.get("retain", 2)))

    async def _m_get_latest(self, msg, conn):
        """Small summary by default; the full bundle (about 0.7 MB of
        signatures) only when the asker names the pin it wants."""
        want = msg.get("want")
        if msg.get("pull") and want is not None and hexstr(want, 32):
            full = self.store.bundle(want)
            if full is not None:
                self.send(conn, {"t": "heal_release", "bundle": full})
            return
        b = self.store.latest(self.check)
        full = None
        if want is not None:
            full = self.store.bundle(want) if hexstr(want, 32) else None
        self.send(conn, {"t": "heal_latest", "nonce": msg["nonce"], "step": self.ledger.reg.step,
                         "pin": HM.pin(b["body"]) if b else None, "bundle_step": b["body"]["step"] if b else 0,
                         "bundle": full, "held": self.store.held()[:64] if b else []})

    async def _m_latest(self, msg, conn):
        seat = self.d._seat_of_conn(conn)
        if seat is not None and msg.get("nonce") == getattr(self, "latest_nonce", None):
            require(msg["pin"] is None or hexstr(msg["pin"], 32), "latest pin")
            require(integer(msg["bundle_step"]), "latest step")
            self.latest_replies[seat] = {"step": msg["step"], "pin": msg["pin"], "bundle_step": msg["bundle_step"],
                                         "bundle": msg.get("bundle"), "held": msg["held"], "conn": conn}

    async def _m_get(self, msg, conn):
        p, lid, r, i = msg["pin"], msg["lid"], msg["r"], msg["i"]
        half = msg.get("half")
        require(integer(i, 0, 4096) and (half is None or (integer(half, 0, 6) and half != r)), "chunk index")
        reply = {"t": "heal_part", "pin": p, "lid": lid, "r": r, "i": i, "data": None}
        if half is not None:
            reply["half"] = half
        if not self.store.has(p, lid, r):
            self.send(conn, reply)
            return
        if half is None:
            data = await asyncio.to_thread(self.store.read_chunk, p, lid, r, i)
        else:
            data = await asyncio.to_thread(self.store.read_half_chunk, p, lid, r, half, i)
        await self.rate.take(len(data))
        self.stats["served_bytes"] += len(data)
        delay = float(os.environ.get("OMUNTA_HEAL_SLOW", "0") or 0)   # test-only slow source
        if delay:
            await asyncio.sleep(delay)
        reply["data"] = data.hex()
        self.send(conn, reply)

    async def _m_part(self, msg, conn):
        fut = self.waiters.get(("part", conn.peer_key, msg["pin"], msg["lid"], msg["r"], msg["i"], msg.get("half")))
        if fut is not None and not fut.done():
            fut.set_result(msg["data"])

    async def _m_links(self, msg, conn):
        return   # link hints are measured locally in this stage (see docs); never affect membership

    # ----------------------------------------------------------- fetching
    async def _fetch_full_chunk(self, conn, layout, lid, r, i):
        p = layout["pin"]
        key = ("part", conn.peer_key, p, lid, r, i, None)
        fut = asyncio.get_running_loop().create_future()
        self.waiters[key] = fut
        t0 = time.monotonic()
        try:
            require(self.send(conn, {"t": "heal_get", "pin": p, "lid": lid, "r": r, "i": i}), "send queue full")
            hexdata = await asyncio.wait_for(fut, self.timeout)
        finally:
            self.waiters.pop(key, None)
        require(type(hexdata) is str and len(hexdata) <= 2 * HM.CHUNK, "holder has no data")
        data = bytes.fromhex(hexdata)
        HM.check_chunk(layout, r, i, data)
        elapsed = time.monotonic() - t0
        self.rtt[conn.peer_key] = 0.7 * self.rtt.get(conn.peer_key, elapsed) + 0.3 * elapsed
        self.stats["fetched_bytes"] += len(data)
        return data

    async def fetch_fragment(self, conn, layout, r) -> bytes:
        """Chunked, length-checked, digest-checked fetch from one holder."""
        lid = HM.layout_id(layout)
        frag = b"".join([await self._fetch_full_chunk(conn, layout, lid, r, i)
                         for i in range(len(layout["chunks"][r]))])
        ec.verify(layout["code"], r, frag)
        return frag

    async def fetch_fragment_file(self, conn, layout, r, destination: Path) -> Path:
        """Resume from disk, rechecking each cached chunk against this layout."""
        lid = HM.layout_id(layout)
        size = 128 * layout["code"]["w"]
        await _complete_file_operation(_update_recovery_file, destination, 0, b"", size)
        for i in range(len(layout["chunks"][r])):
            try:
                await asyncio.to_thread(_check_recovery_file, destination, layout, r, i)
            except Reject:
                data = await self._fetch_full_chunk(conn, layout, lid, r, i)
                await _complete_file_operation(_update_recovery_file, destination, i * HM.CHUNK, data, size)
        await asyncio.to_thread(_check_recovery_file, destination, layout, r)
        return destination

    async def _fetch_helper_chunks(self, conn, layout, r, target):
        p, lid = layout["pin"], HM.layout_id(layout)
        size = 64 * layout["code"]["w"]
        for i, offset in enumerate(range(0, size, HM.CHUNK)):
            key = ("part", conn.peer_key, p, lid, r, i, target)
            fut = asyncio.get_running_loop().create_future()
            self.waiters[key] = fut
            try:
                require(self.send(conn, {"t": "heal_get", "pin": p, "lid": lid, "r": r, "i": i, "half": target}),
                        "send queue full")
                hexdata = await asyncio.wait_for(fut, self.timeout)
            finally:
                self.waiters.pop(key, None)
            expected = min(HM.CHUNK, size - offset)
            require(type(hexdata) is str and len(hexdata) == 2 * expected, "helper piece length")
            data = bytes.fromhex(hexdata)
            require(len(data) == expected, "helper piece length")
            yield offset, data

    async def fetch_half(self, conn, layout, r, target) -> bytes:
        """Receive a verified helper half in memory."""
        data = b"".join([part async for _, part in self._fetch_helper_chunks(conn, layout, r, target)])
        require(ec.digest(data) == layout["code"]["halves"][str(target)][str(r)], "helper half")
        self.stats["fetched_bytes"] += len(data)
        return data

    async def fetch_half_file(self, conn, layout, r, target, path: Path) -> Path:
        size = 64 * layout["code"]["w"]
        async for offset, part in self._fetch_helper_chunks(conn, layout, r, target):
            await _complete_file_operation(_update_recovery_file, path, offset, part, size)
        await _complete_file_operation(_check_helper_file, path, layout, target, r)
        self.stats["fetched_bytes"] += size
        return path

    async def _collect_helpers(self, holders, target, fetch):
        async def one(r):
            for c in sorted(holders.get(r, []), key=lambda c: self.rtt.get(c.peer_key, 1.0)):
                try:
                    return r, await fetch(c, r)
                except (Reject, ValueError, asyncio.TimeoutError, OSError):
                    continue
            return r, None
        tasks = [asyncio.create_task(one(r)) for r in range(7) if r != target]
        try:
            got = dict(await asyncio.gather(*tasks))
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        require(all(v is not None for v in got.values()), "six helper halves required")
        return got

    async def repair_msr(self, layout, holders, target) -> bytes:
        """Single-fragment repair from six helper halves of the other regions in parallel."""
        got = await self._collect_helpers(
            holders, target, lambda conn, region: self.fetch_half(conn, layout, region, target),
        )
        return await asyncio.to_thread(ec.fast, layout["code"], target, got)

    async def fetch_five(self, layout, holders: dict, exclude: set = frozenset(), *, directory=None) -> dict:
        """One task per region in parallel, sorted by locally measured RTT;
        the first five verified regions win, the rest are cancelled."""
        good = {}
        done = asyncio.Event()

        async def region(r):
            cands = sorted(holders.get(r, []), key=lambda c: self.rtt.get(c.peer_key, 1.0))
            for c in cands:
                if done.is_set():
                    return
                try:
                    if directory is None:
                        good[r] = await self.fetch_fragment(c, layout, r)
                    else:
                        good[r] = await self.fetch_fragment_file(c, layout, r, directory / f"{r}.part")
                    if len(good) >= 5:
                        done.set()
                    return
                except (Reject, ValueError, asyncio.TimeoutError, OSError):
                    continue     # next independent source; a timeout proves nothing about keys

        jobs = [asyncio.ensure_future(region(r)) for r in range(7) if r not in exclude and holders.get(r)]
        waiter = asyncio.ensure_future(done.wait())
        try:
            await asyncio.wait(jobs + [waiter], return_when=asyncio.FIRST_COMPLETED)
            while not done.is_set() and any(not j.done() for j in jobs):
                await asyncio.wait([j for j in jobs if not j.done()] + [waiter], return_when=asyncio.FIRST_COMPLETED)
        finally:
            for j in jobs:
                j.cancel()
            waiter.cancel()
            await asyncio.gather(*jobs, waiter, return_exceptions=True)
        require(len(good) >= 5, "less than five verified fragment types: no release from this set")
        return dict(list(good.items())[:5])

    def holders_for(self, layout, replies=None) -> dict:
        lid = HM.layout_id(layout)
        conns = self.seat_conns()
        out = {}
        for r, (_, group) in enumerate(self.ledger.config().geometry.regions):
            out[r] = [conns[s] for s in group if s in conns]
        if replies:
            have = {s for s, rep in replies.items() if [layout["pin"], lid] in [h[:2] for h in rep.get("held", [])]}
            for r in out:
                out[r] = [c for c in out[r] if self.d._seat_of_conn(c) in have] or out[r]
        return out

    # ------------------------------------------------------------- restore
    def freshness_floor(self, replies: dict) -> tuple[int, list]:
        """Freshness rule: summaries from a double quorum of *other* seats over
        authenticated sessions. Returns the 10th-highest reported release step
        (with at most 9 faulty seats one honest reporter is at or above it)
        and the reported pins, newest first. An isolated valid old pin
        proves nothing."""
        cfg = self.ledger.config()
        own = self.own_seat()
        seats = {s for s in replies if s != own and s in cfg.eligible}
        require(cfg.geometry.satisfied(seats), "no fresh authenticated quorum: observer only")
        steps = sorted((replies[s]["bundle_step"] for s in seats), reverse=True)
        floor = steps[cfg.geometry.n - cfg.geometry.flat]
        pins = sorted({(replies[s]["bundle_step"], replies[s]["pin"]) for s in seats if replies[s]["pin"]},
                      reverse=True)
        return floor, pins

    def choose(self, replies: dict, bundles: dict) -> dict:
        floor, pins = self.freshness_floor(replies)
        for step, p in pins:
            b = bundles.get(p)
            if not b or HM.pin(b["body"]) != p:
                continue
            try:
                self.check(b)
            except (Reject, KeyError, TypeError, ValueError):
                continue
            require(b["body"]["step"] >= floor, "newest valid checkpoint older than fresh quorum")
            return b
        raise Reject("no valid checkpoint at or above the fresh quorum floor")

    async def restore(self):
        """Retry with backoff in the same private recovery directory."""
        for attempt in range(1, 1000):
            if await self.restore_once(attempt):
                return
            await asyncio.sleep(min(60, 5 * attempt))

    async def restore_once(self, attempt=1) -> bool:
        t0 = time.time()
        job = {"state": "fetching", "started": t0, "attempt": attempt}
        self.store.set_job(job)
        self.stats["restore"] = job
        try:
            replies = {}
            while True:
                self.latest_nonce = secrets.token_hex(32)
                self.latest_replies = {}
                for c in self.cap_conns():
                    self.send(c, {"t": "heal_get_latest", "nonce": self.latest_nonce})
                await asyncio.sleep(2.0)
                replies = dict(self.latest_replies)
                try:
                    floor, pins = self.freshness_floor(replies)
                    bundles = {}
                    for step, p in pins[:3]:
                        if step < floor:
                            break
                        # fetch the full bundle of this pin from up to two reporters
                        for seat in [s for s, r in replies.items() if r["pin"] == p][:2]:
                            self.latest_nonce = secrets.token_hex(32)
                            self.latest_replies = {}
                            self.send(replies[seat]["conn"], {"t": "heal_get_latest", "nonce": self.latest_nonce,
                                                              "want": p})
                            for _ in range(int(self.timeout * 10)):
                                await asyncio.sleep(0.1)
                                if seat in self.latest_replies:
                                    break
                            b = (self.latest_replies.get(seat) or {}).get("bundle")
                            if b:
                                bundles[p] = b
                                break
                    bundle = self.choose(replies, bundles)
                    break
                except Reject as e:
                    job["waiting"] = str(e)
                    self.store.set_job(job)
                    await asyncio.sleep(2.0)
            body, layout = bundle["body"], bundle["layout"]
            job.update(state="fetching", pin=HM.pin(body), step=body["step"], waiting=None)
            self.store.set_job(job)
            await asyncio.to_thread(self.store.save_bundle, bundle)
            t_fetch = time.time()
            recovery = self.store.root / "staging" / "recovery"
            await asyncio.to_thread(recovery.mkdir, parents=True, exist_ok=True)
            good = await self.fetch_five(layout, self.holders_for(layout, replies), directory=recovery)
            data = recovery / "snapshot.json"
            await asyncio.to_thread(stream.restore_file, layout["code"], good, data)
            path = recovery / "candidate.sqlite3"
            facts = await _complete_file_operation(
                stage_recovery_candidate, self.ledger.genesis, self.ledger.config(), body, data, path,
                bundle["attestations"],
            )
            job.update(state="staged", path=str(path), regions=sorted(good), fetch_s=round(time.time() - t_fetch, 3),
                       fetched_bytes=len(good) * 128 * layout["code"]["w"], staged=facts,
                       staged_s=round(time.time() - t0, 3))
            self.store.set_job(job)
            log.warning("restore staged at step %d from regions %s; restarting to swap", body["step"], sorted(good))
            self.d.restart_requested = True
            self.d.stop_event.set()
            return True
        except asyncio.CancelledError:
            raise
        except Exception as e:
            job.update(state="failed", error=str(e)[:300])
            self.store.set_job(job)
            log.error("restore attempt %d failed: %s", attempt, e)
            return False

    # --------------------------------------------------------------- audit
    async def _copy_region_fragment(self, layout, region, sources) -> bool:
        if not sources:
            return False
        with tempfile.TemporaryDirectory(dir=self.store.root / "staging") as tmp:
            path = Path(tmp) / "repair.part"
            for conn in sorted(sources, key=lambda source: self.rtt.get(source.peer_key, 1.0)):
                try:
                    await self.fetch_fragment_file(conn, layout, region, path)
                except (Reject, ValueError, asyncio.TimeoutError, OSError):
                    continue
                await _complete_file_operation(self.store.store_fragment_file, layout, region, path)
                return True
        return False

    async def _rebuild_region_fragment(self, layout, region, holders):
        with tempfile.TemporaryDirectory(dir=self.store.root / "staging") as tmp:
            directory = Path(tmp)
            good = await self.fetch_five(layout, holders, exclude={region}, directory=directory)
            target = directory / "repair.part"
            await _complete_file_operation(stream.rebuild_fragment_file, layout["code"], good, region, target)
            await _complete_file_operation(self.store.store_fragment_file, layout, region, target)

    async def _repair_msr_file(self, layout, region, holders):
        with tempfile.TemporaryDirectory(dir=self.store.root / "staging") as tmp:
            directory = Path(tmp)

            async def fetch(conn, helper):
                return await self.fetch_half_file(conn, layout, helper, region, directory / f"{helper}.half")

            helpers = await self._collect_helpers(holders, region, fetch)
            target = directory / "repair.part"
            await _complete_file_operation(stream.rebuild_msr_file, layout["code"], helpers, region, target)
            await _complete_file_operation(self.store.store_fragment_file, layout, region, target)

    async def audit(self):
        """Real integrity check of own fragment of the latest release; repair
        from the region (full copy), else from six helpers (40 % less data),
        else from five full fragments of other regions."""
        await self._expire_partial(time.monotonic())
        b = self.store.latest(self.check)
        me = self.own_seat()
        if b is None or me is None or not self.can_sign():
            return
        layout = b["layout"]
        r = self.region_of(me)
        self.stats["audits"] += 1
        await self.remote_probe(layout, r, me)
        try:
            await asyncio.to_thread(self.store.verify_fragment_file, layout, r)
            self.stats["own_fragment_step"] = b["body"]["step"]
            if self.stats["redundant_at"] is None and self.stats.get("restore"):
                self.stats["redundant_at"] = time.time()
            return
        except (OSError, ValueError):
            self.stats["audit_failures"] += 1
        holders = self.holders_for(layout)
        before = self.stats["fetched_bytes"]
        same = [c for c in holders.get(r, []) if self.d._seat_of_conn(c) != me]
        if await self._copy_region_fragment(layout, r, same):
            method = "region-copy"
        else:
            try:
                await self._repair_msr_file(layout, r, holders)
            except (Reject, ValueError, asyncio.TimeoutError):
                await self._rebuild_region_fragment(layout, r, holders)
                method = "rs-five"
            else:
                method = "msr-halves"
        self.stats["last_repair"] = {"method": method, "bytes": self.stats["fetched_bytes"] - before,
                                     "step": b["body"]["step"], "region": r, "at": time.time()}
        self.stats["repairs"] += 1
        self.stats["own_fragment_step"] = b["body"]["step"]
        self.stats["redundant_at"] = time.time()
        log.info("repaired own fragment %d of checkpoint %d", r, b["body"]["step"])

    async def remote_probe(self, layout, r, me):
        """Read sample: one random chunk from one other holder of the region,
        checked against the layout's chunk digest (a real integrity probe,
        not a self-declared receipt)."""
        peers = [c for c in self.holders_for(layout).get(r, []) if self.d._seat_of_conn(c) != me]
        if not peers:
            return
        c = peers[secrets.randbelow(len(peers))]
        i = secrets.randbelow(len(layout["chunks"][r]))
        p, lid = layout["pin"], HM.layout_id(layout)
        key = ("part", c.peer_key, p, lid, r, i, None)
        fut = asyncio.get_running_loop().create_future()
        self.waiters[key] = fut
        try:
            require(self.send(c, {"t": "heal_get", "pin": p, "lid": lid, "r": r, "i": i}), "send queue full")
            hexdata = await asyncio.wait_for(fut, self.timeout)
            require(type(hexdata) is str, "no data")
            HM.check_chunk(layout, r, i, bytes.fromhex(hexdata))
            self.stats["probe_ok"] = self.stats.get("probe_ok", 0) + 1
        except (Reject, ValueError, asyncio.TimeoutError, OSError):
            self.stats["probe_fail"] = self.stats.get("probe_fail", 0) + 1
        finally:
            self.waiters.pop(key, None)

    def status(self) -> dict:
        if not self.enabled:
            return {"enabled": False}
        pins = self.store.pins()
        return dict(self.stats, enabled=True, restoring=self.restoring, bundles=len(pins),
                    latest_step=pins[0][0] if pins else None, held=len(self.store.held()),
                    job=self.store.job(), facts=sorted(self.facts))
