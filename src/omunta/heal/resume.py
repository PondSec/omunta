"""Signer start-up gate (heal C): explicit initialisation versus resumption.

Trust assumptions, stated once
------------------------------
* The journal on the node's own disk (SQLite, ``synchronous=FULL``, row
  written before any signature leaves the process) is authoritative for
  everything this key signed *from this disk*. Restoring a journal from a
  backup is never safe (A3) and is not detected by a local hash alone.
* Freshness comes from authenticated peer reports of certified steps. The
  reporting seats must satisfy the current registry geometry. An intact
  Q7 or Adaptive Q7 restart can supply its own eligible seat for this
  admission check, with no local sample in the freshness calculation.
  The ledger must catch up to the (n - flat + 1)-th highest peer report
  (at least one honest peer is at or above it within the fault bound).
  Every certified commit carrying this seat's signature must have a
  matching journal row, and no journal commit may contradict a certified
  value.
* After a lost ledger (heal restore, case 2) the operator must declare in
  ``signer.fence`` that the previous instance is permanently stopped. The
  gate then additionally refuses registry votes up to the fresh step and
  coin votes for a quarantine period: the old instance might have voted
  there without a surviving certified trace.
* Anything else (missing, empty, reset or contradictory journal; stale
  journal; no fresh quorum) keeps the node an observer. The only way back
  to voting is a regular replacement with a fresh key.
"""
from __future__ import annotations

import json
import os
import time

from ..core.codec import integer
from ..core.quorum import AQ7, Q7
from ..core.registry import REGISTRY

INIT_MARKER = "signer.init"     # written next to a freshly generated guardian key
FENCE_FILE = "signer.fence"     # operator statement after a lost ledger


def participation(ledger, key: str) -> dict:
    """Certified commits in the local ledger that carry ``key``'s signature."""
    reg, coins = {}, {}
    with ledger.mu:
        for i in range(ledger.history_from, ledger.reg.step):
            try:
                rec = ledger.records[i]
            except (IndexError, KeyError):
                continue
            qc = rec.get("qc") or {}
            cfg = ledger.reg.config(qc.get("version", 0)) if integer(qc.get("version")) else None
            seat = None if cfg is None else cfg.seat_of_key.get(key)
            if seat is not None and any(s == seat for s, _ in qc.get("sigs", [])):
                reg[i] = qc["value"]
        for cid, d in ledger.spent.items():
            qc = d["qc"]
            try:
                cfg = ledger.reg.config(qc["version"])
            except Exception:
                continue
            seat = cfg.seat_of_key.get(key)
            if seat is not None and any(s == seat for s, _ in qc.get("sigs", [])):
                coins[cid] = d["txid"]
    return {"registry": reg, "coins": coins}


def journal_problems(ledger, key: str, summary: dict) -> list[str]:
    """Contradictions and gaps between journal and certified local history."""
    out = []
    certified = participation(ledger, key)
    jr, jc = summary["registry_commits"], summary["coin_commits"]
    for step, value in certified["registry"].items():
        if jr.get(step) != value:
            out.append(f"stale or reset journal: certified registry commit at step {step} missing")
            break
    for cid, txid in certified["coins"].items():
        if jc.get(cid) != txid:
            out.append("stale or reset journal: certified coin commit missing")
            break
    with ledger.mu:
        for step, value in jr.items():
            if ledger.history_from <= step < ledger.reg.step:
                try:
                    if ledger.records[step]["qc"]["value"] != value:
                        out.append(f"journal contradicts certified registry step {step}")
                        break
                except (IndexError, KeyError):
                    pass
        for cid, value in jc.items():
            d = ledger.spent.get(cid)
            if d is not None and d["txid"] != value:
                out.append("journal contradicts a certified coin decision")
                break
    return out


def certified_use(ledger, key: str) -> bool:
    p = participation(ledger, key)
    return bool(p["registry"] or p["coins"])


def read_fence(data_dir: str, key_id: str) -> dict | None:
    path = os.path.join(data_dir, FENCE_FILE)
    try:
        with open(path, "rb") as f:
            d = json.loads(f.read(4096))
    except (OSError, ValueError):
        return None
    if type(d) is not dict or d.get("key_id") != key_id or d.get("old_instance") != "permanently-stopped":
        return None
    return d


class Gate:
    """Keeps the signer locked until the fresh-quorum check passes."""

    def __init__(self, node, *, seat_key: str, lost_ledger: bool, fenced: bool, quarantine: float = 30.0,
                 clock=time.time):
        self.node = node
        self.key = seat_key
        self.lost_ledger = lost_ledger
        self.fenced = fenced
        self.quarantine = quarantine
        self.clock = clock
        self.reports: dict[str, tuple[int, float]] = {}   # seat -> (step, at)
        self.target: int | None = None
        self.state = "waiting-for-fresh-quorum"
        self.problems: list[str] = []
        self.opened_at: float | None = None
        self.started = clock()

    # ------------------------------------------------------------ evidence
    def observe(self, seat: str | None, status: object, now: float) -> None:
        """Status reply received over an authenticated session whose P2P key
        maps to ``seat`` in the current registry. Unsigned, but the channel
        is ML-DSA authenticated; the freshness rank accounts for faulty seats."""
        if seat is None or type(status) is not dict or not integer(status.get("step")):
            return
        if seat == self.own_seat():
            return
        self.reports[seat] = (status["step"], now)

    def own_seat(self):
        return self.node.ledger.config().seat_of_key.get(self.key)

    def fresh_seats(self, now: float, ttl: float = 30.0) -> dict:
        cfg = self.node.ledger.config()
        return {s: st for s, (st, at) in self.reports.items() if now - at < ttl and s in cfg.eligible}

    # ---------------------------------------------------------------- poll
    def poll(self, now: float) -> str:
        signer = self.node.signer
        if signer is None or self.state in ("open", "observer"):
            return self.state
        led = self.node.ledger
        cfg = led.config()
        own = self.own_seat()
        others = cfg.eligible - {own}
        if self.lost_ledger and not self.fenced:
            self.state, self.problems = "observer", ["ledger lost: signer.fence (old instance stopped) missing"]
            return self.state
        independent = cfg.geometry.satisfied(others)
        if independent:
            fresh = self.fresh_seats(now)
            quorum_seats = set(fresh)
            if not self.lost_ledger and own in cfg.eligible and cfg.geometry.rule in (Q7, AQ7):
                # The local seat is vouched for by its intact ledger and the
                # journal checked below. Only peers contribute freshness heights.
                quorum_seats.add(own)
            if not cfg.geometry.satisfied(quorum_seats):
                self.state = "waiting-for-fresh-quorum"
                return self.state
            steps = sorted(fresh.values(), reverse=True)
            t = steps[min(len(steps), cfg.geometry.n - cfg.geometry.flat + 1) - 1]
            self.target = t if self.target is None else max(self.target, t)
        else:
            self.target = led.reg.step   # no independent quorum can exist (tiny devnet): local check only
        if led.reg.step < self.target:
            self.state = "catching-up"
            return self.state
        problems = journal_problems(led, self.key, signer.journal_summary())
        if problems:
            self.state, self.problems = "observer", problems
            signer.lock("; ".join(problems)[:300])
            return self.state
        floor, until = -1, 0.0
        if self.lost_ledger:
            floor, until = led.reg.step, now + self.quarantine
        signer.unlock(floor=floor, coin_quarantine_until=until)
        self.state, self.opened_at = "open", now
        return self.state

    def status(self) -> dict:
        return {"state": self.state, "target": self.target, "fresh_reports": len(self.reports),
                "problems": self.problems, "lost_ledger": self.lost_ledger, "fenced": self.fenced,
                "opened_after_s": None if self.opened_at is None else round(self.opened_at - self.started, 3)}
