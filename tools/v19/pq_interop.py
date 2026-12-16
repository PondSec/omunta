#!/usr/bin/env python3
"""Cross-provider interoperability check for ML-DSA-65 and ML-KEM-768.

    python tools/v19/pq_interop.py emit  > vectors.json   # on provider A
    python tools/v19/pq_interop.py check < vectors.json   # on provider B

Keys are derived from fixed public test seeds (never use them for anything
else). ``emit`` signs messages and encapsulates to a fixed KEM key; ``check``
verifies the signatures, re-derives the public keys and decapsulates. Used in
CI between the system-libcrypto backend (Docker image, OpenSSL 3.5) and the
pyca/cryptography backend.
"""
import json
import sys

from omunta.core import pq

SEEDS = [bytes([i]) * 32 for i in (1, 2, 3)]
KEM_SEED = bytes(range(64))
MSGS = [{"m": "interop", "i": i} for i in range(3)]


def emit():
    out = {"provider": pq.info(), "dsa": [], "kem": []}
    for s, m in zip(SEEDS, MSGS):
        out["dsa"].append({"seed": s.hex(), "pub": pq.public_key(s), "msg": m, "sig": pq.sign(s, m)})
    kpub = pq.kem_public(KEM_SEED)
    ct, ss = pq.kem_encapsulate(kpub)
    out["kem"].append({"pub": kpub, "ct": ct if isinstance(ct, str) else ct.hex(),
                       "ss": ss if isinstance(ss, str) else ss.hex()})
    json.dump(out, sys.stdout)


def check():
    v = json.load(sys.stdin)
    ok = True
    for d in v["dsa"]:
        same_pub = pq.public_key(bytes.fromhex(d["seed"])) == d["pub"]
        good = pq.verify(d["pub"], d["msg"], d["sig"])
        bad = pq.verify(d["pub"], {"m": "tampered"}, d["sig"])
        ok &= same_pub and good and not bad
        print(f"ML-DSA-65 pub-match={same_pub} verify={good} tamper-rejected={not bad}")
    for k in v["kem"]:
        same_pub = pq.kem_public(KEM_SEED) == k["pub"]
        ss = pq.kem_decapsulate(KEM_SEED, bytes.fromhex(k["ct"]))
        ss = ss if isinstance(ss, str) else ss.hex()
        ok &= same_pub and ss == k["ss"]
        print(f"ML-KEM-768 pub-match={same_pub} shared-secret-match={ss == k['ss']}")
    print(f"emitter: {v['provider']['backend']} ({v['provider']['openssl']}) -> checker: {pq.info()['backend']} "
          f"({pq.info()['openssl']}): {'OK' if ok else 'FAIL'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    {"emit": emit, "check": check}[sys.argv[1]]()
