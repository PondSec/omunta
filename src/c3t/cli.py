"""``c3t`` – command line for C³T Cash v0.19 (nodes, genesis, guardians, network).

The wallet has its own command group (``c3t wallet``) and a separate local
web UI (``c3t-wallet``). Historical research tools are only available as
``c3t-research-*`` so they cannot be mistaken for the v0.19 node.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import urllib.request

from . import __version__, devnet, keys as K
from .core import genesis as G, messages as M, params as P, pq
from .core.codec import decode, encode

BANNER = "C³T Cash v0.19 research private testnet – test units have no intended monetary value."


def _out(obj):
    print(json.dumps(obj, indent=2, sort_keys=True))


def _api(url, path, data=None):
    req = urllib.request.Request(url.rstrip("/") + path, data=None if data is None else json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def _admin(data_dir, cmd, **kw):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(15)
    s.connect(os.path.join(data_dir, "admin.sock"))
    s.sendall(json.dumps(dict(cmd=cmd, **kw)).encode() + b"\n")
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = s.recv(65536)
        if not chunk:
            break
        buf += chunk
    return json.loads(buf)


# ------------------------------------------------------------------ keygen
def cmd_keygen(a):
    out = {}
    for kind in ("guardian", "payout", "p2p"):
        path = os.path.join(a.dir, f"{kind}.key")
        if os.path.exists(path):
            out[kind] = K.public_of(path, kind)
        else:
            out[kind] = K.write_key(path, kind, pq.new_seed())
    _out({"keys_dir": a.dir, "public_keys": {k: pq.key_id(v) for k, v in out.items()},
          "note": "Private keys stay in this directory (0600). Share only declarations."})


def cmd_declare(a):
    g = K.read_key(os.path.join(a.keys, "guardian.key"), "guardian")
    p = K.read_key(os.path.join(a.keys, "payout.key"), "payout")
    n = K.read_key(os.path.join(a.keys, "p2p.key"), "p2p")
    ep = None
    if a.endpoint:
        h, _, port = a.endpoint.rpartition(":")
        ep = {"host": h, "port": int(port)}
    d = G.make_declaration(a.network, a.seat, a.region, a.label, g, p, n, a.tag or [], ep)
    sys.stdout.write(encode(d).decode() + "\n")


def _params(profile, round_seconds):
    if profile == "testnet":
        return P.Params()
    return P.accelerated(round_seconds=round_seconds)


def cmd_assemble(a):
    decls = [decode(open(f, "rb").read().strip()) for f in a.declarations]
    g = G.assemble(a.network, _params(a.profile, a.round_seconds), a.start or int(time.time()) + 60, decls,
                   a.nonce or os.urandom(32).hex())
    with open(a.output, "wb") as f:
        f.write(encode(g))
    _out({"genesis": a.output, "fingerprint": G.fingerprint(g),
          "next": "Every operator runs `c3t genesis verify` and compares this fingerprint out-of-band."})


def cmd_verify(a):
    g = decode(open(a.genesis, "rb").read().strip())
    parsed = G.validate(g)
    geo = parsed["geometry"]
    _out({"fingerprint": parsed["chain"], "network": g["network"], "profile": g["params"]["profile"],
          "start_unix": g["start_unix"], "seats": geo.n, "regions": [r["name"] for r in g["geometry"]],
          "operators": [{"seat": d["seat"], "label": d["label"], "guardian_key_id": pq.key_id(d["guardian_key"]),
                         "endpoint": d["endpoint"]} for d in g["operators"]],
          "quorum": geo.analysis(), "premine": 0, "founder_allocation": 0,
          "warning": None if g["params"]["profile"] == "testnet" else
          "ACCELERATED TEST PROFILE: shortened horizons, separate network"})


# ------------------------------------------------------------------ devnet
def cmd_devnet(a):
    """Create a local multi-node devnet: one directory per operator."""
    sizes = [int(x) for x in a.sizes.split(",")]
    os.makedirs(a.dir, mode=0o700, exist_ok=True)
    layout = devnet.layout(sizes)
    endpoints = {}
    for i, (region, seat) in enumerate(layout):
        host = a.host_pattern.format(seat=seat, i=i) if a.host_pattern else "127.0.0.1"
        port = a.p2p_base + (0 if a.host_pattern else i)
        endpoints[seat] = {"host": host, "port": port}
    ops = devnet.make_operators(sizes, endpoints=endpoints)
    params = _params("accelerated-test" if a.accelerated else "testnet", a.round_seconds)
    g = devnet.make_genesis(ops, network=a.network, params=params, start_unix=int(time.time()) + a.delay)
    fp = G.fingerprint(g)
    nodes = []
    for i, o in enumerate(ops):
        d = os.path.join(a.dir, o.seat)
        os.makedirs(os.path.join(d, "keys"), mode=0o700, exist_ok=True)
        K.write_key(os.path.join(d, "keys", "guardian.key"), "guardian", o.guardian_seed)
        K.write_key(os.path.join(d, "keys", "payout.key"), "payout", o.payout_seed)
        K.write_key(os.path.join(d, "keys", "p2p.key"), "p2p", o.p2p_seed)
        nodes.append((o.seat, d, endpoints[o.seat], i))
    for j in range(a.full_nodes):
        d = os.path.join(a.dir, f"full{j}")
        os.makedirs(os.path.join(d, "keys"), mode=0o700, exist_ok=True)
        nodes.append((f"full{j}", d, None, len(ops) + j))
    for name, d, ep, i in nodes:
        with open(os.path.join(d, "genesis.json"), "wb") as f:
            f.write(encode(g))
        container = bool(a.host_pattern)
        listen_port = ep["port"] if ep else (a.p2p_base + i if not container else a.p2p_base)
        boot = [] if ep else [f"{x[2]['host']}:{x[2]['port']}" for x in nodes if x[2]][:4]
        toml = f'''# C3T v0.19 devnet node "{name}" – INSECURE locally generated test keys
[node]
data_dir = "{'/var/lib/c3t' if container else os.path.abspath(d)}"
genesis = "genesis.json"
fingerprint = "{fp}"
name = "{name}"

[p2p]
listen_host = "{'0.0.0.0' if container else '127.0.0.1'}"
listen_port = {listen_port}
bootstrap = {json.dumps(boot)}
allow_private = true

[api]
listen_host = "{'0.0.0.0' if container else '127.0.0.1'}"
listen_port = {a.api_base if container else a.api_base + i}
'''
        with open(os.path.join(d, "node.toml"), "w") as f:
            f.write(toml)
    _out({"devnet": a.dir, "fingerprint": fp, "nodes": [n[0] for n in nodes], "profile": params.profile,
          "warning": "Development keys generated on one machine: NOT independent operators."})


# ------------------------------------------------------------------ status
def cmd_node_status(a):
    _out(_admin(a.data_dir, "status"))


def cmd_node_peers(a):
    _out(_admin(a.data_dir, "peers"))


def cmd_net_status(a):
    st = _api(a.api, "/v1/status")
    q = _api(a.api, "/v1/quorum")
    s = _api(a.api, "/v1/supply")
    _out({"network": st["network"], "fingerprint": st["genesis_fingerprint"], "profile": st["profile"],
          "role": st["role"], "step": st["step"], "rounds": st["registry"]["rounds"],
          "issued": P.fmt(s["issued"]), "conserved": s["conserved"], "halted": st["halted"],
          "peers_connected_to_this_node": st["peers_connected"],
          "quorum": {k: q[k] for k in ("seats", "flat_threshold", "regional_threshold",
                                        "combined_min_conflict_keys", "min_blocking_keys", "capacity")}})


# ----------------------------------------------------------------- guardian
def cmd_claim(a):
    payout = K.read_key(os.path.join(a.keys, "payout.key"), "payout")
    guardian_pub = K.public_of(os.path.join(a.keys, "guardian.key"), "guardian")
    op = pq.key_id(guardian_pub)
    g = _api(a.api, f"/v1/guardian/{op}")
    if g.get("error"):
        raise SystemExit(g["error"])
    st = _api(a.api, "/v1/status")
    chain = st["genesis_fingerprint"]
    amount = g["available"] if a.amount is None else P.parse_amount(a.amount)
    if amount <= 0:
        raise SystemExit("no available credit")
    from .wallet.address import parse
    outs = [{"owner": parse(a.to), "amount": amount}]
    nonce = g["claim_nonce"]
    claim = {"op": op, "nonce": nonce, "outputs": outs, "sig": pq.sign(payout, M.claim(chain, op, nonce, outs))}
    _out(_api(a.api, "/v1/submit", {"t": "claim", "claim": claim}) | {"amount": P.fmt(amount)})


def cmd_guardian_info(a):
    pub = K.public_of(os.path.join(a.keys, "guardian.key"), "guardian")
    _out(_api(a.api, f"/v1/guardian/{pq.key_id(pub)}"))


def cmd_retire(a):
    seed = K.read_key(os.path.join(a.keys, "guardian.key"), "guardian")
    op = pq.key_id(pq.public_key(seed))
    st = _api(a.api, "/v1/status")
    body = {"version": st["version"], "step": st["step"]}
    ch = {"kind": "retire", "op": op,
          "consent": pq.sign(seed, M.membership(st["genesis_fingerprint"], "retire", op, body))}
    _out(_api(a.api, "/v1/submit", {"t": "change", "change": ch}))


def cmd_apply(a):
    st = _api(a.api, "/v1/status")
    g = _api(a.api, "/v1/genesis")["genesis"]
    gk = K.read_key(os.path.join(a.keys, "guardian.key"), "guardian")
    pk = K.read_key(os.path.join(a.keys, "payout.key"), "payout")
    nk = K.read_key(os.path.join(a.keys, "p2p.key"), "p2p")
    ep = None
    if a.endpoint:
        h, _, port = a.endpoint.rpartition(":")
        ep = {"host": h, "port": int(port)}
    d = G.make_declaration(g["network"], a.seat, a.region, a.label, gk, pk, nk, a.tag or [], ep)
    _out(_api(a.api, "/v1/submit", {"t": "change", "change": {"kind": "nominate", "seat": a.seat, "application": d}}))


def build_parser():
    ap = argparse.ArgumentParser(prog="c3t", description=BANNER)
    ap.add_argument("--version", action="version", version=f"c3t {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    k = sub.add_parser("keygen", help="create guardian, payout and p2p keys locally")
    k.add_argument("--dir", required=True)
    k.set_defaults(fn=cmd_keygen)

    gen = sub.add_parser("genesis", help="genesis ceremony").add_subparsers(dest="g", required=True)
    d = gen.add_parser("declare", help="signed public declaration of your keys")
    for x in ("keys", "network", "seat", "region", "label"):
        d.add_argument("--" + x, required=True)
    d.add_argument("--endpoint")
    d.add_argument("--tag", action="append")
    d.set_defaults(fn=cmd_declare)
    s = gen.add_parser("assemble", help="assemble declarations into genesis.json")
    s.add_argument("--network", required=True)
    s.add_argument("--profile", choices=P.PROFILES, default="testnet")
    s.add_argument("--round-seconds", type=int, default=2)
    s.add_argument("--start", type=int)
    s.add_argument("--nonce")
    s.add_argument("-o", "--output", default="genesis.json")
    s.add_argument("declarations", nargs="+")
    s.set_defaults(fn=cmd_assemble)
    v = gen.add_parser("verify", help="verify a genesis file and print its fingerprint")
    v.add_argument("genesis")
    v.set_defaults(fn=cmd_verify)

    dv = sub.add_parser("devnet", help="local development network (insecure test keys)").add_subparsers(dest="d", required=True)
    di = dv.add_parser("init")
    di.add_argument("--dir", required=True)
    di.add_argument("--sizes", default="4")
    di.add_argument("--network", default="c3t-devnet")
    di.add_argument("--accelerated", action="store_true")
    di.add_argument("--round-seconds", type=int, default=2)
    di.add_argument("--full-nodes", type=int, default=1)
    di.add_argument("--delay", type=int, default=5)
    di.add_argument("--p2p-base", type=int, default=19645)
    di.add_argument("--api-base", type=int, default=18645)
    di.add_argument("--host-pattern", help="e.g. '{seat}' for Docker service names")
    di.set_defaults(fn=cmd_devnet)

    nd = sub.add_parser("node", help="local node administration (admin socket)").add_subparsers(dest="n", required=True)
    for name, fn in (("status", cmd_node_status), ("peers", cmd_node_peers)):
        x = nd.add_parser(name)
        x.add_argument("--data-dir", required=True)
        x.set_defaults(fn=fn)

    net = sub.add_parser("net", help="network status via a node API").add_subparsers(dest="x", required=True)
    x = net.add_parser("status")
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.set_defaults(fn=cmd_net_status)

    gd = sub.add_parser("guardian", help="guardian operations").add_subparsers(dest="gg", required=True)
    for name, fn in (("info", cmd_guardian_info), ("claim", cmd_claim), ("retire", cmd_retire), ("apply", cmd_apply)):
        x = gd.add_parser(name)
        x.add_argument("--keys", required=True)
        x.add_argument("--api", default="http://127.0.0.1:8645")
        if name == "claim":
            x.add_argument("--to", required=True, help="wallet address (ML-DSA public key)")
            x.add_argument("--amount")
        if name == "apply":
            for y in ("seat", "region", "label"):
                x.add_argument("--" + y, required=True)
            x.add_argument("--endpoint")
            x.add_argument("--tag", action="append")
        x.set_defaults(fn=fn)

    from .wallet import cli as wcli
    wcli.register(sub)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
