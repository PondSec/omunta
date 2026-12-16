"""Deterministic discrete-event network simulator for real node logic.

Runs unmodified ``NodeLogic`` instances (real ML-DSA signatures, real
ledgers and signers) over a simulated network with seeded randomness:
latency, loss, partitions, crashes and restarts. Every run is reproducible
from its seed.
"""
from __future__ import annotations

import heapq
import random

from .core.codec import H, encode
from .node.logic import NodeLogic


class SimNet:
    def __init__(self, seed: int = 1, latency=(0.01, 0.05), loss: float = 0.0, start: float = 0.0):
        self.rng = random.Random(seed)
        self.latency = latency
        self.loss = loss
        self.t = start
        self.nodes: dict[str, NodeLogic] = {}
        self.queue: list = []
        self.seq = 0
        self.crashed: set = set()
        self.blocked: set = set()     # (a, b) pairs that cannot talk
        self.seen: dict[str, set] = {}
        self.delivered = 0
        self.dropped = 0
        self.filters = []             # callables (src, dst, msg) -> msg | None (adversaries)

    def clock(self):
        return self.t

    def add(self, name: str, node: NodeLogic) -> None:
        self.nodes[name] = node
        self.seen[name] = set()

    def partition(self, group_a, group_b) -> None:
        for a in group_a:
            for b in group_b:
                self.blocked.add((a, b))
                self.blocked.add((b, a))

    def heal(self) -> None:
        self.blocked.clear()

    def _send(self, src: str, dst: str, msg: dict) -> None:
        if dst == src or dst in self.crashed or (src, dst) in self.blocked:
            return
        for f in self.filters:
            msg = f(src, dst, msg)
            if msg is None:
                return
        if self.rng.random() < self.loss:
            self.dropped += 1
            return
        self.seq += 1
        heapq.heappush(self.queue, (self.t + self.rng.uniform(*self.latency), self.seq, src, dst, msg))

    def route(self, src: str, outs: list) -> None:
        for dest, msg in outs:
            if dest in ("all", "guardians"):
                h = H(msg)
                self.seen[src].add(h)
                for name in self.nodes:
                    self._send(src, name, msg)
            elif dest == "any":
                others = [n for n in self.nodes if n != src and n not in self.crashed]
                if others:
                    self._send(src, self.rng.choice(others), msg)
            elif dest == "reply":
                self._send(src, msg.pop("_to"), msg) if "_to" in msg else None
            else:
                for name, node in self.nodes.items():
                    if node.seat() == dest:
                        self._send(src, name, msg)

    def run(self, until: float, tick: float = 0.25) -> None:
        next_tick = self.t
        while self.t < until:
            if self.queue and self.queue[0][0] <= next_tick:
                when, _, src, dst, msg = heapq.heappop(self.queue)
                self.t = max(self.t, when)
                if dst in self.crashed:
                    continue
                if msg.get("t") in ("tx", "claim", "evidence", "accept", "probation", "ready", "change"):
                    h = H(msg)
                    if h in self.seen[dst]:
                        continue
                    self.seen[dst].add(h)
                self.delivered += 1
                outs = self.nodes[dst].handle(msg, self.t)
                fixed = []
                for d, m in outs:
                    if d == "reply":
                        m = dict(m, _to=src)
                    fixed.append((d, m))
                self.route(dst, fixed)
            else:
                self.t = next_tick
                for name, node in self.nodes.items():
                    if name not in self.crashed:
                        self.route(name, node.tick(self.t))
                next_tick += tick

    def crash(self, name: str) -> None:
        self.crashed.add(name)

    def restart(self, name: str, node: NodeLogic) -> None:
        self.crashed.discard(name)
        self.nodes[name] = node
        self.seen[name] = set()

    def submit(self, name: str, msg: dict) -> None:
        self.route("client", [])
        self.nodes[name].clock = self.clock
        out = self.nodes[name].handle(msg, self.t)
        self.route(name, out)
