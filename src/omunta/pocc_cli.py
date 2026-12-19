"""Offline PoCC operators. Only public envelopes leave the local machine."""

from . import keys
from .core import pq
from .core.codec import MAX_WIRE, decode, encode, hexstr, integer, require
from .core.params import POCC_PROFILES, UNIT_POCC_PROFILE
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
    if w["profile"] == UNIT_POCC_PROFILE:
        require(len(a.plot) == 1, "one plot per unit ticket")
        require(w["guardian_seat"] is None, "seated unit cannot replace ticket")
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


def probe(a, w):
    require(w["members"] and not w["group_reported"], "group not pending")
    group = w["ticket"]["group"]
    claims = load(a.claims)
    require(type(claims) is dict and sorted(claims) == w["members"] and
            all(integer(v) for v in claims.values()), "exact member claims required")
    members = [[c, claims[c]] for c in w["members"]]
    seats = w["probers"]
    require(1 <= len(seats) <= 15, "missing assigned seats")

    def message(rate):
        return po.probe_message(a.chain, w["epoch"], a.beacon, group, rate, members)

    if a.action == "report":
        require(integer(a.received_bytes) and integer(w["window_seconds"], 1, 3600), "invalid measurement")
        rate = len(seats) * (a.received_bytes * 8 // w["window_seconds"])
        require(integer(rate), "measurement too large")
        seed = keys.read_key(a.guardian_key, "guardian")
        require(seats.get(a.seat) == pq.public_key(seed), "key not assigned to seat")
        return [a.seat, rate, pq.sign(seed, message(rate))]

    require(len(seats) // 2 < len(a.report) <= len(seats), "need a majority of assigned reports")
    reports = {}
    for path in a.report:
        row = load(path)
        require(type(row) is list and len(row) == 3, "invalid report")
        seat, rate, sig = row
        require(seat in seats and seat not in reports, "unassigned or duplicate seat")
        require(integer(rate) and pq.verify(seats[seat], message(rate), sig), "invalid report signature")
        reports[seat] = row
    entry = dict(group=group, members=members, reports=[reports[s] for s in sorted(reports)])
    return {"t": "change", "change": dict(kind="pocc_epoch", epoch=w["epoch"], space=[], probes=[entry])}


def beacon_change(a, w):
    import os
    import secrets

    seat = a.seat
    e = a.epoch
    require(integer(e, 2), "invalid target epoch")
    if a.action == "commit":
        require(e == w["epoch"] + 2 and w["guardian_seat"] == seat and w["can_commit"],
                "ineligible seat or wrong commit epoch")
        key = keys.read_key(a.guardian_key, "guardian")
        require(pq.public_key(key) == w["guardian_key"], "wrong guardian key")
        secret = secrets.token_hex(32)
        # Persist before producing anything that could be submitted. Retry
        # with the same file reuses a single commitment, even after restart.
        try:
            fd = os.open(a.journal, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "wb") as f:
                f.write(encode(["pocc-secret", a.chain, seat, e, secret]))
                f.flush()
                os.fsync(f.fileno())
            directory = os.open(os.path.dirname(a.journal) or ".", os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    else:
        require(e == w["epoch"] + 1 and w["reveal_open"], "outside reveal window")
    keys._check_private(a.journal)
    record = load(a.journal)
    require(type(record) is list and len(record) == 5 and record[:4] == ["pocc-secret", a.chain, seat, e]
            and hexstr(record[4], 32), "wrong beacon journal")
    secret = record[4]
    commitment = po.commitment(a.chain, e, seat, secret)
    if a.action == "commit":
        sig = pq.sign(key, po.commit_message(a.chain, e, seat, commitment))
        return dict(kind="pocc_commit", epoch=e, seat=seat, commit=commitment, sig=sig)
    require(w["reveal_commitments"].get(seat) == commitment, "no matching commitment")
    return dict(kind="pocc_reveal", epoch=e, seat=seat, secret=secret)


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
    if a.action in ("commit", "reveal"):
        return {"t": "change", "change": beacon_change(a, w)}
    if a.action == "register":
        change = register(a, w)
    else:
        require(hexstr(a.beacon, 32) and a.beacon == w["beacon"], "wrong epoch beacon")
        if a.action in ("report", "combine"):
            return probe(a, w)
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
    for action in ("keygen", "plot", "register", "prove", "report", "combine", "commit", "reveal"):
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
        if action in ("commit", "reveal"):
            parser.add_argument("--epoch", type=int, required=True)
            parser.add_argument("--seat", required=True)
            parser.add_argument("--journal", required=True)
            if action == "commit":
                parser.add_argument("--guardian-key", required=True)
            continue
        if action in ("register", "prove"):
            parser.add_argument("--plot", action="append", required=True, metavar="INDEX=PATH")
        if action in ("report", "combine"):
            parser.add_argument("--claims", required=True)
        if action == "report":
            parser.add_argument("--seat", required=True)
            parser.add_argument("--guardian-key", required=True)
            parser.add_argument("--received-bytes", type=int, required=True,
                                help="verified group payload in the common window, excluding lead-in")
        if action == "combine":
            parser.add_argument("--report", required=True, action="append")
        if action == "register":
            parser.add_argument("--guardian-key", required=True)
            parser.add_argument("--group", required=True)
            parser.add_argument("--replace", action="store_true")
        else:
            parser.add_argument("--beacon", required=True)
