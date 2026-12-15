"""P2P overlay: connection management, discovery, flooding with deduplication.

* bounded inbound connections overall and per IP, bounded outbound targets
* outbound diversity over network groups (anti-eclipse) plus configured
  bootstrap peers and genesis/registry guardian endpoints that are retried
* signed peer records (ML-DSA P2P key), freshness-checked, address-filtered
* flood routing with a bounded seen-cache and TTL, per-peer send queues
  with backpressure (drop on overflow), misbehaviour score and temporary bans
"""
from __future__ import annotations

import asyncio
import logging
import random
import time
from collections import OrderedDict

from ..core import messages as M, pq
from ..core.codec import H, Reject, encode, fields, hexstr, integer, require
from . import netaddr, transport

log = logging.getLogger("c3t.p2p")
SEEN_MAX = 100_000
BAN_SECONDS = 600
RECORD_MAX_AGE = 24 * 3600
BOOK_MAX = 2000
BOOK_PER_GROUP = 16       # one network group (/16 IPv4, /32 IPv6) cannot fill the address book


class LRU:
    def __init__(self, n):
        self.n, self.d = n, OrderedDict()

    def add(self, k) -> bool:
        if k in self.d:
            self.d.move_to_end(k)
            return False
        self.d[k] = None
        if len(self.d) > self.n:
            self.d.popitem(last=False)
        return True


class P2P:
    def __init__(self, *, chain: str, p2p_seed: bytes, data_dir: str, listen_host: str, listen_port: int,
                 bootstrap: list, allow_private: bool, advertise: tuple | None, on_message, role: str,
                 check_relay=None,
                 max_inbound: int = 64, max_per_ip: int = 8, outbound_target: int = 8, static_peers=()):
        self.chain = chain
        self.seed = p2p_seed
        self.key = pq.public_key(p2p_seed)
        self.listen = (listen_host, listen_port)
        self.allow_private = allow_private
        self.advertise = advertise
        self.on_message = on_message
        self.check_relay = check_relay
        self.evidence_rate = transport.TokenBucket(24, 48)
        self.delivery_rate = transport.TokenBucket(96, 192)
        self.role = role
        self.max_inbound, self.max_per_ip, self.outbound_target = max_inbound, max_per_ip, outbound_target
        cert, key = transport.make_tls_identity(data_dir)
        self.server_fp = transport.own_fingerprint(cert)
        self.sctx = transport.server_context(cert, key)
        self.cctx = transport.client_context()
        self.conns: dict[str, transport.Conn] = {}
        self.inbound = 0
        self.per_ip: dict[str, int] = {}
        self.banned: dict[str, float] = {}
        self.seen = LRU(SEEN_MAX)
        self.book: dict[tuple, dict] = {}     # (host, port) -> {"key", "ts", "fails", "next", "source"}
        self.dialing = set()
        self.static = set()
        for item in list(bootstrap) + list(static_peers):
            h, p = netaddr.parse_hostport(item)
            self.static.add((h, p))
            self.book[(h, p)] = {"key": None, "ts": 0, "fails": 0, "next": 0.0, "source": "config"}
        self.server = None
        self.tasks: set = set()
        self.stats = {"in": 0, "out": 0, "dropped": 0, "rejected": 0, "handshake_fail": 0}
        self._any_cursor = 0

    # ------------------------------------------------------------ lifecycle
    async def start(self):
        self.server = await asyncio.start_server(self._accept, self.listen[0], self.listen[1], ssl=self.sctx,
                                                 limit=transport.MAX_FRAME + 16)
        self._spawn(self._dial_loop())
        self._spawn(self._advertise_loop())

    async def stop(self):
        if self.server:
            self.server.close()
        for c in list(self.conns.values()):
            c.close()
        tasks = list(self.tasks)
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if self.server:
            await self.server.wait_closed()

    def _spawn(self, coro):
        t = asyncio.ensure_future(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)
        return t

    def info(self) -> dict:
        return {"role": self.role, "advertise": None if not self.advertise else
                {"host": self.advertise[0], "port": self.advertise[1]}}

    # ------------------------------------------------------------- inbound
    async def _accept(self, reader, writer):
        peer = writer.get_extra_info("peername") or ("?", 0)
        ip = peer[0]
        if self.banned.get(ip, 0) > time.time() or self.inbound >= self.max_inbound \
                or self.per_ip.get(ip, 0) >= self.max_per_ip:
            writer.close()
            return
        task = asyncio.current_task()
        self.tasks.add(task)
        self.inbound += 1
        self.per_ip[ip] = self.per_ip.get(ip, 0) + 1
        conn = transport.Conn(reader, writer, outbound=False, addr=(ip, peer[1]))
        try:
            await self._run(conn)
        finally:
            self.tasks.discard(task)
            conn.close()
            self.inbound -= 1
            self.per_ip[ip] -= 1
            if not self.per_ip[ip]:
                del self.per_ip[ip]

    # ------------------------------------------------------------ outbound
    async def _dial(self, host: str, port: int):
        target = host, port
        if target in self.dialing:
            return
        self.dialing.add(target)
        try:
            await self._connect(host, port)
        finally:
            self.dialing.discard(target)

    async def _connect(self, host: str, port: int):
        entry = self.book.get((host, port), {})
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=self.cctx, limit=transport.MAX_FRAME + 16),
                transport.HANDSHAKE_TIMEOUT)
        except (OSError, asyncio.TimeoutError):
            entry["fails"] = entry.get("fails", 0) + 1
            entry["next"] = time.time() + min(300, 2 ** min(entry["fails"], 8))
            return
        conn = transport.Conn(reader, writer, outbound=True, addr=(host, port))
        entry["fails"] = 0
        started = time.monotonic()
        await self._run(conn)
        if time.monotonic() - started < 2:
            entry["next"] = time.time() + 10 + random.random()*10

    async def _run(self, conn: transport.Conn):
        try:
            await transport.handshake(conn, chain=self.chain, p2p_seed=self.seed, info=self.info(),
                                      own_server_fp=self.server_fp)
        except asyncio.CancelledError:
            conn.close()
            raise
        except (Reject, OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError) as e:
            self.stats["handshake_fail"] += 1
            log.debug("handshake failed with %s: %s", conn.addr, e)
            conn.close()
            return
        if conn.peer_key in self.conns:
            conn.close()     # keep the existing connection
            return
        self.conns[conn.peer_key] = conn
        sender = self._spawn(self._writer(conn))
        try:
            while not conn.closed:
                msg = await conn.recv()
                self.stats["in"] += 1
                await self._receive(conn, msg)
        except (Reject, OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError) as e:
            if isinstance(e, Reject):
                self._penalise(conn, 50)
        finally:
            sender.cancel()
            conn.close()
            if self.conns.get(conn.peer_key) is conn:
                del self.conns[conn.peer_key]

    async def _writer(self, conn):
        while not conn.closed:
            data = await conn.next_payload()
            try:
                await conn.send_payload(data)
                self.stats["out"] += 1
            except (OSError, Reject):
                conn.close()

    def _penalise(self, conn, points: int):
        conn.score += points
        self.stats["rejected"] += 1
        if conn.score >= 100:
            self.banned[conn.addr[0]] = time.time() + BAN_SECONDS
            conn.close()

    # ------------------------------------------------------------- routing
    async def _receive(self, conn, msg):
        require(type(msg) is dict and type(msg.get("t")) is str, "frame")
        if msg["t"] == "flood":
            require(fields(msg, "t ttl m") and integer(msg["ttl"], 0, 8) and type(msg["m"]) is dict, "flood")
            inner = msg["m"]
            if inner.get("t") == "evidence":
                await self._receive_evidence(conn, inner)
                return
            if inner.get("t") in ("full_delivery", "fragment"):
                if conn.delivery_rate.take() and self.delivery_rate.take():
                    await self.on_message(inner, conn)
                return
            if self.check_relay is None:
                return
            try:
                self.check_relay(inner)
            except Reject:
                return
            h = H(inner)
            if not self.seen.add(h):
                return
            if msg["ttl"] > 0:
                self._flood(inner, msg["ttl"] - 1, exclude=conn.peer_key, mark=False)
            await self.on_message(inner, conn)
        elif msg["t"] in ("fragment", "fragment_ack", "full_delivery"):
            if conn.delivery_rate.take() and self.delivery_rate.take():
                await self.on_message(msg, conn)
        elif msg["t"] == "peer":
            self._peer_record(msg)
        elif msg["t"] in ("hello", "auth"):
            raise Reject("unexpected handshake frame")
        elif msg["t"] in ("evidence", "evidence_records", "get_evidence"):
            await self._receive_evidence(conn, msg)
        else:
            await self.on_message(msg, conn)

    async def _receive_evidence(self, conn, msg):
        if conn.evidence_rate.take() and self.evidence_rate.take():
            await self.on_message(msg, conn)

    def _flood(self, m: dict, ttl: int, exclude=None, mark=True):
        frame = {"t": "flood", "ttl": ttl, "m": m}
        try:
            data = encode(frame)
            if mark:
                self.seen.add(H(m))
        except Reject:
            self.stats["dropped"] += 1
            return
        for k, c in list(self.conns.items()):
            if k != exclude and not c.enqueue(frame, data):
                self.stats["dropped"] += 1

    def broadcast(self, m: dict, ttl: int = 4):
        self._flood(m, ttl)

    def send(self, conn, m: dict):
        if not conn.enqueue(m):
            self.stats["dropped"] += 1

    def any_peer(self):
        c = list(self.conns.values())
        if not c:
            return None
        conn = c[self._any_cursor % len(c)]
        self._any_cursor += 1
        return conn

    # ----------------------------------------------------------- discovery
    def _peer_record(self, msg):
        try:
            require(fields(msg, "t rec sig"), "peer record")
            r = msg["rec"]
            require(fields(r, "key host port ts role") and pq.valid_public(r["key"]) and integer(r["ts"]), "record")
            now = time.time()
            require(now - RECORD_MAX_AGE <= r["ts"] <= now + 300, "record freshness")
            require(netaddr.gossip_dialable(r["host"], r["port"], self.allow_private), "record address policy")
            require(pq.verify(r["key"], M.peer_record(self.chain, r), msg["sig"]), "record signature")
        except (Reject, KeyError, TypeError):
            return
        self._book_add((r["host"], r["port"]), r["key"], r["ts"])

    def _book_add(self, k, key, ts) -> bool:
        if k in self.book or len(self.book) >= BOOK_MAX:
            return False
        g = netaddr.group(k[0])
        if sum(1 for hp in self.book if netaddr.group(hp[0]) == g) >= BOOK_PER_GROUP:
            return False
        self.book[k] = {"key": key, "ts": ts, "fails": 0, "next": 0.0, "source": "gossip"}
        return True

    def pick_candidates(self, now: float) -> list:
        """Outbound candidates from the address book: at most one per network
        group, and none from a group we already have an outbound link to."""
        connected = {c.addr for c in self.conns.values() if c.outbound}
        keys = set(self.conns)
        outbound = sum(1 for c in self.conns.values() if c.outbound)
        if outbound >= self.outbound_target:
            return []
        used = {netaddr.group(h) for h, _ in connected}
        cands = [hp for hp, e in self.book.items() if hp not in connected and hp not in self.static
                 and e.get("next", 0) <= now and e.get("key") not in keys]
        random.shuffle(cands)
        out = []
        for hp in cands:
            g = netaddr.group(hp[0])
            if g in used:
                continue
            used.add(g)
            out.append(hp)
            if len(out) >= self.outbound_target - outbound:
                break
        return out

    def add_static(self, host: str, port: int, key: str | None = None):
        self.static.add((host, port))
        self.book.setdefault((host, port), {"key": key, "ts": 0, "fails": 0, "next": 0.0, "source": "registry"})

    async def _advertise_loop(self):
        while True:
            await asyncio.sleep(30 + random.random() * 30)
            if self.advertise:
                r = {"key": self.key, "host": self.advertise[0], "port": self.advertise[1],
                     "ts": int(time.time()), "role": self.role}
                frame = {"t": "peer", "rec": r, "sig": pq.sign(self.seed, M.peer_record(self.chain, r))}
                for c in list(self.conns.values()):
                    c.enqueue(frame)

    async def _dial_loop(self):
        while True:
            connected = {c.addr for c in self.conns.values() if c.outbound}
            keys = set(self.conns)
            now = time.time()
            # static peers (config bootstrap, guardian endpoints) are always retried
            todo = [hp for hp in self.static if hp not in connected and self.book[hp].get("next", 0) <= now
                    and self.book[hp].get("key") not in keys]
            todo += self.pick_candidates(now)
            # Bound simultaneous TLS/ML-KEM setup even on a large static roster.
            todo = [hp for hp in todo if hp not in self.dialing]
            random.shuffle(todo)
            for h, p in todo[:8]:
                self._spawn(self._dial(h, p))
            await asyncio.sleep(2 + random.random())

    def peers(self) -> list:
        return [{"key_id": pq.key_id(k), "addr": f"{c.addr[0]}:{c.addr[1]}", "outbound": c.outbound,
                 "role": c.peer_info.get("role"), "score": c.score} for k, c in self.conns.items()]
