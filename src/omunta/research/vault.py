"""v0.31 lab: quantum-safe document vault, end to end (research model).

Builds on storage_market (ML-KEM-768 + AES-256-GCM, Reed-Solomon k+m, Merkle
roots in the anchor) and adds what a user needs before storing real files:

* Key backup. Everything derives from one 32-byte master secret: the ML-KEM
  seed that unlocks the files and the ML-DSA key that signs the anchors and
  finds them again on the ledger. The master can be written down as a
  checksummed paper code, or split t-of-n (Shamir over GF(256)) for people
  the owner trusts. Fewer than t shares reveal nothing about the master.
* Repair. A holder that fails ``strikes`` checks in a row loses the fragment.
  The beacon picks a replacement in an unused region; it fetches k verified
  fragments, rebuilds the missing one and must hit the anchored Merkle root.
  Reed-Solomon is deterministic, so the anchor never changes: the ledger
  only records who holds which fragment.
* Retrieval. Any k verified fragments rebuild the file; serving a fragment
  is counted for payment.
* No burning. Every coin of a fee ends with a node that earned it or back with
  the owner: unearned check payments fund repairs, the unused reserve and all
  rounding rests are refunded at expiry.

Everything runs in memory. Nodes, ledger and beacon are simulated.
"""
from __future__ import annotations

import hashlib
import os
import struct

from ..core import pq
from ..core.codec import Reject, decode, encode, require
from . import storage_market as S

from .vault_keys import (DOMAIN, MASTER, Keys, _unb32, from_paper_code, join_master,  # noqa: F401
                         paper_code, split_master)


# ---------------------------------------------------------------- document envelope
def seal_document(name: str, data: bytes) -> bytes:
    meta = encode({"name": name, "size": len(data)})
    return struct.pack(">I", len(meta)) + meta + data


def open_document(plain: bytes) -> tuple[str, bytes]:
    m = struct.unpack(">I", plain[:4])[0]
    meta = decode(plain[4:4 + m])
    data = plain[4 + m:]
    require(meta["size"] == len(data), "document size mismatch")
    return meta["name"], data


# ---------------------------------------------------------------- simulated network
class Node:
    def __init__(self, nid: str, region: str):
        self.id, self.region, self.online, self.store, self.served = nid, region, True, {}, 0

    def put(self, aid: str, idx: int, frag: bytes):
        self.store[(aid, idx)] = (frag, S.merkle_levels([S._leaf_hash(x) for x in S.leaves(frag)]))

    def prove(self, aid: str, idx: int, leaves_idx: list):
        if not self.online or (aid, idx) not in self.store:
            return None
        frag, levels = self.store[(aid, idx)]
        return S.respond(frag, levels, leaves_idx)

    def serve(self, aid: str, idx: int):
        if not self.online or (aid, idx) not in self.store:
            return None
        self.served += 1
        return self.store[(aid, idx)][0]


def fragment_matches(tx: dict, idx: int, frag: bytes) -> bool:
    if frag is None or len(frag) != tx["frag_len"]:
        return False
    root = S.merkle_levels([S._leaf_hash(x) for x in S.leaves(frag)])[-1][0]
    return root.hex() == tx["roots"][idx]


class Network:
    def __init__(self, nodes: list, *, strikes: int = 3, q: int = 4):
        self.nodes = {n.id: n for n in nodes}
        self.ledger, self.holders, self.misses, self.log = {}, {}, {}, []
        self.strikes, self.q = strikes, q
        self.epoch, self.paid = 0, {}
        self.reserve, self.escrow, self.refunded, self.balances, self.settled = {}, {}, {}, {}, set()

    def deposit(self, owner: str, amount: int):
        require(amount > 0, "deposit must be positive")
        self.balances[owner] = self.balances.get(owner, 0) + amount

    def beacon(self) -> str:
        return hashlib.sha3_256(encode([DOMAIN, "beacon", self.epoch])).hexdigest()

    # --- client side
    def store(self, keys: Keys, name: str, data: bytes, *, duration: int, fee: int,
              k: int = 8, n: int = 14, repair_permille: int = 100, repair_fee: int | None = None,
              retrieval_price: int = 0) -> str:
        """Default for documents is 8 of 14 (1.75x), see loss_probability; 5+2 is too fragile."""
        blob = S.encrypt(seal_document(name, data), keys.kem_pub)
        prep = S.prepare(blob, k, n)
        if repair_fee is None:                         # default: reserve covers about one full replacement of n-k fragments
            repair_fee = max(1, fee * repair_permille // 1000 // max(1, n - k))
        tx = S.anchor(prep, owner=keys.owner, duration_epochs=duration, fee=fee,
                      repair_permille=repair_permille, repair_fee=repair_fee, retrieval_price=retrieval_price)
        tx["owner_pub"] = keys.dsa_pub
        tx["sig"] = pq.sign(keys.dsa_seed, [DOMAIN, "anchor", tx["id"]])
        aid = tx["id"]
        online = {n.id: n.region for n in self.nodes.values() if n.online}
        holders = S.assign(self.beacon(), aid, online, n)
        for i, nid in enumerate(holders):
            self.nodes[nid].put(aid, i, prep["fragments"][i])
        self.ledger[aid], self.holders[aid], self.misses[aid] = tx, holders, [0] * n
        self.reserve[aid] = S.repair_reserve(tx)
        self.escrow[aid] = fee - self.reserve[aid]
        return aid

    def my_anchors(self, keys: Keys) -> list:
        return [a for a, tx in self.ledger.items()
                if tx["owner"] == keys.owner and pq.verify(tx["owner_pub"], [DOMAIN, "anchor", a], tx["sig"])]

    def retrieve(self, keys: Keys, aid: str) -> tuple[str, bytes]:
        tx, got = self.ledger[aid], {}
        price = tx.get("retrieval_price", 0)
        require(self.balances.get(keys.owner, 0) >= price * tx["k"], "balance too low for retrieval")
        for i, nid in enumerate(self.holders[aid]):
            frag = self.nodes[nid].serve(aid, i)
            if fragment_matches(tx, i, frag):       # a wrong or corrupted fragment is ignored and not paid
                got[i] = frag
                if price:
                    self.balances[keys.owner] -= price
                    self.paid[nid] = self.paid.get(nid, 0) + price
            if len(got) == tx["k"]:
                break
        require(len(got) == tx["k"], "fewer than k verified fragments reachable")
        blob = S.rs_decode(got, tx["k"], tx["n"])[:tx["blob_len"]]
        return open_document(S.decrypt(blob, keys.kem_seed))

    # --- protocol side
    def run_epoch(self) -> dict:
        self.epoch += 1
        beacon, stats = self.beacon(), {"checks": 0, "passed": 0, "repairs": 0, "lost": []}
        for aid, tx in self.ledger.items():
            if self.epoch > tx["duration"]:
                self.settle(aid)
                continue
            pay, _rest = S.epoch_payout(tx)            # the rest stays in escrow for the owner
            n_leaves = tx["frag_len"] // S.LEAF
            for i, nid in enumerate(self.holders[aid]):
                idx = S.challenge(beacon, aid, self.epoch, i, n_leaves, self.q)
                r = self.nodes[nid].prove(aid, i, idx)
                stats["checks"] += 1
                if r is not None and S.verify_response(tx, i, idx, r):
                    stats["passed"] += 1
                    self.misses[aid][i] = 0
                    self.paid[nid] = self.paid.get(nid, 0) + pay
                    self.escrow[aid] -= pay
                else:
                    # Not burned: the unearned share moves to this file's repair reserve,
                    # which pays whoever rebuilds the fragment; leftovers go back to the owner.
                    self.escrow[aid] -= pay
                    self.reserve[aid] += pay
                    self.misses[aid][i] += 1
            for i in range(tx["n"]):
                if self.misses[aid][i] >= self.strikes:
                    if self.repair(aid, i):
                        stats["repairs"] += 1
                    else:
                        stats["lost"].append(aid)
        return stats

    def settle(self, aid: str):
        """After expiry: the unused repair reserve and the rounding rest go back to the owner."""
        if aid in self.settled:
            return
        owner = self.ledger[aid]["owner"]
        self.refunded[owner] = self.refunded.get(owner, 0) + self.reserve[aid] + self.escrow[aid]
        self.reserve[aid] = self.escrow[aid] = 0
        self.settled.add(aid)

    def repair(self, aid: str, idx: int) -> bool:
        tx, holders = self.ledger[aid], self.holders[aid]
        used_regions = {self.nodes[h].region for j, h in enumerate(holders) if j != idx}
        cands = {n.id: n.region for n in self.nodes.values()
                 if n.online and n.id not in holders and n.region not in used_regions}
        if not cands:
            return False
        new = min(cands, key=lambda c: hashlib.sha3_256(
            encode([DOMAIN, "repair", self.beacon(), aid, idx, self.epoch, c])).digest())
        got = {}
        for j, h in enumerate(holders):
            if j == idx:
                continue
            frag = self.nodes[h].serve(aid, j)
            if fragment_matches(tx, j, frag):
                got[j] = frag
            if len(got) == tx["k"]:
                break
        if len(got) < tx["k"]:
            return False
        rebuilt = S.rs_encode(S.rs_decode(got, tx["k"], tx["n"]), tx["k"], tx["n"])[idx]
        require(fragment_matches(tx, idx, rebuilt), "repair does not match the anchored root")
        self.nodes[new].put(aid, idx, rebuilt)
        reward = min(tx.get("repair_fee", 0), self.reserve[aid])
        self.reserve[aid] -= reward
        self.paid[new] = self.paid.get(new, 0) + reward
        self.log.append({"epoch": self.epoch, "anchor": aid, "fragment": idx, "old": holders[idx], "new": new,
                         "reward": reward})
        holders[idx] = new
        self.misses[aid][idx] = 0
        return True


# ---------------------------------------------------------------- local persistence for the lab CLI
def save_network(net: Network, path: str):
    import json
    os.makedirs(path, exist_ok=True)
    state = {"epoch": net.epoch, "strikes": net.strikes, "q": net.q,
             "ledger": net.ledger, "holders": net.holders, "misses": net.misses, "log": net.log,
             "paid": net.paid, "reserve": net.reserve, "escrow": net.escrow,
             "refunded": net.refunded, "balances": net.balances, "settled": sorted(net.settled),
             "nodes": {n.id: {"region": n.region, "online": n.online, "served": n.served,
                              "frags": sorted(f"{a}:{i}" for a, i in n.store)} for n in net.nodes.values()}}
    for n in net.nodes.values():
        d = os.path.join(path, "nodes", n.id)
        os.makedirs(d, exist_ok=True)
        for (a, i), (frag, _) in n.store.items():
            with open(os.path.join(d, f"{a}.{i}"), "wb") as fh:
                fh.write(frag)
    tmp = os.path.join(path, "state.json.tmp")
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, os.path.join(path, "state.json"))


def load_network(path: str) -> Network:
    import json
    with open(os.path.join(path, "state.json")) as fh:
        st = json.load(fh)
    nodes = []
    for nid, info in st["nodes"].items():
        n = Node(nid, info["region"])
        n.online, n.served = info["online"], info["served"]
        for key in info["frags"]:
            a, i = key.split(":")
            with open(os.path.join(path, "nodes", nid, f"{a}.{i}"), "rb") as fh:
                n.put(a, int(i), fh.read())
        nodes.append(n)
    net = Network(nodes, strikes=st["strikes"], q=st["q"])
    net.epoch, net.ledger, net.holders, net.misses, net.log = st["epoch"], st["ledger"], st["holders"], st["misses"], st["log"]
    net.paid, net.reserve, net.escrow = st["paid"], st["reserve"], st["escrow"]
    net.refunded, net.balances, net.settled = st["refunded"], st["balances"], set(st["settled"])
    return net


# ---------------------------------------------------------------- durability model
def loss_probability(k: int, n: int, depart_per_day: float, repair_days: float, days: int = 365) -> float:
    """Exact Markov chain over missing fragments.

    Each day every remaining holder leaves for good with probability d; then
    every missing fragment is repaired with probability 1/repair_days, if at
    least k fragments remain. The file is lost once fewer than k remain."""
    from math import comb
    m_max = n - k
    r = min(1.0, 1.0 / repair_days)
    state = [1.0] + [0.0] * m_max
    lost = 0.0
    for _ in range(days):
        nxt = [0.0] * (m_max + 1)
        for m, p in enumerate(state):
            if not p:
                continue
            alive = n - m
            for dep in range(alive + 1):
                pd = comb(alive, dep) * depart_per_day ** dep * (1 - depart_per_day) ** (alive - dep)
                m2 = m + dep
                if m2 > m_max:
                    lost += p * pd
                    continue
                for rep in range(m2 + 1):
                    pr = comb(m2, rep) * r ** rep * (1 - r) ** (m2 - rep)
                    nxt[m2 - rep] += p * pd * pr
        state = nxt
    return lost


def binom_tail(n: int, p: float, at_least: int) -> float:
    from math import comb
    return sum(comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(at_least, n + 1))


def correlated_risk(k: int, n: int, *, operator_share: float = 0.0, region_down: float = 0.0) -> dict:
    """Correlated failures the independent model ignores.

    * One operator runs a share s of all nodes and disappears at once. Holders
      are drawn per file, so its holder count is about Binomial(n, s); the file
      is lost if it held more than n-k fragments (before any repair).
    * Whole regions go dark at the same time (transient). Holders sit in
      distinct regions, so one region costs at most one fragment; the file is
      unreachable while more than n-k regions are down."""
    return {"lost_if_operator_vanishes": binom_tail(n, operator_share, n - k + 1),
            "unreachable_during_region_outages": binom_tail(n, region_down, n - k + 1)}


__all__ = ["correlated_risk", "Keys", "paper_code", "from_paper_code", "split_master", "join_master", "Network", "Node",
           "loss_probability", "Reject"]
