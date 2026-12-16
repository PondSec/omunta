"""First contact without mandatory DNS (v0.22).

Separates four things that used to blur together:

* **Service discovery** – where can I try to connect? Short-lived, signed
  endpoint announcements and a persistent local address book.
* **Connectivity** – which addresses actually answered recently?
* **Authentication** – the P2P key proven in the TLS-bound handshake. An
  address is only "verified" after the expected key answered there.
* **Voting power** – only the certified registry decides who is a guardian.
  An announcement never carries a role. A key counts as guardian endpoint
  only while its operator is active in the local, certified registry state.

A bootstrap package is an untrusted container of self-verifying parts. The
local, independently pinned genesis fingerprint stays the only trust root;
a key shipped inside a package is never its own root of trust.
"""
from __future__ import annotations

import base64
import json
import os
import random
import time
import zlib

from ..core import messages as M, pq
from ..core.codec import H, Reject, fields, hexstr, integer, require
from . import netaddr

ANN_MAX_LIFETIME = 7 * 24 * 3600
ANN_DEFAULT_LIFETIME = 6 * 3600
PACKAGE_FORMAT = "omunta-bootstrap-v1"
INVITE_PREFIX = "omunta-invite:"
MAX_PACKAGE_ENDPOINTS = 64
BOOK_FILE = "peers.json"

HELLO_SECONDS = 10           # heartbeat on an idle authenticated session
DEAD_SECONDS = 40            # no frame at all for this long: the session is stale
BACKOFF_BASE = 2.0
BACKOFF_MAX = 300.0


# ------------------------------------------------------------ announcements
def announcement_message(chain: str, body: dict) -> list:
    return [M.PROTOCOL, "endpoint-announcement", chain, body]


def announce(chain: str, p2p_seed: bytes, host: str, port: int, seq: int, now: float,
             lifetime: int = ANN_DEFAULT_LIFETIME) -> dict:
    body = {"key": pq.public_key(p2p_seed), "host": host, "port": port, "seq": seq,
            "expires": int(now) + lifetime}
    return {"t": "endpoint", "body": body, "sig": pq.sign(p2p_seed, announcement_message(chain, body))}


def check_announcement(chain: str, msg: object, now: float, *, allow_private: bool,
                       allow_loopback: bool = False) -> dict:
    """Signature, network binding, lifetime and address policy. No role."""
    require(fields(msg, "t body sig") and msg["t"] == "endpoint", "endpoint announcement")
    b = msg["body"]
    require(fields(b, "key host port seq expires") and pq.valid_public(b["key"]) and integer(b["seq"])
            and integer(b["expires"]), "announcement fields")
    require(now < b["expires"] <= now + ANN_MAX_LIFETIME, "announcement expired or lifetime too long")
    require(netaddr.gossip_dialable(b["host"], b["port"], allow_private)
            or allow_loopback and netaddr.classify(b["host"]) == "loopback" and integer(b["port"], 1, 65535),
            "announcement address policy")
    require(pq.verify(b["key"], announcement_message(chain, b), msg["sig"]), "announcement signature")
    return b


def guardian_p2p_keys(registry_state: dict) -> dict:
    """P2P key id -> operator id for operators that are *currently* active guardians."""
    return {pq.key_id(o["p2p"]): op for op, o in registry_state["ops"].items()
            if o.get("status") == "active" and o.get("seat")}


def retired_p2p_keys(registry_state: dict) -> set:
    """Key ids of guardian P2P keys whose operator is no longer active."""
    active = set(guardian_p2p_keys(registry_state))
    return {pq.key_id(o["p2p"]) for o in registry_state["ops"].values()
            if o.get("seat") is not None and o.get("status") in ("retired", "evicted", "banned")} - active


# ----------------------------------------------------------------- address book
class AddressBook:
    """Persistent, bounded address book with atomic replacement.

    The last set that produced at least one authenticated session is kept as
    ``peers.json.good``. A new set never replaces it until a connection from
    that new set succeeded, so a poisoned or stale update cannot erase the
    last working contacts.
    """

    def __init__(self, directory: str | None, limit: int = 512, per_group: int = 16):
        self.dir, self.limit, self.per_group = directory, limit, per_group
        self.entries: dict[tuple, dict] = {}
        self.ann: dict[str, dict] = {}        # p2p key -> newest verified announcement body
        self.signed: dict[str, dict] = {}     # p2p key -> that announcement as signed (for packages)
        self.dirty = False
        if directory:
            for name in (BOOK_FILE, BOOK_FILE + ".good"):
                if self._load(os.path.join(directory, name)):
                    break

    def _load(self, path) -> bool:
        try:
            with open(path) as f:
                data = json.load(f)
            require(type(data) is dict and data.get("format") == "omunta-peers-v1", "address book format")
            for e in data["entries"]:
                self.entries[(e["host"], int(e["port"]))] = {
                    "kid": e.get("kid"), "source": e.get("source", "persistent"), "ok": float(e.get("ok", 0)),
                    "fails": int(e.get("fails", 0)), "next": 0.0, "rtt": e.get("rtt"), "seen": float(e.get("seen", 0))}
            for body in data.get("announcements", []):
                if fields(body, "key host port seq expires") and pq.valid_public(body["key"]):
                    self.ann[body["key"]] = body
            return bool(self.entries)
        except (OSError, ValueError, KeyError, TypeError, Reject):
            return False

    def snapshot(self) -> dict:
        rows = [{"host": h, "port": p, "kid": e["kid"], "source": e["source"], "ok": e["ok"], "fails": e["fails"],
                 "rtt": e.get("rtt"), "seen": e.get("seen", 0)} for (h, p), e in sorted(self.entries.items())]
        # announcement bodies were verified on receipt; kept so restarts keep their expiry and sequence
        return {"format": "omunta-peers-v1", "entries": rows,
                "announcements": [self.ann[k] for k in sorted(self.ann)]}

    def save(self, *, success: bool) -> None:
        """Atomically replace peers.json; promote to .good only after a success."""
        if not self.dir:
            return
        data = json.dumps(self.snapshot(), sort_keys=True).encode()
        names = [BOOK_FILE] + ([BOOK_FILE + ".good"] if success else [])
        for name in names:
            path = os.path.join(self.dir, name)
            tmp = path + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                os.write(fd, data)
                os.fsync(fd)
            finally:
                os.close(fd)
            os.replace(tmp, path)
        self.dirty = False

    def add(self, host: str, port: int, kid: str | None, source: str, now: float = 0.0) -> bool:
        """``kid`` is the expected P2P key id, enforced during the handshake."""
        k = (host, port)
        if k in self.entries:
            e = self.entries[k]
            if kid and e["kid"] != kid:
                if e["kid"] is None or source in ("manual", "announcement"):
                    e["kid"] = kid      # a new key at this address must still answer the handshake
                else:
                    return False
            e["seen"] = max(e.get("seen", 0), now)
            return False
        if len(self.entries) >= self.limit:
            worst = max(self.entries, key=lambda x: (self.entries[x]["fails"], -self.entries[x]["ok"]))
            if self.entries[worst]["fails"] == 0:
                return False
            del self.entries[worst]
        g = netaddr.group(host)
        # v0.24: certified guardian endpoints (genesis/registry, at most
        # MAX_SEATS) are exempt from the per-group cap. The cap protects the
        # book against addresses injected by gossip; registry entries are not
        # injectable. Measured: with 32 guardians in one /16 the cap left a
        # partial guardian mesh and stalled consensus (docs/v24/SCALING.md).
        if source != "registry" and sum(1 for h, _ in self.entries
                                        if netaddr.group(h) == g and self.entries[(h, _)]["source"] != "registry"
                                        ) >= self.per_group:
            return False
        self.entries[k] = {"kid": kid, "source": source, "ok": 0.0, "fails": 0, "next": 0.0, "rtt": None, "seen": now}
        self.dirty = True
        return True

    def accept_announcement(self, b: dict, now: float, msg: dict | None = None) -> bool:
        """Newest sequence wins per key; older or equal sequences are ignored.
        The previous address of that key is dropped."""
        old = self.ann.get(b["key"])
        if old is not None and b["seq"] <= old["seq"]:
            return False
        self.ann[b["key"]] = b
        if msg is not None:
            self.signed[b["key"]] = msg
        else:
            self.signed.pop(b["key"], None)
        for hp, e in list(self.entries.items()):
            if e["kid"] == pq.key_id(b["key"]) and hp != (b["host"], b["port"]) and e["source"] == "announcement":
                del self.entries[hp]
        self.add(b["host"], b["port"], pq.key_id(b["key"]), "announcement", now)
        self.dirty = True
        return True

    def expire(self, now: float, retired: set) -> int:
        """Drop expired announcements and every address of a retired guardian key.
        ``retired`` holds key ids of guardian P2P keys that were rotated out or excluded."""
        gone = [k for k, b in self.ann.items() if b["expires"] <= now or pq.key_id(k) in retired]
        for key in gone:
            self.ann.pop(key, None)
            self.signed.pop(key, None)
        live = {pq.key_id(k) for k in self.ann}
        removed = 0
        for hp, e in list(self.entries.items()):
            if e["kid"] in retired or (e["source"] == "announcement" and e["kid"] not in live):
                del self.entries[hp]
                removed += 1
        if removed:
            self.dirty = True
        return removed

    def success(self, host, port, kid, rtt=None, now: float = 0.0):
        e = self.entries.get((host, port))
        if e is None:
            return
        e.update(ok=now or time.time(), fails=0, next=0.0, kid=kid)
        if rtt is not None:
            e["rtt"] = rtt if e.get("rtt") is None else 0.8 * e["rtt"] + 0.2 * rtt
        self.dirty = True

    def failure(self, host, port, now: float, rng=random.random):
        e = self.entries.get((host, port))
        if e is None:
            return
        e["fails"] += 1
        e["next"] = now + backoff(e["fails"], rng)
        self.dirty = True


def backoff(fails: int, rng=random.random) -> float:
    """Exponential backoff with full jitter in [base/2, base], capped."""
    base = min(BACKOFF_MAX, BACKOFF_BASE * 2 ** min(fails, 10))
    return base / 2 + rng() * base / 2


# ---------------------------------------------------------- neighbour choice
def choose(book: AddressBook, now: float, *, want: int, connected: set, guardian_keys: dict,
           rng: random.Random | None = None, explore: float = 0.25, max_guardian_share: float = 0.5) -> list:
    """Pick outbound targets.

    Locally measured reliability and latency count; self-reported load does
    not exist here. One target per network group, diversity across sources,
    a random exploration share, and no more than ``max_guardian_share`` of
    the slots on guardian endpoints, so many Full Nodes do not pile onto the
    same voting process while other peers can serve verifiable data.
    """
    rng = rng or random.Random()
    if want <= 0:
        return []
    used_groups = {netaddr.group(h) for h, _ in connected}
    cands = [(hp, e) for hp, e in book.entries.items() if hp not in connected and e.get("next", 0) <= now]

    def score(item):
        hp, e = item
        reliability = (1 if e["ok"] else 0.5) / (1 + e["fails"])
        latency = 1.0 / (1.0 + (e.get("rtt") or 0.5))
        fresh = 1.0 if e["ok"] and now - e["ok"] < 3600 else 0.6
        return reliability * latency * fresh + rng.random() * 0.05

    cands.sort(key=score, reverse=True)
    explore_n = max(1, int(round(want * explore))) if len(cands) > want else 0
    guardians = sum(1 for hp in connected if book.entries.get(hp, {}).get("kid") in guardian_keys)
    cap = max(1, int(want * max_guardian_share + 0.5)) if len(cands) > want else want
    out, sources = [], {}
    pool = cands[: max(want - explore_n, 0) * 3] if explore_n else cands
    rest = [c for c in cands if c not in pool]
    rng.shuffle(rest)
    for hp, e in pool[:] + rest[:explore_n * 3]:
        if len(out) >= want:
            break
        g = netaddr.group(hp[0])
        if g in used_groups:
            continue
        is_g = e.get("kid") in guardian_keys
        if is_g and guardians >= cap:
            continue
        if sources.get(e["source"], 0) >= max(2, want // 2) and len(cands) > want:
            continue
        used_groups.add(g)
        sources[e["source"]] = sources.get(e["source"], 0) + 1
        guardians += is_g
        out.append(hp)
    return out


# ------------------------------------------------------------ peer state machine
STATES = ("idle", "connecting", "handshake", "exchange", "syncing", "ready", "stale", "backoff")
EDGES = {
    "idle": {"connecting"},
    "connecting": {"handshake", "backoff"},
    "handshake": {"exchange", "backoff"},
    "exchange": {"syncing", "ready", "stale", "backoff"},
    "syncing": {"ready", "stale", "backoff"},
    "ready": {"syncing", "stale", "backoff"},
    "stale": {"backoff", "connecting"},
    "backoff": {"connecting", "idle"},
}


class PeerState:
    """Explicit per-target connection state with timestamps (observability)."""

    def __init__(self, now: float):
        self.state, self.since, self.history = "idle", now, []
        self.last_rx = now
        self.fails = 0

    def go(self, new: str, now: float) -> None:
        require(new in EDGES[self.state], f"peer transition {self.state}->{new}")
        self.history.append((self.state, new, round(now, 3)))
        del self.history[:-16]
        self.state, self.since = new, now
        if new == "backoff":
            self.fails += 1
        if new == "ready":
            self.fails = 0

    def heard(self, now: float) -> None:
        self.last_rx = now

    def check(self, now: float) -> str | None:
        """'ping' when idle for HELLO_SECONDS, 'dead' after DEAD_SECONDS."""
        if self.state not in ("exchange", "syncing", "ready"):
            return None
        quiet = now - self.last_rx
        if quiet >= DEAD_SECONDS:
            return "dead"
        if quiet >= HELLO_SECONDS:
            return "ping"
        return None


# ------------------------------------------------------------- packages
def make_package(chain: str, *, config_version: int, config_digest: str, reference: dict | None,
                 announcements: list, now: float) -> dict:
    anns = sorted(announcements, key=lambda a: (a["body"]["key"], a["body"]["seq"]))[:MAX_PACKAGE_ENDPOINTS]
    return {"format": PACKAGE_FORMAT, "chain": chain, "created": int(now), "config_version": config_version,
            "config_digest": config_digest, "reference": reference, "endpoints": anns}


def verify_package(pkg: object, *, chain: str, known_configs: dict, check_reference, now: float,
                   allow_private: bool, allow_loopback: bool = False) -> dict:
    """Return {'status', 'endpoints', 'reference_step', 'rejected'}.

    ``known_configs`` maps config digests the node already trusts to views.
    ``check_reference(record, cfg)`` verifies the certified reference record.
    'verified' means: same pinned chain, a certified reference under a
    locally trusted configuration. Anything else is 'unconfirmed' and is
    never displayed as a current, safe state. Endpoints are usable for
    connection attempts in both cases; their keys are checked on connect.
    """
    require(fields(pkg, "format chain created config_version config_digest reference endpoints")
            and pkg["format"] == PACKAGE_FORMAT, "bootstrap package")
    require(pkg["chain"] == chain, "bootstrap package for another network (genesis fingerprint mismatch)")
    require(type(pkg["endpoints"]) is list and len(pkg["endpoints"]) <= MAX_PACKAGE_ENDPOINTS, "package endpoints")
    status, step = "unconfirmed", None
    cfg = known_configs.get(pkg["config_digest"])
    if cfg is not None and pkg["reference"] is not None:
        try:
            check_reference(pkg["reference"], cfg)
            status, step = "verified", pkg["reference"]["body"]["step"]
        except (Reject, KeyError, TypeError):
            status = "invalid-reference"
    good, rejected = [], 0
    for a in pkg["endpoints"]:
        try:
            good.append(check_announcement(chain, a, now, allow_private=allow_private, allow_loopback=allow_loopback))
        except (Reject, KeyError, TypeError):
            rejected += 1
    return {"status": status, "endpoints": good, "reference_step": step, "rejected": rejected}


def invite(chain: str, endpoints: list) -> str:
    """Compact, QR-sized contact list: host, port and the expected key id.
    No signatures: the key id is enforced during the handshake."""
    body = json.dumps({"c": chain, "e": [[h, p, k] for h, p, k in endpoints][:8]}, separators=(",", ":"))
    return INVITE_PREFIX + base64.urlsafe_b64encode(zlib.compress(body.encode(), 9)).decode().rstrip("=")


def parse_invite(text: str, chain: str) -> list:
    require(type(text) is str and text.startswith(INVITE_PREFIX) and len(text) < 2048, "invite format")
    raw = text[len(INVITE_PREFIX):]
    try:
        body = json.loads(zlib.decompress(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), bufsize=4096))
    except (ValueError, zlib.error) as e:
        raise Reject("invite encoding") from e
    require(type(body) is dict and body.get("c") == chain, "invite for another network")
    out = []
    for item in body.get("e", [])[:8]:
        require(type(item) is list and len(item) == 3 and hexstr(item[2], 32), "invite entry")
        host, port, kid = item
        require(type(host) is str and netaddr.classify(host) != "hostname" and integer(port, 1, 65535),
                "invites carry IP literals only")
        out.append((host, port, kid))
    return out
