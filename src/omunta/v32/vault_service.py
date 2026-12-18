"""VAULT-001b: private multi-process vault service (RESEARCH LAB, synthetic data only).

Brings the v0.31 document vault (:mod:`omunta.research.vault`,
:mod:`omunta.research.storage_market`) from one in-memory process to
separate holder processes on one machine:

* ``HolderServer`` - one process per holder. Stores encrypted fragments on
  disk (atomic write), accepts a fragment only if it hits the Merkle root the
  client names, answers fetch, inventory and storage-proof requests. It never
  sees plaintext or key material and logs only anchor prefixes, indices and
  sizes.
* ``VaultClient`` - the wallet side. Encrypts (ML-KEM-768 + AES-256-GCM),
  splits k of n (Reed-Solomon), signs the anchor (ML-DSA-65), keeps a local
  catalogue with an upload journal and the ciphertext staging file until all
  n fragments are confirmed, so an interrupted upload resumes without
  re-encryption. ``status`` checks every holder, ``retrieve`` accepts any k
  verified fragments, ``audit`` runs Merkle storage proofs.

Wire format (TCP, one request per connection): ``u32 header length``,
canonical JSON header (``core.codec``), ``u32 payload length``, payload.
Holder placement uses :func:`storage_market.assign` (one holder per
self-declared region) with the anchor id as beacon. This is a lab service
next to ``omuntad``; it is not wired into consensus, payment or the ledger.

CLI: ``python -m omunta.v32.vault_service holder --dir D --region R [--port P]``
prints ``READY <port>`` on stdout once listening.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import socket
import socketserver
import struct
import sys
import threading

from ..core.codec import Reject, decode, encode, require
from ..research import storage_market as S

MAX_HEADER = 64 * 1024
MAX_PAYLOAD = 64 * 1024 * 1024
TIMEOUT = 10.0
log = logging.getLogger("omunta.vault")


# ---------------------------------------------------------------- framing
def _recv_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(1 << 20, n - len(buf)))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return bytes(buf)


def send_msg(sock, header: dict, payload: bytes = b"") -> None:
    h = encode(header)
    require(len(h) <= MAX_HEADER and len(payload) <= MAX_PAYLOAD, "message too large")
    sock.sendall(struct.pack(">I", len(h)) + h + struct.pack(">I", len(payload)) + payload)


def recv_msg(sock) -> tuple[dict, bytes]:
    hl = struct.unpack(">I", _recv_exact(sock, 4))[0]
    require(hl <= MAX_HEADER, "header too large")
    header = decode(_recv_exact(sock, hl))
    require(isinstance(header, dict), "header must be a map")
    pl = struct.unpack(">I", _recv_exact(sock, 4))[0]
    require(pl <= MAX_PAYLOAD, "payload too large")
    return header, _recv_exact(sock, pl)


def _aid_ok(aid) -> bool:
    return isinstance(aid, str) and len(aid) == 64 and all(c in "0123456789abcdef" for c in aid)


def merkle_root(frag: bytes) -> str:
    return S.merkle_levels([S._leaf_hash(x) for x in S.leaves(frag)])[-1][0].hex()


# ---------------------------------------------------------------- holder process
class HolderStore:
    def __init__(self, root: str):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def _path(self, aid: str, idx: int) -> str:
        return os.path.join(self.root, aid, f"{idx}.frag")

    def put(self, aid: str, idx: int, frag: bytes) -> None:
        d = os.path.join(self.root, aid)
        os.makedirs(d, exist_ok=True)
        tmp = self._path(aid, idx) + ".tmp"
        with open(tmp, "wb") as f:
            f.write(frag)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self._path(aid, idx))

    def get(self, aid: str, idx: int) -> bytes | None:
        try:
            with open(self._path(aid, idx), "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def inventory(self) -> list:
        out = []
        for aid in sorted(os.listdir(self.root)):
            if not _aid_ok(aid):
                continue
            for name in sorted(os.listdir(os.path.join(self.root, aid))):
                if name.endswith(".frag"):
                    out.append([aid, int(name[:-5])])
        return out


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        srv = self.server
        self.request.settimeout(TIMEOUT)
        try:
            h, payload = recv_msg(self.request)
            reply, body = srv.dispatch(h, payload)
        except (Reject, ValueError, ConnectionError, OSError) as e:   # never echo payload bytes
            reply, body = {"ok": 0, "error": str(e)[:200]}, b""
        try:
            send_msg(self.request, reply, body)
        except OSError:
            pass


class HolderServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, directory: str, region: str, port: int = 0):
        super().__init__(("127.0.0.1", port), _Handler)
        self.store, self.region, self.lock = HolderStore(directory), region, threading.Lock()

    def dispatch(self, h: dict, payload: bytes):
        op = h.get("op")
        if op == "ping":
            return {"ok": 1, "region": self.region}, b""
        if op == "inventory":
            return {"ok": 1, "items": self.store.inventory()}, b""
        aid, idx = h.get("aid"), h.get("idx")
        require(_aid_ok(aid) and type(idx) is int and 0 <= idx < 255, "bad fragment address")
        if op == "put":
            root, flen = h.get("root"), h.get("frag_len")
            require(type(flen) is int and len(payload) == flen and flen % S.LEAF == 0, "fragment length mismatch")
            require(merkle_root(payload) == root, "fragment does not match the anchored root")
            with self.lock:
                self.store.put(aid, idx, payload)
            log.info("put anchor=%s idx=%d bytes=%d", aid[:12], idx, len(payload))
            return {"ok": 1}, b""
        frag = self.store.get(aid, idx)
        if frag is None:
            log.info("miss anchor=%s idx=%d", aid[:12], idx)
            return {"ok": 0, "error": "fragment not held"}, b""
        if op == "get":
            log.info("get anchor=%s idx=%d bytes=%d", aid[:12], idx, len(frag))
            return {"ok": 1}, frag
        if op == "prove":
            leaves_idx = h.get("leaves")
            n_leaves = len(frag) // S.LEAF
            require(isinstance(leaves_idx, list) and 0 < len(leaves_idx) <= 64
                    and all(type(i) is int and 0 <= i < n_leaves for i in leaves_idx), "bad challenge")
            levels = S.merkle_levels([S._leaf_hash(x) for x in S.leaves(frag)])
            resp = S.respond(frag, levels, leaves_idx)
            body = encode([[leaf.hex(), [None if x is None else x.hex() for x in path]] for leaf, path in resp])
            log.info("prove anchor=%s idx=%d q=%d", aid[:12], idx, len(leaves_idx))
            return {"ok": 1}, body
        raise Reject("unknown operation")


def call(addr, header: dict, payload: bytes = b"", timeout: float = TIMEOUT):
    with socket.create_connection(addr, timeout=timeout) as s:
        s.settimeout(timeout)
        send_msg(s, header, payload)
        return recv_msg(s)


# ---------------------------------------------------------------- client (wallet side)
class VaultError(Exception):
    """User-facing error without secrets or plaintext."""


class VaultClient:
    """``holders``: {holder_id: (host, port, region)}. ``home``: catalogue directory."""

    def __init__(self, keys, holders: dict, home: str):
        self.keys, self.holders, self.home = keys, dict(holders), home
        os.makedirs(os.path.join(home, "staging"), exist_ok=True)
        self.catalog_path = os.path.join(home, "catalog.json")
        self.catalog = json.load(open(self.catalog_path)) if os.path.exists(self.catalog_path) else {}

    def _save(self):
        tmp = self.catalog_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.catalog, f, sort_keys=True)
        os.replace(tmp, self.catalog_path)

    def _addr(self, hid):
        host, port, _ = self.holders[hid]
        return (host, port)

    def _staging(self, aid):
        return os.path.join(self.home, "staging", aid + ".blob")

    # --- upload with journal
    def upload(self, name: str, data: bytes, *, k: int = 5, n: int = 7, duration: int = 30, fee: int = 7_000) -> str:
        from ..core import pq
        from ..research.vault import DOMAIN, seal_document
        blob = S.encrypt(seal_document(name, data), self.keys.kem_pub)
        prep = S.prepare(blob, k, n)
        tx = S.anchor(prep, owner=self.keys.owner, duration_epochs=duration, fee=fee)
        tx["owner_pub"] = self.keys.dsa_pub
        tx["sig"] = pq.sign(self.keys.dsa_seed, [DOMAIN, "anchor", tx["id"]])
        aid = tx["id"]
        regions = {hid: reg for hid, (_, _, reg) in self.holders.items()}
        placement = S.assign(aid, aid, regions, n)
        with open(self._staging(aid) + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(self._staging(aid) + ".tmp", self._staging(aid))
        self.catalog[aid] = {"tx": tx, "holders": placement, "confirmed": [], "complete": 0}
        self._save()                                           # journal before the first byte leaves
        self._push(aid, prep["fragments"])
        return aid

    def _push(self, aid, fragments):
        entry = self.catalog[aid]
        tx = entry["tx"]
        for i, hid in enumerate(entry["holders"]):
            if i in entry["confirmed"]:
                continue
            try:
                h, _ = call(self._addr(hid), {"op": "put", "aid": aid, "idx": i, "root": tx["roots"][i],
                                              "frag_len": tx["frag_len"]}, fragments[i])
            except OSError:
                continue
            if h.get("ok") == 1:
                entry["confirmed"].append(i)
                self._save()
        if len(entry["confirmed"]) == tx["n"]:
            entry["complete"] = 1
            self._save()
            try:
                os.remove(self._staging(aid))
            except FileNotFoundError:
                pass

    def pending(self) -> list:
        return sorted(a for a, e in self.catalog.items() if not e["complete"])

    def resume(self) -> dict:
        """Finish interrupted uploads from the staged ciphertext (no re-encryption)."""
        out = {}
        for aid in self.pending():
            tx = self.catalog[aid]["tx"]
            with open(self._staging(aid), "rb") as f:
                blob = f.read()
            prep = S.prepare(blob, tx["k"], tx["n"])
            require([r.hex() for r in prep["roots"]] == tx["roots"], "staged ciphertext does not match the anchor")
            self._push(aid, prep["fragments"])
            out[aid] = len(self.catalog[aid]["confirmed"])
        return out

    # --- listing and status
    def list(self) -> list:
        from ..core import pq
        from ..research.vault import DOMAIN
        rows = []
        for aid, e in sorted(self.catalog.items()):
            tx = e["tx"]
            if tx["owner"] != self.keys.owner or not pq.verify(tx["owner_pub"], [DOMAIN, "anchor", aid], tx["sig"]):
                continue
            rows.append({"anchor": aid, "k": tx["k"], "n": tx["n"], "bytes": tx["blob_len"],
                         "complete": bool(e["complete"]), "confirmed": len(e["confirmed"])})
        return rows

    def _fetch(self, aid, i):
        e = self.catalog[aid]
        try:
            h, frag = call(self._addr(e["holders"][i]), {"op": "get", "aid": aid, "idx": i})
        except OSError:
            return None, "unreachable"
        if h.get("ok") != 1:
            return None, "missing"
        tx = e["tx"]
        if len(frag) != tx["frag_len"] or merkle_root(frag) != tx["roots"][i]:
            return None, "corrupt"
        return frag, "ok"

    def status(self, aid: str) -> dict:
        tx = self.catalog[aid]["tx"]
        states = [self._fetch(aid, i)[1] for i in range(tx["n"])]
        ok = states.count("ok")
        level = "ok" if ok == tx["n"] else ("degraded" if ok >= tx["k"] else "unavailable")
        return {"anchor": aid, "fragments": states, "verified": ok, "needed": tx["k"], "level": level}

    def retrieve(self, aid: str) -> tuple[str, bytes]:
        from ..research.vault import open_document
        if aid not in self.catalog:
            raise VaultError("unbekannter Anker")
        tx = self.catalog[aid]["tx"]
        got, problems = {}, {}
        for i in range(tx["n"]):
            frag, why = self._fetch(aid, i)
            if frag is not None:
                got[i] = frag
                if len(got) == tx["k"]:
                    break
            else:
                problems[i] = why
        if len(got) < tx["k"]:
            raise VaultError(f"nur {len(got)} von {tx['k']} benötigten Fragmenten verifiziert erreichbar "
                             f"(Probleme: {dict(sorted(problems.items()))})")
        blob = S.rs_decode(got, tx["k"], tx["n"])[:tx["blob_len"]]
        return open_document(S.decrypt(blob, self.keys.kem_seed))

    def audit(self, aid: str, epoch: int, q: int = 4) -> list:
        tx = self.catalog[aid]["tx"]
        n_leaves = tx["frag_len"] // S.LEAF
        beacon = hashlib.sha3_256(encode(["vault-lab-audit", aid, epoch])).hexdigest()
        out = []
        for i, hid in enumerate(self.catalog[aid]["holders"]):
            idx = S.challenge(beacon, aid, epoch, i, n_leaves, q)
            try:
                h, body = call(self._addr(hid), {"op": "prove", "aid": aid, "idx": i, "leaves": idx})
            except OSError:
                out.append(False)
                continue
            if h.get("ok") != 1:
                out.append(False)
                continue
            try:
                resp = [(bytes.fromhex(leaf), [None if p is None else bytes.fromhex(p) for p in path])
                        for leaf, path in decode(body)]
            except (TypeError, ValueError):
                out.append(False)
                continue
            out.append(S.verify_response(tx, i, idx, resp))
        return out


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="omunta-vault-holder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    hp = sub.add_parser("holder")
    hp.add_argument("--dir", required=True)
    hp.add_argument("--region", required=True)
    hp.add_argument("--port", type=int, default=0)
    hp.add_argument("--log")
    a = ap.parse_args(argv)
    logging.basicConfig(filename=a.log, level=logging.INFO, format="%(asctime)s %(message)s")
    srv = HolderServer(a.dir, a.region, a.port)
    print(f"READY {srv.server_address[1]}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
