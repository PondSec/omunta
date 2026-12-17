"""v0.31 lab: encrypted 5+2 storage market (research model, not a node feature).

Flow
1. Client-side encryption. ML-KEM-768 encapsulates to the owner's own KEM key,
   HKDF-SHA3-256 derives a one-time file key, AES-256-GCM seals 64 KiB chunks.
   Nodes only ever see ciphertext.
2. 5+2 split. Systematic Reed-Solomon over GF(256) with a Cauchy parity
   matrix: any 5 of 7 fragments rebuild the ciphertext.
3. Anchor. The ledger receives one SHA3-256 Merkle root per fragment (not a
   flat hash: a flat hash would force the node to send the whole fragment for
   every check), the sizes, the duration and the fee. Nothing else.
4. Service. The 7 holders are drawn from a public beacon, never chosen by the
   client. Each epoch the beacon picks leaves per fragment; a node answers with
   leaves and Merkle paths. A passed check unlocks a share of the escrow, a
   fixed part of every fee is burned.

What this module also shows (``GenerationAttacker``): an uploader that pays
its own nodes can answer every check while storing only a few kilobytes,
because it can recompute any ciphertext leaf from its key and plaintext seed.
Storage payments therefore must never count as Sybil weight. See
docs/v31/SYBIL_UND_SPEICHER.md.
"""
from __future__ import annotations

import hashlib
import os
import struct

import numpy as np
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from ..core import pq
from ..core.codec import encode, require

DOMAIN = "OMUNTA/v0.31/storage"
K, N = 5, 7                      # data and total fragments
CHUNK = 65536                    # plaintext bytes per AES-GCM chunk
TAG = 16
LEAF = 4096                      # Merkle leaf size in fragment bytes
MAGIC = b"OMTSTOR1"
HEADER = len(MAGIC) + pq.KEM_CT + 16 + 8      # magic | kem ct | salt | plaintext length


# ---------------------------------------------------------------- GF(256)
def _gf_tables():
    exp = np.zeros(512, dtype=np.uint8)
    log = np.zeros(256, dtype=np.int32)
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    exp[255:510] = exp[0:255]
    mul = np.zeros((256, 256), dtype=np.uint8)
    for a in range(1, 256):
        mul[a, 1:] = exp[(log[a] + log[1:256]) % 255]
    return exp, log, mul


GF_EXP, GF_LOG, GF_MUL = _gf_tables()


def gf_inv(a: int) -> int:
    require(a != 0, "GF(256) inverse of zero")
    return int(GF_EXP[(255 - GF_LOG[a]) % 255])


def _cauchy(rows: int, cols: int) -> np.ndarray:
    # x_i = cols + i, y_j = j: all distinct, so every square submatrix is invertible.
    return np.array([[gf_inv((cols + i) ^ j) for j in range(cols)] for i in range(rows)], dtype=np.uint8)


def encode_matrix(k: int = K, n: int = N) -> np.ndarray:
    require(1 <= k < n <= 255 - k, "erasure code parameters")
    return np.vstack([np.eye(k, dtype=np.uint8), _cauchy(n - k, k)])


ENCODE = encode_matrix()     # 7 x 5 default


def _matmul(m: np.ndarray, rows: list) -> list:
    out = []
    for r in m:
        acc = np.zeros_like(rows[0])
        for c, src in zip(r, rows):
            if c:
                acc ^= GF_MUL[c][src]
        out.append(acc)
    return out


def _invert(m: np.ndarray) -> np.ndarray:
    n = len(m)
    a = [list(map(int, row)) + [int(i == j) for j in range(n)] for i, row in enumerate(m)]
    for col in range(n):
        piv = next(r for r in range(col, n) if a[r][col])
        a[col], a[piv] = a[piv], a[col]
        inv = gf_inv(a[col][col])
        a[col] = [int(GF_MUL[inv][v]) for v in a[col]]
        for r in range(n):
            if r != col and a[r][col]:
                f = a[r][col]
                a[r] = [v ^ int(GF_MUL[f][w]) for v, w in zip(a[r], a[col])]
    return np.array([row[n:] for row in a], dtype=np.uint8)


def rs_encode(data: bytes, k: int = K, n: int = N) -> list:
    """Split ``data`` (length multiple of k) into n equal fragments (default 5+2)."""
    require(len(data) % k == 0, "data length must be a multiple of k")
    size = len(data) // k
    rows = [np.frombuffer(data, dtype=np.uint8, count=size, offset=i * size) for i in range(k)]
    return [r.tobytes() for r in _matmul(encode_matrix(k, n), rows)]


def rs_decode(fragments: dict, k: int = K, n: int = N) -> bytes:
    """Rebuild the data from any k fragments {index: bytes}."""
    idx = sorted(fragments)[:k]
    require(len(idx) == k and all(0 <= i < n for i in idx), "need k of n fragments")
    rows = [np.frombuffer(fragments[i], dtype=np.uint8) for i in idx]
    return b"".join(r.tobytes() for r in _matmul(_invert(encode_matrix(k, n)[idx]), rows))


# ---------------------------------------------------------------- encryption
def _file_key(ss: bytes, salt: bytes) -> bytes:
    return HKDF(hashes.SHA3_256(), 32, salt, (DOMAIN + "/file-key").encode()).derive(ss)


def _chunk_aad(header: bytes, i: int, last: bool) -> bytes:
    return hashlib.sha3_256(header).digest() + struct.pack(">QB", i, last)


def _seal_chunks(key: bytes, header: bytes, plain_chunk, count: int, first: int = 0, last_index: int = -1):
    g = AESGCM(key)
    for i in range(first, count):
        yield g.encrypt(struct.pack(">4xQ", i), plain_chunk(i), _chunk_aad(header, i, i == last_index))


def n_chunks(length: int) -> int:
    return max(1, -(-length // CHUNK))


def encrypt(plaintext: bytes, owner_kem_pub: str, *, salt: bytes | None = None) -> bytes:
    ct, ss = pq.kem_encapsulate(owner_kem_pub)
    salt = salt or os.urandom(16)
    header = MAGIC + ct + salt + struct.pack(">Q", len(plaintext))
    key = _file_key(ss, salt)
    count = n_chunks(len(plaintext))
    body = _seal_chunks(key, header, lambda i: plaintext[i * CHUNK:(i + 1) * CHUNK], count, last_index=count - 1)
    return header + b"".join(body)


def decrypt(blob: bytes, owner_kem_seed: bytes) -> bytes:
    require(blob[:len(MAGIC)] == MAGIC and len(blob) >= HEADER, "not a storage blob")
    header = blob[:HEADER]
    ct = header[len(MAGIC):len(MAGIC) + pq.KEM_CT]
    salt = header[len(MAGIC) + pq.KEM_CT:-8]
    length = struct.unpack(">Q", header[-8:])[0]
    key = _file_key(pq.kem_decapsulate(owner_kem_seed, ct), salt)
    g, out, pos, count = AESGCM(key), [], HEADER, n_chunks(length)
    for i in range(count):
        size = min(CHUNK, length - i * CHUNK) if length else 0
        part = blob[pos:pos + size + TAG]
        out.append(g.decrypt(struct.pack(">4xQ", i), part, _chunk_aad(header, i, i == count - 1)))
        pos += size + TAG
    return b"".join(out)


# ---------------------------------------------------------------- Merkle
def _leaf_hash(b: bytes) -> bytes:
    return hashlib.sha3_256(b"\x00" + b).digest()


def _node_hash(a: bytes, b: bytes) -> bytes:
    return hashlib.sha3_256(b"\x01" + a + b).digest()


def merkle_levels(leaf_hashes: list) -> list:
    """Odd nodes are carried up unchanged; node (h, i) covers leaves [i*2^h, (i+1)*2^h)."""
    levels = [leaf_hashes]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        levels.append([_node_hash(cur[i], cur[i + 1]) if i + 1 < len(cur) else cur[i]
                       for i in range(0, len(cur), 2)])
    return levels


def merkle_path(levels: list, index: int) -> list:
    path = []
    for lvl in levels[:-1]:
        sib = index ^ 1
        path.append(lvl[sib] if sib < len(lvl) else None)
        index >>= 1
    return path


def merkle_verify(root: bytes, index: int, n_leaves: int, leaf: bytes, path: list) -> bool:
    h, width = _leaf_hash(leaf), n_leaves
    for sib in path:
        expect_sib = (index ^ 1) < width
        if expect_sib != (sib is not None):
            return False
        if sib is not None:
            h = _node_hash(h, sib) if index % 2 == 0 else _node_hash(sib, h)
        index >>= 1
        width = -(-width // 2)
    return width == 1 and h == root


def leaves(fragment: bytes) -> list:
    return [fragment[i:i + LEAF] for i in range(0, len(fragment), LEAF)]


# ---------------------------------------------------------------- client prepare + anchor
def pad_for_split(blob: bytes, k: int = K) -> bytes:
    unit = k * LEAF
    return blob + bytes(-len(blob) % unit)


def prepare(blob: bytes, k: int = K, n: int = N) -> dict:
    padded = pad_for_split(blob, k)
    frags = rs_encode(padded, k, n)
    levels = [merkle_levels([_leaf_hash(x) for x in leaves(f)]) for f in frags]
    return {"blob_len": len(blob), "frag_len": len(frags[0]), "fragments": frags, "levels": levels, "k": k, "n": n,
            "roots": [lv[-1][0] for lv in levels]}


def anchor(prep: dict, *, owner: str, duration_epochs: int, fee: int, burn_permille: int,
           repair_permille: int = 0, repair_fee: int = 0, retrieval_price: int = 0) -> dict:
    """The ledger transaction: n roots, sizes, duration, fee terms. No ciphertext, no key material.

    Optional terms (only written when used, so default anchors keep their bytes):
    repair_permille of the fee is held as a repair reserve, each repair pays
    repair_fee from it, retrieval_price is paid per verified fragment served."""
    require(0 < duration_epochs and 0 < fee and 0 <= burn_permille <= 1000, "anchor parameters")
    require(0 <= repair_permille < 1000 and repair_fee >= 0 and retrieval_price >= 0, "anchor payment terms")
    tx = {"t": "storage_anchor", "domain": DOMAIN, "owner": owner,
          "roots": [r.hex() for r in prep["roots"]], "blob_len": prep["blob_len"],
          "frag_len": prep["frag_len"], "leaf": LEAF, "k": prep.get("k", K), "n": prep.get("n", N),
          "duration": duration_epochs, "fee": fee, "burn_permille": burn_permille}
    if repair_permille or repair_fee or retrieval_price:
        tx.update({"repair_permille": repair_permille, "repair_fee": repair_fee, "retrieval_price": retrieval_price})
    tx["id"] = hashlib.sha3_256(encode(tx)).hexdigest()
    return tx


# ---------------------------------------------------------------- assignment, challenges, payment
def assign(beacon: str, anchor_id: str, candidates: dict, n: int = N) -> list:
    """candidates: {node_id: region}. One node per region, ranked by public beacon.

    The client cannot pick its own nodes. Regions are self-declared labels and
    are NOT verified here (no protocol rule can prove geography)."""
    ranked = sorted(candidates, key=lambda c: hashlib.sha3_256(encode([DOMAIN, "assign", beacon, anchor_id, c])).digest())
    chosen, regions = [], set()
    for c in ranked:
        if candidates[c] not in regions:
            chosen.append(c)
            regions.add(candidates[c])
        if len(chosen) == n:
            return chosen
    raise ValueError(f"fewer than {n} distinct regions")


def challenge(beacon: str, anchor_id: str, epoch: int, frag: int, n_leaves: int, q: int) -> list:
    seed = hashlib.shake_256(encode([DOMAIN, "challenge", beacon, anchor_id, epoch, frag])).digest(8 * q)
    return [int.from_bytes(seed[8 * i:8 * i + 8], "big") % n_leaves for i in range(q)]


def respond(fragment: bytes, levels: list, idx: list) -> list:
    return [(fragment[i * LEAF:(i + 1) * LEAF], merkle_path(levels, i)) for i in idx]


def verify_response(tx: dict, frag: int, idx: list, response: list) -> bool:
    root, n_leaves = bytes.fromhex(tx["roots"][frag]), tx["frag_len"] // LEAF
    return len(response) == len(idx) and all(
        len(leaf) == LEAF and merkle_verify(root, i, n_leaves, leaf, path)
        for i, (leaf, path) in zip(idx, response))


def repair_reserve(tx: dict) -> int:
    return tx["fee"] * tx.get("repair_permille", 0) // 1000


def epoch_payout(tx: dict) -> tuple[int, int]:
    """(payout per passed fragment check, burned per epoch). Integer units, remainder burned."""
    per_epoch = (tx["fee"] - repair_reserve(tx)) // tx["duration"]
    burned = per_epoch * tx["burn_permille"] // 1000
    n = tx["n"]
    return (per_epoch - burned) // n, per_epoch - (per_epoch - burned) // n * n


# ---------------------------------------------------------------- attack: answer checks without storage
class GenerationAttacker:
    """Self-dealing uploader: plaintext is SHAKE-256(seed), the file key is known.

    Keeps: header (KEM ciphertext, salt, length), file key, seed and the Merkle
    nodes at height ``keep_height`` and above. On a challenge it regenerates
    only the affected 2^keep_height-leaf subtree."""

    def __init__(self, owner_kem_pub: str, length: int, keep_height: int = 6, seed: bytes | None = None):
        self.seed = seed or os.urandom(32)
        ct, ss = pq.kem_encapsulate(owner_kem_pub)
        salt = os.urandom(16)
        self.header = MAGIC + ct + salt + struct.pack(">Q", length)
        self.key, self.length, self.h = _file_key(ss, salt), length, keep_height
        self.count = n_chunks(length)
        self.blob_len = HEADER + length + self.count * TAG
        self.frag_len = len(pad_for_split(bytes(self.blob_len))) // K   # arithmetic only
        self.n_leaves = self.frag_len // LEAF
        self.upper = None

    # --- deterministic blob bytes, computed only where needed
    def _plain(self, i: int) -> bytes:
        size = min(CHUNK, self.length - i * CHUNK)
        return hashlib.shake_256(self.seed + struct.pack(">Q", i)).digest(size)

    def blob(self) -> bytes:   # the honest full upload (what the attacker's client publishes)
        return self.header + b"".join(_seal_chunks(self.key, self.header, self._plain, self.count, last_index=self.count - 1))

    def _blob_range(self, a: int, b: int) -> bytes:
        out, total = bytearray(), self.blob_len
        if a < HEADER:
            out += self.header[a:min(b, HEADER)]
        stride = CHUNK + TAG
        first = max(0, (a - HEADER) // stride)
        g = AESGCM(self.key)
        i = first
        while i < self.count and HEADER + i * stride < b:
            start = HEADER + i * stride
            c = g.encrypt(struct.pack(">4xQ", i), self._plain(i), _chunk_aad(self.header, i, i == self.count - 1))
            lo, hi = max(a, start), min(b, start + len(c))
            if lo < hi:
                out += c[lo - start:hi - start]
            i += 1
        if b > total:
            out += bytes(b - max(a, total))
        return bytes(out)

    def _fragment_range(self, frag: int, a: int, b: int) -> bytes:
        rows = [np.frombuffer(self._blob_range(d * self.frag_len + a, d * self.frag_len + b), dtype=np.uint8)
                for d in range(K)]
        return _matmul(ENCODE[frag:frag + 1], rows)[0].tobytes()

    def _subtree(self, frag: int, s: int) -> list:
        span = 1 << self.h
        a, b = s * span * LEAF, min((s + 1) * span, self.n_leaves) * LEAF
        data = self._fragment_range(frag, a, b)
        return leaves(data)

    def precompute_upper(self) -> int:
        """One pass over the data to keep only nodes at height >= h. Returns kept bytes."""
        span = 1 << self.h
        n_sub = -(-self.n_leaves // span)
        self.upper = []
        for f in range(N):
            tops = [merkle_levels([_leaf_hash(x) for x in self._subtree(f, s)])[-1][0] for s in range(n_sub)]
            self.upper.append(merkle_levels(tops))
        return sum(len(lv) for up in self.upper for lv in up) * 32 + len(self.header) + 32 + 32

    def respond(self, frag: int, idx: list) -> list:
        out, span = [], 1 << self.h
        for i in idx:
            s = i // span
            sub_leaves = self._subtree(frag, s)
            low = merkle_levels([_leaf_hash(x) for x in sub_leaves])
            path = merkle_path(low, i - s * span)
            path += [None] * (self.h - len(path))          # short last subtree: carried-up levels
            out.append((sub_leaves[i - s * span], path + merkle_path(self.upper[frag], s)))
        return out
