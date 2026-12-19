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
from . import bootstrap as B, netaddr, transport

log = logging.getLogger("omunta.p2p")
SEEN_MAX = 100_000
BAN_SECONDS = 600
RECORD_MAX_AGE = 24 * 3600
BOOK_MAX = 2000
BOOK_PER_GROUP = 16       # one network group (/16 IPv4, /32 IPv6) cannot fill the address book
RELAY_FANOUT = 4          # v0.24 structured gossip: extra relay targets per hop
SEMANTIC_COPIES = 2       # distinct copies relayed per consensus slot (equivocation stays visible)


def semantic_key(m: dict):
    """Consensus slot of a message for relay deduplication (v0.24).

    Distinct encodings of the same slot (e.g. commit certificates of one
    instance with different signer subsets) are relayed at most
    ``SEMANTIC_COPIES`` times. Up to two distinct copies keep conflicting
    votes visible to fraud detection. Processing is unaffected: every node
    still verifies what it receives directly."""
    t = m.get("t")
    try:
        if t == "vote":
            v = m["vote"]
            return ("vote", v["obj"], v["step"], v["view"], v["phase"], v["seat"])
        if t == "qc":
            q = m["qc"]
            view = -1 if q["phase"] == "commit" else q["view"]
            return ("qc", m["obj"], m["step"], q["phase"], view)
        if t == "newview":
            return ("newview", m["obj"], m["step"], m["view"], m["seat"], m.get("high") is None)
        if t == "proposal":
            return ("proposal", m["obj"], m["step"], m["view"])
    except (KeyError, TypeError):
        return None
    return None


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
                 max_inbound: int = 64, max_per_ip: int = 8, outbound_target: int = 8, static_peers=(),
                 listen: bool = True, source_host: str | None = None, allow_loopback: bool = False,
                 registry_view=None, persist_book: bool = True):
        self.chain = chain
        self.seed = p2p_seed
        self.key = pq.public_key(p2p_seed)
        self.listen = (listen_host, listen_port)
        self.allow_private = allow_private
        self.advertise = advertise
        self.on_message = on_message
        self.caps: list = []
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
        # v0.22: persistent book (verified persistent peers first, then config/package, then manual)
        self.listen_enabled, self.source_host, self.allow_loopback = listen, source_host, allow_loopback
        self.registry_view = registry_view or (lambda: ({}, set()))
        self.addrbook = B.AddressBook(data_dir if persist_book else None)
        self.book = self.addrbook.entries      # (host, port) -> {"kid", "source", "ok", "fails", "next", ...}
        self.loaded_persistent = len(self.book)
        self.dialing = set()
        self.static = set()
        self.states: dict[tuple, B.PeerState] = {}
        self.ever_inbound = 0
        self.last_connected = 0.0
        self.started_at = time.time()
        self.seq = int(time.time())
        for item in list(bootstrap) + list(static_peers):
            h, p = netaddr.parse_hostport(item)
            self.static.add((h, p))
            self.addrbook.add(h, p, None, "config")
        self.server = None
        self.tasks: set = set()
        self.types: dict[str, dict] = {}     # v0.22 per message type counters
        self.stats = {"in": 0, "out": 0, "dropped": 0, "rejected": 0, "handshake_fail": 0, "key_mismatch": 0,
                      "pings": 0, "stale_closed": 0, "announcements": 0}
        self._any_cursor = 0
        # v0.24 dissemination
        self.routing = "v23"
        self.fanout = RELAY_FANOUT
        self.semantic_count: dict = {}
        self.closed_bytes = [0, 0, 0.0]      # sent, received, throttled seconds of closed sessions
        self.guardian_keys = lambda: set()

    # ------------------------------------------------------------ lifecycle
    async def start(self):
        if self.listen_enabled:
            self.server = await asyncio.start_server(self._accept, self.listen[0], self.listen[1], ssl=self.sctx,
                                                     limit=transport.MAX_FRAME + 16)
        self._spawn(self._dial_loop())
        self._spawn(self._advertise_loop())
        self._spawn(self._book_loop())

    async def stop(self):
        if self.server:
            self.server.close()
        try:
            self.addrbook.save(success=any(c.outbound for c in self.conns.values()))
        except OSError:
            pass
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
        d = {"role": self.role, "advertise": None if not self.advertise else
             {"host": self.advertise[0], "port": self.advertise[1]}}
        if self.caps:
            # versioned capability negotiation (heal A); absent for peers without
            # new features, so the legacy hello stays byte-identical
            d["caps"] = sorted(self.caps)
        return d

    @staticmethod
    def peer_caps(conn) -> frozenset:
        caps = conn.peer_info.get("caps") if type(conn.peer_info) is dict else None
        if type(caps) is not list or len(caps) > 16:
            return frozenset()
        return frozenset(c for c in caps if type(c) is str and 0 < len(c) <= 32)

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
        self.ever_inbound += 1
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

    def _state(self, hp, new):
        st = self.states.get(hp)
        if st is None:
            st = self.states[hp] = B.PeerState(time.time())
        try:
            st.go(new, time.time())
        except Reject:
            st.state = new          # observability only; never blocks a connection
        return st

    async def _connect(self, host: str, port: int):
        hp = (host, port)
        self._state(hp, "connecting")
        local = (self.source_host, 0) if self.source_host else None
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=self.cctx, limit=transport.MAX_FRAME + 16, local_addr=local),
                transport.HANDSHAKE_TIMEOUT)
        except (OSError, asyncio.TimeoutError):
            self.addrbook.failure(host, port, time.time())
            self._state(hp, "backoff")
            return
        conn = transport.Conn(reader, writer, outbound=True, addr=hp)
        conn.t_open = t0
        started = time.monotonic()
        await self._run(conn)
        self._state(hp, "backoff")
        entry = self.book.get(hp)
        if entry is not None and time.monotonic() - started < 2:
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
        if conn.outbound:
            hp = conn.addr
            self._state(hp, "handshake")
            expected = self.book.get(hp, {}).get("kid")
            kid = pq.key_id(conn.peer_key)
            if expected and kid != expected:
                # an address never authenticates a key: the pinned key must answer
                self.stats["key_mismatch"] += 1
                self.addrbook.failure(hp[0], hp[1], time.time())
                conn.close()
                return
            self.addrbook.success(hp[0], hp[1], kid, rtt=time.monotonic() - getattr(conn, "t_open", time.monotonic()),
                                  now=time.time())
            self._state(hp, "exchange")
            self._state(hp, "ready")
        if conn.peer_key in self.conns:
            conn.close()     # keep the existing connection
            return
        self.conns[conn.peer_key] = conn
        self.last_connected = time.time()
        conn.last_rx = time.monotonic()
        sender = self._spawn(self._writer(conn))
        beat = self._spawn(self._heartbeat(conn))
        try:
            while not conn.closed:
                msg = await conn.recv()
                conn.last_rx = time.monotonic()
                self.stats["in"] += 1
                await self._receive(conn, msg)
        except (Reject, OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError) as e:
            if isinstance(e, Reject):
                self._penalise(conn, 50)
        finally:
            sender.cancel()
            beat.cancel()
            conn.close()
            self.closed_bytes[0] += conn.sent_bytes
            self.closed_bytes[1] += conn.received_bytes
            self.closed_bytes[2] += conn.throttled
            if self.conns.get(conn.peer_key) is conn:
                del self.conns[conn.peer_key]

    async def _heartbeat(self, conn):
        """Light liveness on the existing authenticated session: no signatures."""
        while not conn.closed:
            await asyncio.sleep(B.HELLO_SECONDS / 2 * (0.8 + 0.4 * random.random()))
            quiet = time.monotonic() - conn.last_rx
            if quiet >= B.DEAD_SECONDS:
                self.stats["stale_closed"] += 1
                if conn.outbound:
                    self._state(conn.addr, "stale")
                conn.close()
                return
            if quiet >= B.HELLO_SECONDS:
                self.stats["pings"] += 1
                conn.ping_sent = time.monotonic()
                conn.enqueue({"t": "ping"})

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
    def _count(self, kind, key, n=1):
        t = self.types.setdefault(key, {"rx": 0, "rx_dup": 0, "tx": 0, "tx_drop": 0})
        t[kind] = t.get(kind, 0) + n

    async def _receive(self, conn, msg):
        require(type(msg) is dict and type(msg.get("t")) is str, "frame")
        inner_t = msg["m"].get("t") if msg["t"] == "flood" and type(msg.get("m")) is dict else msg["t"]
        self._count("rx", str(inner_t)[:24])
        if msg["t"] == "flood":
            require(fields(msg, "t ttl m") and integer(msg["ttl"], 0, 8) and type(msg["m"]) is dict, "flood")
            inner = msg["m"]
            if inner.get("t") == "evidence":
                await self._receive_evidence(conn, inner)
                return
            if inner.get("t") in ("full_delivery", "fragment", "delivery_batch_offer"):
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
                self._count("rx_dup", str(inner.get("t"))[:24])
                return
            if msg["ttl"] > 0 and self._relay_allowed(inner):
                if self.routing == "v24":
                    self._gossip(inner, msg["ttl"] - 1, h, exclude=conn.peer_key)
                else:
                    self._flood(inner, msg["ttl"] - 1, exclude=conn.peer_key, mark=False)
            await self.on_message(inner, conn)
        elif msg["t"] in ("fragment", "fragment_ack", "full_delivery", "delivery_batch_offer", "delivery_batch_ack"):
            if conn.delivery_rate.take() and self.delivery_rate.take():
                await self.on_message(msg, conn)
        elif msg["t"] == "peer":
            self._peer_record(msg)
        elif msg["t"] == "ping":
            conn.enqueue({"t": "pong"})
        elif msg["t"] == "pong":
            sent = getattr(conn, "ping_sent", None)
            if sent is not None and conn.outbound:
                self.addrbook.success(conn.addr[0], conn.addr[1], pq.key_id(conn.peer_key),
                                      rtt=time.monotonic() - sent, now=time.time())
        elif msg["t"] == "endpoint":
            self._endpoint(conn, msg)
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
            if k == exclude:
                continue
            if c.enqueue(frame, data):
                self._count("tx", str(m.get("t"))[:24])
            else:
                self.stats["dropped"] += 1
                self._count("tx_drop", str(m.get("t"))[:24])

    def broadcast(self, m: dict, ttl: int = 4):
        if self.routing == "v24":
            self._relay_allowed(m)     # own copy occupies one semantic slot
        self._flood(m, ttl)

    def _relay_allowed(self, m: dict) -> bool:
        if self.routing != "v24":
            return True
        key = semantic_key(m)
        if key is None:
            return True
        n = self.semantic_count.get(key, 0)
        if n >= SEMANTIC_COPIES:
            self._count("relay_suppressed", str(m.get("t"))[:24])
            return False
        self.semantic_count[key] = n + 1
        if len(self.semantic_count) > SEEN_MAX:
            for k in list(self.semantic_count)[: SEEN_MAX // 4]:
                del self.semantic_count[k]
        return True

    def _gossip(self, m: dict, ttl: int, h: str, exclude=None):
        """Structured gossip: all non-guardian peers (followers rely on us)
        plus ``fanout`` guardian peers chosen by a per-message hash order.
        The origin already sent to every direct peer, so this only adds
        redundant paths for peers without a direct session."""
        frame = {"t": "flood", "ttl": ttl, "m": m}
        try:
            data = encode(frame)
        except Reject:
            self.stats["dropped"] += 1
            return
        guardians = self.guardian_keys()
        others, gk = [], []
        for k, c in self.conns.items():
            if k == exclude:
                continue
            (gk if pq.key_id(k) in guardians else others).append((k, c))
        gk.sort(key=lambda kc: H([h, kc[0][:64]]))
        # Fanout gossip is only redundancy on top of a full guardian mesh.
        # For every guardian without a direct session (NAT, address limits,
        # a crashed peer) widen the fanout by two, so a sparse mesh still
        # floods while one crashed guardian costs only two extra frames
        # instead of a relay to every peer (bounded by SEMANTIC_COPIES).
        linked = sum(1 for k in self.conns if pq.key_id(k) in guardians)
        missing = len(guardians) - (1 if pq.key_id(self.key) in guardians else 0) - linked
        width = self.fanout
        if missing > 0:
            width += 2 * missing
            self.stats["partial_relays"] = self.stats.get("partial_relays", 0) + 1
        for k, c in others + gk[:width]:
            if c.enqueue(frame, data):
                self._count("tx", str(m.get("t"))[:24])
            else:
                self.stats["dropped"] += 1
                self._count("tx_drop", str(m.get("t"))[:24])

    def send_to_key(self, key: str, m: dict) -> bool:
        """Direct authenticated session to a known peer key, if one exists."""
        c = self.conns.get(key)
        if c is None or c.closed:
            return False
        return self.send(c, m)

    def send(self, conn, m: dict) -> bool:
        kind = str(m.get("t"))[:24]
        if conn.enqueue(m):
            self._count("tx", kind)
            return True
        self.stats["dropped"] += 1
        self._count("tx_drop", kind)
        return False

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
        return self.addrbook.add(k[0], k[1], pq.key_id(key), "gossip", ts)

    def _endpoint(self, conn, msg):
        """Signed endpoint announcement: verify, keep the newest, forward once."""
        try:
            b = B.check_announcement(self.chain, msg, time.time(), allow_private=self.allow_private,
                                     allow_loopback=self.allow_loopback)
        except (Reject, KeyError, TypeError):
            self._penalise(conn, 5)
            return
        if b["key"] == self.key:
            return
        _, retired = self.registry_view()
        if pq.key_id(b["key"]) in retired:
            return
        if self.addrbook.accept_announcement(b, time.time(), msg):
            self.stats["announcements"] += 1
            targets = [c for k, c in self.conns.items() if c is not conn and k != b["key"]]
            # Each origin already advertises to all direct peers. Repeating
            # every endpoint on every mesh edge costs cubic traffic.
            if self.routing == "v24" and len(targets) > self.fanout:
                targets = random.sample(targets, self.fanout)
            data = encode(msg)
            for target in targets:
                target.enqueue(msg, data)

    def pick_candidates(self, now: float) -> list:
        """Outbound candidates chosen by local measurements (bootstrap.choose)."""
        connected = {c.addr for c in self.conns.values() if c.outbound}
        outbound = len(connected)
        if outbound >= self.outbound_target:
            return []
        kids = {pq.key_id(k) for k in self.conns}
        guardians, _ = self.registry_view()
        pool = B.AddressBook(None)
        pool.entries = {hp: e for hp, e in self.book.items() if hp not in self.static and e.get("kid") not in kids}
        return B.choose(pool, now, want=self.outbound_target - outbound, connected=connected,
                        guardian_keys=guardians)

    def add_static(self, host: str, port: int, key: str | None = None, source: str = "registry"):
        self.static.add((host, port))
        self.addrbook.add(host, port, None if key is None else (key if len(key) == 64 else pq.key_id(key)), source)

    def import_contact(self, host: str, port: int, kid: str | None, source: str = "manual") -> None:
        """Manual or invite contact. Tried like a static peer; its key is enforced on connect."""
        self.add_static(host, port, kid, source)
        self.book[(host, port)]["next"] = 0.0

    async def _book_loop(self):
        while True:
            await asyncio.sleep(15 + random.random() * 10)
            now = time.time()
            _, retired = self.registry_view()
            self.addrbook.expire(now, retired)
            if self.addrbook.dirty:
                try:
                    self.addrbook.save(success=any(c.outbound for c in self.conns.values()))
                except OSError as e:
                    log.warning("address book not saved: %s", e)

    def metrics(self) -> dict:
        queued = [c.queue.qsize() for c in self.conns.values()]
        return {"types": self.types, "stats": self.stats, "connections": len(self.conns),
                "queue_max": max(queued, default=0), "queue_sum": sum(queued),
                "queued_bytes_max": max((c.queued_bytes for c in self.conns.values()), default=0),
                "dialing": len(self.dialing),
                "sent_bytes": self.closed_bytes[0] + sum(c.sent_bytes for c in self.conns.values()),
                "received_bytes": self.closed_bytes[1] + sum(c.received_bytes for c in self.conns.values()),
                "throttled_seconds": round(self.closed_bytes[2] + sum(c.throttled for c in self.conns.values()), 3),
                "routing": self.routing}

    def overview(self) -> dict:
        """Operator view: bootstrap sources, states, known vs verified peers, reachability."""
        guardians, _ = self.registry_view()
        verified = [hp for hp, e in self.book.items() if e.get("ok")]
        out = [c for c in self.conns.values() if c.outbound]
        states = {}
        for st in self.states.values():
            states[st.state] = states.get(st.state, 0) + 1
        offline = not self.conns and time.time() - max(self.last_connected, self.started_at) > 60
        return {"known_addresses": len(self.book), "verified_addresses": len(verified),
                "loaded_from_disk": self.loaded_persistent,
                "sources": sorted({e["source"] for e in self.book.values()}),
                "connections": {"outbound": len(out), "inbound": len(self.conns) - len(out),
                                "guardian_links": sum(pq.key_id(k) in guardians for k in self.conns)},
                "states": states, "listening": self.listen_enabled,
                "own_reachability": "inbound-seen" if self.ever_inbound else
                                    ("outbound-only" if not self.listen_enabled else "no-inbound-observed"),
                "status": "no-reachable-entry-point" if offline else ("connected" if self.conns else "connecting"),
                "hint": ("Kein erreichbarer Einstiegspunkt: aktuellen Kontakt importieren "
                         "(omunta bootstrap import <Einladung|Paket> oder admin add_peer).") if offline else None}

    async def _advertise_loop(self):
        while True:
            await asyncio.sleep(30 + random.random() * 30)
            if self.advertise and self.listen_enabled:
                r = {"key": self.key, "host": self.advertise[0], "port": self.advertise[1],
                     "ts": int(time.time()), "role": self.role}
                frame = {"t": "peer", "rec": r, "sig": pq.sign(self.seed, M.peer_record(self.chain, r))}
                self.seq = max(self.seq + 1, int(time.time()))
                ann = self.announcement()
                for c in list(self.conns.values()):
                    c.enqueue(frame)
                    c.enqueue(ann)

    def announcement(self) -> dict | None:
        if not (self.advertise and self.listen_enabled):
            return None
        return B.announce(self.chain, self.seed, self.advertise[0], self.advertise[1], self.seq, time.time())

    async def _dial_loop(self):
        while True:
            connected = {c.addr for c in self.conns.values() if c.outbound}
            keys = set(self.conns)
            now = time.time()
            # static peers (config bootstrap, guardian endpoints) are always retried
            kids = {pq.key_id(k) for k in keys}
            todo = [hp for hp in self.static if hp in self.book and hp not in connected
                    and self.book[hp].get("next", 0) <= now and self.book[hp].get("kid") not in kids]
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
