"""Offline PoCC operators. Only public envelopes leave the local machine."""

from . import keys
from .core import pq
from .core.codec import MAX_WIRE, decode, encode, hexstr, integer, require
from .core.params import POCC_PROFILES
from .ocgp import pocc as po
from .v32.pocc_prover import Prover


def load(path):
    with open(path, "rb") as f:
        return decode(f.read(MAX_WIRE + 1))


def plots(paths, pub):
    by_index = {}
    for pair in paths:
        index, path = pair.split("=", 1)
        i = int(index)
        require(integer(i, 0, 1 << 20) and i not in by_index, "duplicate or invalid plot index")
        by_index[i] = path
    require(1 <= len(by_index) <= po.MAX_PLOTS, "plot count")
    return Prover(pub, by_index)


def register(a, w):
    require(w["ticket"] is None or a.replace, "ticket exists, --replace restarts probation")
    require(1 <= len(a.group) <= po.MAX_GROUP and a.group.isascii(), "invalid group")
    ticket = keys.read_key(a.ticket_key, "ticket")
    guardian = keys.read_key(a.guardian_key, "guardian")
    pub = pq.public_key(ticket)
    registered = plots(a.plot, pub).registration()
    require(all(k >= w["min_k"] for _, k in registered), "plot below genesis minimum")
    msg = po.ticket_message(a.chain, w["cred"], w["head"], pub, registered, a.group)
    return dict(kind="pocc_ticket", cred=w["cred"], ticket=pub, group=a.group, plots=registered,
                sigs={"guardian": pq.sign(guardian, msg), "ticket": pq.sign(ticket, msg)})


def prove(a, w):
    require(w["deadline_round"] is not None and w["round"] <= w["deadline_round"], "space window closed")
    t = w["ticket"]
    prover = plots(a.plot, t["pub"])
    require(all(i in w["pending"] and [i, k] in t["plots"] for i, k in prover.registration()),
            "plot not pending")
    require(integer(w["challenges"], 1, 64), "challenge count")
    entries = prover.space_entries(w["cred"], w["beacon"], w["epoch"], w["challenges"])
    require(all(len(row["proofs"]) >= w["min_proofs"] for row in entries), "insufficient proofs")
    return dict(kind="pocc_epoch", epoch=w["epoch"], space=entries, probes=[])


def execute(a):
    if a.action == "keygen":
        return {"ticket": keys.write_key(a.ticket_key, "ticket", pq.new_seed())}
    if a.action == "plot":
        from .v32.pocc_prover import create_plot
        pub = keys.public_of(a.ticket_key, "ticket")
        require(integer(a.index, 0, 1 << 20), "invalid index")
        path, _ = create_plot(a.directory, pub, a.index, a.k)
        require(Prover(pub, {a.index: path}).registration() == [[a.index, a.k]], "wrong plot size")
        return {"index": a.index, "path": path}
    w = load(a.work)
    require(hexstr(a.chain, 32) and a.chain == w["chain"] and w["profile"] in POCC_PROFILES,
            "wrong chain or profile")
    require(hexstr(a.cred, 32) and a.cred == w["cred"], "wrong credential")
    if a.action == "register":
        change = register(a, w)
    else:
        require(hexstr(a.beacon, 32) and a.beacon == w["beacon"], "wrong epoch beacon")
        change = prove(a, w)
    return {"t": "change", "change": change}


def run(a):
    try:
        print(encode(execute(a)).decode("ascii"))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        raise SystemExit(f"PoCC: {exc}") from exc


def add_commands(sub):
    actions = sub.add_parser("pocc", help="offline research operators").add_subparsers(
        required=True, dest="action")
    for action in ("keygen", "plot", "register", "prove"):
        parser = actions.add_parser(action)
        parser.set_defaults(fn=run)
        if action in ("keygen", "plot", "register"):
            parser.add_argument("--ticket-key", required=True)
        if action == "plot":
            parser.add_argument("--directory", required=True)
            parser.add_argument("--index", type=int, required=True)
            parser.add_argument("--k", type=int, choices=range(18, 33), required=True)
            continue
        if action == "keygen":
            continue
        for field in ("work", "chain", "cred"):
            parser.add_argument("--" + field, required=True)
        parser.add_argument("--plot", action="append", required=True, metavar="INDEX=PATH")
        if action == "register":
            parser.add_argument("--guardian-key", required=True)
            parser.add_argument("--group", required=True)
            parser.add_argument("--replace", action="store_true")
        else:
            parser.add_argument("--beacon", required=True)
