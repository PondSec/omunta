"""Authenticated link hints, never used to change membership or quorum."""

import heapq
from concurrent.futures import ThreadPoolExecutor, as_completed
from ..core.codec import require, integer, Reject
from ..core import pq
from . import coding


def advertisement(chain, cfg, seat, seq, at, links):
    return ["OMUNTA/HEAL/LINKS/1", chain, cfg.digest, seat, seq, at, links]


def shortest(graph, start):
    distances = {start: 0}
    queue = [(0, start)]
    while queue:
        cost, u = heapq.heappop(queue)
        if cost != distances[u]:
            continue
        for v, w in graph.get(u, {}).items():
            if cost + w < distances.get(v, float("inf")):
                distances[v] = cost + w
                heapq.heappush(queue, (cost + w, v))
    return distances


class Map:
    """One local view. Timestamp in seconds, positive per-link cost in ms."""

    def __init__(self, chain, cfg, ttl=6):
        require(integer(ttl, 1, 60), "ttl")
        self.chain, self.cfg, self.ttl = chain, cfg, ttl
        self.rows = {}

    def receive(self, seat, seq, at, links, sig, now):
        require(
            seat in self.cfg.eligible
            and integer(seq)
            and integer(at)
            and integer(now)
            and 0 <= now - at < self.ttl,
            "stale",
        )
        require(
            seq > self.rows.get(seat, (-1,))[0]
            and type(links) is dict
            and len(links) < len(self.cfg.eligible)
            and all(
                k in self.cfg.eligible and k != seat and integer(v, 1, 60000)
                for k, v in links.items()
            ),
            "link hint",
        )
        require(
            pq.verify(
                self.cfg.key_of[seat],
                advertisement(self.chain, self.cfg, seat, seq, at, links),
                sig,
            ),
            "route signature",
        )
        self.rows[seat] = (seq, at, links.copy())

    def costs(self, source, now):
        fresh = {
            k: edges
            for k, (_, at, edges) in self.rows.items()
            if 0 <= now - at < self.ttl
        }
        graph = {
            s: {d: w for d, w in row.items() if s in fresh.get(d, {})}
            for s, row in fresh.items()
        }
        return shortest(graph, source)


def parallel_read(regions, holders, live, body, costs):
    """One concurrent worker per region. Adapters must bound their own I/O times."""
    m = body["code"]

    def fetch(r):
        for seat in sorted(
            set(regions[r]) & live, key=lambda s: (costs.get(s, float("inf")), s)
        ):
            try:
                data = holders[seat].fetch(body, r)
                coding.verify(m, r, data)
                return r, data
            except (OSError, ValueError):
                continue
        return r, None

    pool = ThreadPoolExecutor(max_workers=7)
    try:
        replies = [pool.submit(fetch, r) for r in range(7)]
        good = {}
        for job in as_completed(replies):
            r, data = job.result()
            if data is not None:
                good[r] = data
            if len(good) == 5:
                return good
        raise Reject("less than five verified regions")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
