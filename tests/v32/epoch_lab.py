"""Lab harness for the v0.32 epoch engine (shared by tests and tools/v32)."""
from __future__ import annotations

import hashlib
import os
import tempfile

from omunta.core import coins, pq
from omunta.core.codec import H
from omunta.research import beacon as B
from omunta.v32 import controller as C
from omunta.v32 import epochs as E

CHAIN = H(["v32-lab-chain"])


def seed_of(name: str) -> bytes:
    return hashlib.sha3_256(b"v32-lab-seed:" + name.encode()).digest()


def payout_of(holder: str) -> str:
    return pq.key_id(pq.public_key(seed_of("payout:" + holder)))


class Lab:
    """Guardians + candidates + a full node, all in one process (real signatures)."""

    def __init__(self, n0: int = 4, max_candidates_per_region: int = 64, policy: C.Policy | None = None,
                 workdir: str | None = None):
        self.dir = workdir or tempfile.mkdtemp(prefix="v32lab-")
        self.policy = policy or C.Policy(min_periods=2, k_up=2, k_down=3)
        self.candidates = []
        for r in E.region_names():
            for j in range(max_candidates_per_region):
                cid = f"{r}-c{j:03d}"
                self.candidates.append({"id": cid, "region": r, "key": pq.public_key(seed_of(cid)), "admitted": 0})
        self.candidates.sort(key=lambda c: c["id"])
        self.guardians = {}
        geo = E.make_geometry(n0)
        keys, holders, since = {}, {}, {}
        for s in geo.seats:
            r = geo.region_of[s]
            cid = f"{r}-c{int(s.split('-s')[1]):03d}"
            keys[s], holders[s], since[s] = pq.public_key(seed_of(cid)), cid, 0
        self.genesis = E.epoch_config(0, "", n0, keys, holders, since)
        self.node = E.Node(CHAIN, self.genesis, self.policy, payout_of, os.path.join(self.dir, "node.sqlite"))
        self.qualified = [len([c for c in self.candidates if c["region"] == r]) for r in E.region_names()]
        self.offline = set()
        self.mempool = []
        self.commits, self.reveals = {}, {}

    def guardian(self, cid: str) -> E.Guardian:
        if cid not in self.guardians:
            self.guardians[cid] = E.Guardian(cid, seed_of(cid), os.path.join(self.dir, f"j-{cid}.sqlite"))
        return self.guardians[cid]

    def visible_candidates(self):
        """Committed candidate list: the first ``qualified[r]`` candidates per region."""
        out = []
        for i, r in enumerate(E.region_names()):
            out += [c for c in self.candidates if c["region"] == r][: self.qualified[i]]
        return sorted(out, key=lambda c: c["id"])

    def next_block(self, txs=None) -> dict:
        n = self.node
        h = n.height + 1
        meas = None
        if h % E.PERIOD == 0:
            cands = self.visible_candidates()
            meas = {"period": h // E.PERIOD, "qualified": list(self.qualified), "candidates": E.candidates_digest(cands)}
        return {"chain": CHAIN, "epoch": n.cfg.epoch, "height": h, "parent": n.head,
                "txs": txs if txs is not None else [], "measurement": meas}

    def finalize(self, block) -> list:
        cfg = self.node.cfg
        bh = self.node.block_hash(block)
        sigs = [self.guardian(h).sign_finality(CHAIN, cfg, block["height"], bh)
                for h in cfg.holders if h not in self.offline]
        return E.collect(sigs)

    def step(self, txs=None):
        b = self.next_block(txs)
        cert = self.finalize(b)
        self.node.accept_block(b, cert)
        return b, cert

    def beacon(self):
        cfg = self.node.cfg
        commits, reveals = {}, {}
        for s, h in zip(cfg.view.geometry.seats, cfg.holders):
            secret = hashlib.sha3_256(b"secret:%s:%d" % (h.encode(), cfg.epoch)).digest()
            commits[s] = B.commit(CHAIN, cfg.epoch, s, secret)
            if h not in self.offline:
                reveals[s] = secret
        prev = bytes.fromhex(H([E.DOMAIN, "prev-beacon", cfg.epoch]))
        need = cfg.view.geometry.flat
        val, status, _ = B.beacon(CHAIN, cfg.epoch, commits, reveals, prev, need)
        return val, status

    def proposal(self, carry=()):
        n = self.node
        dec = n.decision()
        if dec["action"] not in ("grow", "shrink"):
            return None, None, None, dec
        val, status = self.beacon()
        snap_root = E.Node.snapshot_root(n.snapshot())
        body, pdig, new = E.build_proposal(CHAIN, n.cfg, n.height, n.head, n.state, dec, self.visible_candidates(),
                                           val, status, list(carry), snap_root)
        return body, pdig, new, dec

    def recompute(self, node):
        """Independent recomputation a guardian/full node performs before signing."""
        def check(body):
            dec = node.decision()
            if dec["action"] not in ("grow", "shrink") or dec["digest"] != body["decision"]["digest"]:
                return False
            if body["state_root"] != E.state_root(node.state) or body["block"] != node.head:
                return False
            cands = self.visible_candidates()
            if E.candidates_digest(cands) != body["candidates"]:
                return False
            b2, _, _ = E.build_proposal(CHAIN, node.cfg, node.height, node.head, node.state, dec, cands,
                                        bytes.fromhex(body["beacon"]), body["beacon_status"], body["carry"],
                                        body["checkpoint"])
            return E.proposal_digest(b2) == E.proposal_digest(body)
        return check

    def reconfigure(self, carry=(), offline_new=()):
        body, pdig, new, dec = self.proposal(carry)
        if body is None:
            return None, dec
        old = self.node.cfg
        rc = self.recompute(self.node)
        commit = E.collect([self.guardian(h).sign_commit(CHAIN, old, body, rc) for h in old.holders
                            if h not in self.offline])
        self.node.freeze({"proposal": body, "commit": commit})
        ready = E.collect([self.guardian(h).sign_ready(CHAIN, body, rc) for h in new.holders
                           if h not in self.offline and h not in offline_new])
        tc = {"proposal": body, "commit": commit, "ready": ready}
        self.node.accept_transition(tc)
        return tc, dec
