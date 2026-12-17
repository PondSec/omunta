"""Private lab: rejoin with independently retained, fenced signing state."""

from hashlib import sha3_384
from pathlib import Path
from contextlib import closing
import sqlite3
from ..core.codec import require
from ..core import pq
from ..core import aq7 as _aq7
from ..core.quorum import AQ7, DUAL, Q7, q7_score
from ..node.logic import NodeLogic


def seal(path, chain, key):
    """Call only for the latest closed signer on isolated storage."""
    p = Path(path).resolve()
    require(
        p.is_file()
        and all(not Path(str(p) + ext).exists() for ext in ("-wal", "-journal")),
        "journal not sealed",
    )
    with closing(sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        require(
            db.execute("pragma integrity_check").fetchall() == [("ok",)],
            "journal integrity",
        )
        require(
            db.execute("select v from meta where k='identity'").fetchone()
            == (chain + ":" + pq.key_id(key),),
            "signer identity",
        )
        require(
            db.execute("select count(*) from commits").fetchone()[0] > 0, "empty signer"
        )
    with p.open("rb") as f:
        h = sha3_384()
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def restore_guardian(
    vault,
    pin,
    online,
    peer,
    seat,
    seed,
    journal,
    expected_seal,
    target,
    clock,
    timeout=1,
    costs=None,
):
    """Requires exclusive fenced signer, independent latest seal and trusted stable peer."""
    key = pq.public_key(seed)
    require(vault.cfg.key_of.get(seat) == key and seat not in online, "seat")
    require(seal(journal, vault.chain, key) == expected_seal, "journal mismatch")
    with peer.mu:
        vault.recover_to_peer(pin, online, target, peer, costs=costs).close()
        require(seal(journal, vault.chain, key) == expected_seal, "journal changed")
        node = NodeLogic(
            vault.genesis,
            db_path=str(target),
            guardian_seed=seed,
            signer_path=str(journal),
            clock=clock,
            base_timeout=timeout,
            name=seat,
        )
        try:
            l = node.ledger
            require(
                l.reg.head == peer.reg.head
                and l.reg.step == peer.reg.step
                and l.config().digest == vault.cfg.digest
                and l.unspent() == peer.unspent()
                and l.completed == peer.completed
                and l.supply() == peer.supply()
                and l.supply()["conserved"],
                "restart divergence",
            )
            for obj, step, value in node.signer.db.execute(
                "select obj,step,value from commits"
            ):
                from ..consensus.signer import _registry_id

                if obj == _registry_id() and step < l.reg.step:
                    require(
                        peer.records[step]["qc"]["value"] == value, "registry conflict"
                    )
                elif obj in l.spent:
                    require(l.spent[obj]["txid"] == value, "coin conflict")
            vault.current(pin)
            return node
        except BaseException:
            node.signer.close()
            l.close()
            raise


class ReturnQueue:
    """Single event loop. Readiness is an observation, never authority to sign.
    The host must fence the old instance before adding a ticket. In-memory only.
    """

    def __init__(self, cfg, confirmations=3):
        require(type(confirmations) is int and confirmations >= 1, "confirmations")
        self.cfg = cfg
        self.confirmations = confirmations
        self.waiting = {}
        self.last = -1

    def request(self, seat, expected_seal):
        require(seat in self.cfg.eligible and seat not in self.waiting, "seat")
        require(
            type(expected_seal) is str
            and len(expected_seal) == 96
            and all(x in "0123456789abcdef" for x in expected_seal),
            "replacement required",
        )
        self.waiting[seat] = (expected_seal, 0)

    def poll(self, round_id, reachable, active, resume):
        """One callback per probe round. A failed activation remains pending."""
        require(type(round_id) is int and round_id > self.last, "probe replay")
        active = set(active) & self.cfg.eligible
        require(not active.intersection(self.waiting), "already active")
        self.last = round_id
        for seat, (digest, n) in self.waiting.items():
            self.waiting[seat] = (
                digest,
                min(n + 1, self.confirmations) if seat in reachable else 0,
            )
        if not self.cfg.geometry.satisfied(active):
            return None
        ready = [s for s, (_, n) in self.waiting.items() if n == self.confirmations]
        if not ready:
            return None

        geo = self.cfg.geometry
        if getattr(geo, "rule", DUAL) == Q7:
            # Q7 has no local thresholds: prefer the returner that raises the Q7
            # score most, then the weaker region. Ties are deterministic.
            base = geo.counts(active)

            def score(seat):
                for i, (_, group) in enumerate(geo.regions):
                    if seat in group:
                        after = list(base)
                        after[i] += 1
                        return (-(q7_score(after) - q7_score(base)), base[i], seat)
        elif getattr(geo, "rule", DUAL) == AQ7:
            # AQ7 (v0.32): prefer the returner that lowers the worst five-region
            # deficit load most, then the weaker region. Ties are deterministic.
            base = geo.counts(active)
            n = geo.per_region

            def score(seat):
                for i, (_, group) in enumerate(geo.regions):
                    if seat in group:
                        after = list(base)
                        after[i] += 1
                        gain = _aq7.worst_group_load(base, n) - _aq7.worst_group_load(after, n)
                        return (-gain, base[i], seat)
        else:
            # Finish local majorities first. Ties are deterministic.
            def score(seat):
                for i, (_, group) in enumerate(geo.regions):
                    if seat in group:
                        gap = geo.local[i] - len(active.intersection(group))
                        return (gap <= 0, gap, seat)

        seat = min(ready, key=score)
        digest, _ = self.waiting[seat]
        resume(seat, digest)
        del self.waiting[seat]
        return seat
