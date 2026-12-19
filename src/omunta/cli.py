"""``omunta`` – command line for Omunta (nodes, genesis, guardians, network).

The wallet has its own command group (``omunta wallet``) and a separate local
web UI (``omunta-wallet``). Historical research tools are only available as
``omunta-research-*`` so they cannot be mistaken for the v0.19 node.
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

BANNER = "Omunta research private testnet – test units have no intended monetary value."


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


def _params(profile, round_seconds, args=None, seats=None):
    probers = getattr(args, "pocc_probers", None)
    if profile == P.UNIT_POCC_PROFILE:
        if any(getattr(args, name, None) is not None for name in P.V26_FIELDS):
            raise SystemExit("unit elections have no admission cohorts")
        if probers not in (None, 15):
            raise SystemExit("unit elections require 15 probers")
    if probers is not None and profile not in P.POCC_PROFILES:
        raise SystemExit("--pocc-probers requires a PoCC profile")
    if profile not in P.COOP_PROFILES and (getattr(args, "qualification_min_rounds", None) is not None
                                           or getattr(args, "qualification_min_tasks", None) is not None):
        raise SystemExit("qualification parameters require a cooperative profile")
    if profile in ("testnet", "v20-conservative"):
        return P.Params(profile=profile)
    if profile == "v20-experiment":
        return P.experiment(round_seconds)
    if profile == "v21-custody":
        return P.Params(profile=profile, round_seconds=round_seconds, max_clock_skew=1,
                        recycle_rounds=P.V20_RECYCLE_ROUNDS, reward_model=args.reward_model,
                        guardian_weight=args.guardian_weight, guardian_floor_percent=args.guardian_floor,
                        full_task_limit=args.full_task_limit)
    if profile in P.COOP_PROFILES:
        extra = {}
        if probers is not None:
            extra["pocc_probers"] = probers
        if getattr(args, "qualification_min_rounds", None) is not None:
            extra["qualification_min_rounds"] = args.qualification_min_rounds
        if getattr(args, "qualification_min_tasks", None) is not None:
            extra["qualification_min_tasks"] = args.qualification_min_tasks
        if profile in P.V25_PROFILES:
            for name in P.V25_FIELDS + ("lock_rounds",):
                value = getattr(args, name, None)
                if value is not None:
                    extra[name] = value
        if profile in P.V26_PROFILES:
            for name in P.V26_FIELDS:
                value = getattr(args, name, None)
                if value is not None:
                    extra[name] = value
        if profile in P.V24_PROFILES:
            for name in P.V24_FIELDS:
                value = getattr(args, name, None)
                if value is not None:
                    extra[name] = value
        tasks = args.full_task_limit
        share = None
        if profile in P.V24_PROFILES:
            share = getattr(args, "guardian_share", None)
            if seats is not None:
                # receipts of one round must fit the wire budget (genesis rule);
                # v24 genesis tools clamp the default instead of failing at 64 seats
                from .core.rewards import delivery_task_bound
                tasks = max(1, min(tasks, delivery_task_bound(seats)))
                if profile == P.AQ7_LIVE_PROFILE:
                    tasks = min(tasks, delivery_task_bound(140))
        return P.cooperative(round_seconds, weight=args.guardian_weight, floor=args.guardian_floor,
                             tasks=tasks, profile=profile, share=share, **extra)
    if profile == "v20-weighted-experiment":
        return P.weighted_experiment(round_seconds, model=args.reward_model, weight=args.guardian_weight,
                                     floor=args.guardian_floor, tasks=args.full_task_limit)
    return P.accelerated(round_seconds=round_seconds)


def _reward_roster(args):
    if args.full_reward_roster is None:
        return None
    with open(args.full_reward_roster, "rb") as f:
        return decode(f.read())


def _reward_options(parser):
    parser.add_argument("--pocc-probers", type=int, choices=range(1, 16, 2),
                        help="PoCC genesis: assigned seats per uplink group (15 for unit elections, otherwise default 3)")
    parser.add_argument("--reward-model", choices=P.MODELS, default="weighted")
    parser.add_argument("--guardian-weight", choices=P.WEIGHTS, type=int, default=20)
    parser.add_argument("--guardian-floor", type=int, default=40, help="percentage in weighted experimental genesis")
    parser.add_argument("--guardian-share", type=int, help="v24: fixed guardian share of each emission round in percent (default 60)")
    parser.add_argument("--full-task-limit", type=int, default=4)
    parser.add_argument("--qualification-min-rounds", type=int, help="override cooperative research qualification age")
    parser.add_argument("--qualification-min-tasks", type=int, help="override cooperative research task minimum")
    for name in ("service_pool_max", "service_queue_max", "service_admit_interval", "service_inactivity",
                 "service_registration_window", "transitional_reward_percent"):
        parser.add_argument("--" + name.replace("_", "-"), dest=name, type=int,
                            help="v24 open service / term parameter (genesis-pinned)")
    for name in P.V25_FIELDS + ("lock_rounds",):
        parser.add_argument("--" + name.replace("_", "-"), dest=name, type=int,
                            help="v25-secure reserve obligation parameter (genesis-pinned; lock_rounds only "
                                 "shorter in an accelerated lab)")
    for name in P.V26_FIELDS:
        parser.add_argument("--" + name.replace("_", "-"), dest=name, type=int,
                            help="v26-decentralized cohort parameter (genesis-pinned)")
    parser.add_argument("--full-reward-roster", help="JSON file of explicitly approved public service and payout keys")


def cmd_assemble(a):
    decls = [decode(open(f, "rb").read().strip()) for f in a.declarations]
    g = G.assemble(a.network, _params(a.profile, a.round_seconds, a, seats=len(decls)), a.start or int(time.time()) + 60, decls,
                   a.nonce or os.urandom(32).hex(), full_rewards=_reward_roster(a))
    with open(a.output, "wb") as f:
        G.write_file(g, f)
    _out({"genesis": a.output, "fingerprint": G.fingerprint(g),
          "next": "Every operator runs `omunta genesis verify` and compares this fingerprint out-of-band."})


def cmd_verify(a):
    with open(a.genesis, "rb") as f:
        g = G.read_file(f)
    parsed = G.validate(g)
    geo = parsed["geometry"]
    _out({"fingerprint": parsed["chain"], "network": g["network"], "profile": g["params"]["profile"],
          "start_unix": g["start_unix"], "seats": geo.n, "regions": [r["name"] for r in g["geometry"]],
          "operators": [{"seat": d["seat"], "label": d["label"], "guardian_key_id": pq.key_id(d["guardian_key"]),
                         "endpoint": d["endpoint"]} for d in g["operators"]],
          "quorum": geo.analysis(), "premine": 0, "founder_allocation": 0,
          "warning": None if not parsed["params"].accelerated else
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
    profile = a.profile or ("accelerated-test" if a.accelerated else "testnet")
    params = _params(profile, a.round_seconds, a, seats=sum(sizes))
    roster = _reward_roster(a)
    if profile in ("v21-custody",) + P.COOP_PROFILES and roster is None:
        roster = []
        for j in range(a.full_nodes):
            root = os.path.join(a.dir, f"full{j}", "keys")
            roster.append({kind + "_key": K.write_key(os.path.join(root, kind + ".key"), kind, pq.new_seed())
                           for kind in ("service", "payout")})
    g = devnet.make_genesis(ops, network=a.network, params=params, start_unix=int(time.time()) + a.delay,
                           full_rewards=roster)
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
            G.write_file(g, f)
        container = bool(a.host_pattern)
        listen_port = ep["port"] if ep else (a.p2p_base + i if not container else a.p2p_base)
        boot = [] if ep else [f"{x[2]['host']}:{x[2]['port']}" for x in nodes if x[2]][:4]
        toml = f'''# OMT v0.19 devnet node "{name}" – INSECURE locally generated test keys
[node]
data_dir = "{'/var/lib/omunta' if container else os.path.abspath(d)}"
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


def cmd_payout_status(a):
    _out(_admin(a.data_dir, "payout_status"))


def cmd_sign_single(a):
    from .node.payout import sign_single
    if a.confirm_chain != a.chain:
        raise SystemExit("confirm the exact genesis fingerprint before signing")
    seed = K.read_key(os.path.join(a.keys, "payout.key"), "payout")
    _out(sign_single(a.chain, a.operator, a.to, a.nonce, a.amount, seed))


def cmd_payout_policy(a):
    from .node.payout import sign_policy
    if a.confirm_chain != a.chain:
        raise SystemExit("confirm the exact genesis fingerprint before authorizing a destination")
    seed = K.read_key(os.path.join(a.keys, "payout.key"), "payout")
    _out(sign_policy(a.chain, a.operator, a.to, a.nonce, seed))


def cmd_install_payout_policy(a):
    with open(a.policy, "rb") as f:
        policy = decode(f.read())
    response = _admin(a.data_dir, "payout_policy", policy=policy)
    if "error" in response:
        raise SystemExit(response["error"])
    _out(response)


def cmd_rewards_status(a):
    _out(_api(a.api, "/v1/rewards"))


def cmd_submit_delivery(a):
    with open(a.delivery, "rb") as f:
        submission = decode(f.read())
    _out(_api(a.api, "/v1/submit", {"t": "full_delivery", "delivery": submission}))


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
    op = a.operator or pq.key_id(K.public_of(os.path.join(a.keys, "guardian.key"), "guardian"))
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


def cmd_ocgp_application(a):
    from .ocgp import messages as OM
    from .core.codec import hexstr, integer
    if not hexstr(a.chain, 32) or not hexstr(a.head, 32) or not integer(a.epoch) or not integer(a.expires, 1):
        raise SystemExit("use a verified chain, certified head, election and expiry round")
    if a.chain != a.confirm_chain:
        raise SystemExit("chain confirmation mismatch")
    if not a.label.isascii() or len(a.label) > 64:
        raise SystemExit("use an ASCII pseudonym of at most 64 characters")
    seeds = {kind: K.read_key(os.path.join(a.keys, kind + ".key"), kind)
             for kind in ("guardian", "payout", "p2p")}
    service = None
    if getattr(a, "service_keys", None):
        service_seed = _service_seeds(a.service_keys)["service"]
        service = pq.key_id(pq.public_key(service_seed))
    body = {"credential": None, "region": a.region, "keys": {k: pq.public_key(v) for k, v in seeds.items()},
            "endpoint": None, "label": a.label, "registry_head": a.head, "epoch": a.epoch,
            "expires": a.expires, "service": service, "disclosure": None}
    message = OM.application(a.chain, body)
    sigs = {k: pq.sign(v, message) for k, v in seeds.items()}
    if service is not None:
        sigs["service"] = pq.sign(service_seed, message)
    _out({"t": "change", "change": {"kind": "apply", "application": body, "sigs": sigs}})


def _service_seeds(directory):
    return {kind: K.read_key(os.path.join(directory, kind + ".key"), kind) for kind in ("service", "payout")}


def cmd_service_keygen(a):
    out = {}
    for kind in ("service", "payout"):
        path = os.path.join(a.dir, f"{kind}.key")
        out[kind] = K.public_of(path, kind) if os.path.exists(path) else K.write_key(path, kind, pq.new_seed())
    _out({"keys_dir": a.dir, "service_account": pq.key_id(out["service"]),
          "note": "No capital needed. Private keys stay here (0600). Use a separate directory for guardian keys."})


def service_registration(seeds, chain, step, head, expires, label, *, rejoin=False):
    from .ocgp import service as SV
    body = {"service_key": pq.public_key(seeds["service"]), "payout_key": pq.public_key(seeds["payout"]),
            "label": label, "step": step, "head": head, "expires": expires}
    if rejoin:
        del body["label"]
    msg = SV.rejoin_message(chain, body) if rejoin else SV.registration_message(chain, body)
    return {"t": "change", "change": {"kind": "service_rejoin" if rejoin else "service_register", "registration": body,
                                      "sigs": {k: pq.sign(v, msg) for k, v in seeds.items()}}}


def cmd_service_register(a):
    """Sign a registration against the node's current certified head and submit it."""
    if a.chain != a.confirm_chain:
        raise SystemExit("chain confirmation mismatch")
    st = _api(a.api, "/v1/status")
    if st.get("genesis_fingerprint", a.chain) != a.chain:
        raise SystemExit("node follows another chain")
    rounds = st["registry"]["rounds"]
    msg = service_registration(_service_seeds(a.keys), a.chain, st["step"], st["head"],
                               rounds + a.valid_rounds, a.label, rejoin=getattr(a, "rejoin", False))
    if a.offline:
        _out(msg)
        return
    _out(dict(_api(a.api, "/v1/submit", msg), service_account=pq.key_id(msg["change"]["registration"]["service_key"])))


def cmd_service_exit(a):
    from .ocgp import service as SV
    seeds = _service_seeds(a.keys)
    st = _api(a.api, "/v1/status")
    op = pq.key_id(pq.public_key(seeds["service"]))
    ch = {"kind": "service_exit", "op": op, "step": st["step"],
          "sig": pq.sign(seeds["service"], SV.exit_message(a.chain, op, st["step"]))}
    _out(_api(a.api, "/v1/submit", {"t": "change", "change": ch}))


def cmd_service_status(a):
    st = _api(a.api, "/v1/status")
    out = {"pool": st["registry"].get("service_pool")}
    if a.keys:
        op = pq.key_id(pq.public_key(_service_seeds(a.keys)["service"]))
        out["account"] = _api(a.api, "/v1/service/" + op)
    _out(out)


def cmd_ocgp_endorse(a):
    result = _admin(a.data_dir, "ocgp_endorse", chain=a.chain, target=a.application,
                    credential=a.credential, decision=a.decision, reason=a.reason)
    if "error" in result:
        raise SystemExit(result["error"])
    _out(result)


def cmd_ocgp_verify_checkpoint(a):
    from .core.codec import MAX_WIRE, Reject
    from .node.daemon import load_genesis
    from .ocgp.checkpoint import verify_checkpoint
    try:
        genesis = load_genesis(a.genesis, a.chain)
        with open(a.snapshot, "rb") as stream:
            raw = stream.read(MAX_WIRE + 1)
        if len(raw) > MAX_WIRE:
            raise Reject("snapshot exceeds offline command size limit")
        snapshot = decode(raw.strip())
        _out(verify_checkpoint(genesis, snapshot, pin=a.digest, now=int(time.time())))
    except (OSError, Reject, KeyError, TypeError, IndexError) as error:
        raise SystemExit(f"checkpoint refused: {error}") from None


def build_parser():
    ap = argparse.ArgumentParser(prog="omunta", description=BANNER)
    ap.add_argument("--version", action="version", version=f"omunta {__version__}")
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
    _reward_options(s)
    s.set_defaults(fn=cmd_assemble)
    v = gen.add_parser("verify", help="verify a genesis file and print its fingerprint")
    v.add_argument("genesis")
    v.set_defaults(fn=cmd_verify)

    dv = sub.add_parser("devnet", help="local development network (insecure test keys)").add_subparsers(dest="d", required=True)
    di = dv.add_parser("init")
    di.add_argument("--dir", required=True)
    di.add_argument("--sizes", default="4")
    di.add_argument("--network", default="omunta-devnet")
    mode = di.add_mutually_exclusive_group()
    mode.add_argument("--accelerated", action="store_true")
    mode.add_argument("--profile", choices=P.PROFILES)
    di.add_argument("--round-seconds", type=int, default=2)
    di.add_argument("--full-nodes", type=int, default=1)
    di.add_argument("--delay", type=int, default=5)
    di.add_argument("--p2p-base", type=int, default=19645)
    di.add_argument("--api-base", type=int, default=18645)
    di.add_argument("--host-pattern", help="e.g. '{seat}' for Docker service names")
    _reward_options(di)
    di.set_defaults(fn=cmd_devnet)

    nd = sub.add_parser("node", help="local node administration (admin socket)").add_subparsers(dest="n", required=True)
    for name, fn in (("status", cmd_node_status), ("peers", cmd_node_peers)):
        x = nd.add_parser(name)
        x.add_argument("--data-dir", required=True)
        x.set_defaults(fn=fn)

    from .ocgp import messages as OM
    from .pocc_cli import add_commands
    add_commands(sub)
    governance = sub.add_parser("ocgp", help="experimental cooperative admission").add_subparsers(required=True)
    app = governance.add_parser("sign-application", help="sign an application offline with existing keys")
    for option in ("keys", "chain", "confirm-chain", "head", "region", "label"):
        app.add_argument("--" + option, required=True)
    app.add_argument("--epoch", type=int, required=True)
    app.add_argument("--expires", type=int, required=True)
    app.add_argument("--service-keys", help="v24: directory with service.key of the certified service record")
    app.set_defaults(fn=cmd_ocgp_application)

    svc = sub.add_parser("service", help="v24 open Full Node service pool (no capital)").add_subparsers(required=True)
    x = svc.add_parser("keygen", help="create service and payout keys")
    x.add_argument("--dir", required=True)
    x.set_defaults(fn=cmd_service_keygen)
    x = svc.add_parser("register", help="sign a registration bound to the current certified head and submit it")
    for option in ("keys", "chain", "confirm-chain"):
        x.add_argument("--" + option, required=True)
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.add_argument("--label", default="Full Node")
    x.add_argument("--valid-rounds", type=int, default=100)
    x.add_argument("--offline", action="store_true", help="print the signed registration instead of submitting")
    x.add_argument("--rejoin", action="store_true", help="requeue an exited account using both original keys")
    x.set_defaults(fn=cmd_service_register)
    x = svc.add_parser("exit", help="leave the service pool (balances stay claimable)")
    for option in ("keys", "chain"):
        x.add_argument("--" + option, required=True)
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.set_defaults(fn=cmd_service_exit)
    x = svc.add_parser("status")
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.add_argument("--keys")
    x.set_defaults(fn=cmd_service_status)
    endorse = governance.add_parser("endorse", help="submit one current guardian's local recommendation")
    for option in ("data-dir", "chain", "application", "credential"):
        endorse.add_argument("--" + option, required=True)
    endorse.add_argument("--decision", choices=("accept", "reject"), required=True)
    endorse.add_argument("--reason", choices=tuple(OM.REASONS), required=True)
    endorse.set_defaults(fn=cmd_ocgp_endorse)
    verify = governance.add_parser("verify-checkpoint", help="verify a pinned OCGP snapshot offline")
    for option in ("genesis", "chain", "snapshot"):
        verify.add_argument("--" + option, required=True)
    verify.add_argument("--digest", required=True, help="independently obtained canonical Omunta snapshot hash")
    verify.set_defaults(fn=cmd_ocgp_verify_checkpoint)


    rewards = sub.add_parser("payout", help="local payout policy and claim history").add_subparsers(dest="action", required=True)
    x = rewards.add_parser("status")
    x.add_argument("--data-dir", required=True)
    x.set_defaults(fn=cmd_payout_status)
    x = rewards.add_parser("sign-claim", help="sign one payout offline")
    for arg in ("keys", "chain", "confirm-chain", "operator", "to", "amount"):
        x.add_argument("--" + arg, required=True)
    x.add_argument("--nonce", type=int, required=True)
    x.set_defaults(fn=cmd_sign_single)
    x = rewards.add_parser("sign-policy")
    for arg in ("keys", "chain", "confirm-chain", "operator", "to"):
        x.add_argument("--" + arg, required=True)
    x.add_argument("--nonce", type=int, required=True)
    x.set_defaults(fn=cmd_payout_policy)
    x = rewards.add_parser("install-policy")
    x.add_argument("--data-dir", required=True)
    x.add_argument("policy")
    x.set_defaults(fn=cmd_install_payout_policy)

    rewards = sub.add_parser("rewards", help="experimental delivery accounting").add_subparsers(dest="action", required=True)
    x = rewards.add_parser("status")
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.set_defaults(fn=cmd_rewards_status)
    x = rewards.add_parser("submit-delivery")
    x.add_argument("--api", default="http://127.0.0.1:8645")
    x.add_argument("delivery", help="signed experimental delivery envelope")
    x.set_defaults(fn=cmd_submit_delivery)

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
            x.add_argument("--to", required=True, help="wallet receiving address")
            x.add_argument("--operator", help="registered Full Node or rotated Guardian operator ID")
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
