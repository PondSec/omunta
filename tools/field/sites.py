"""Private 7x4 testnet ceremony. Only declarations leave each site."""

import argparse, ipaddress, json, os, secrets
from pathlib import Path
from omunta import keys
from omunta.core import genesis as G, params, pq
from omunta.core.codec import encode, decode, require

NETWORK = "omunta-field-v1"
REGIONS = [f"r{i}" for i in range(7)]
KINDS = ["guardian", "payout", "p2p"]


def host(value):
    ip = ipaddress.IPv4Address(value)
    require(
        any(
            ip in ipaddress.ip_network(s)
            for s in ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
        ),
        "private overlay IPv4 required",
    )
    return str(ip)


def create(p, data):
    with p.open("xb") as f:
        f.write(data)


def init(root, r, ip):
    ip = host(ip)
    require(r in REGIONS, "region")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    entries = []
    for i in range(4):
        seat = f"{r}-g{i}"
        seeds = [pq.new_seed() for k in KINDS]
        for k, seed in zip(KINDS, seeds):
            keys.write_key(str(root / seat / "keys" / (k + ".key")), k, seed)
        entries.append(
            G.make_declaration(
                NETWORK, seat, r, seat, *seeds, [], {"host": ip, "port": 9645 + i}
            )
        )
    create(root / (r + ".public.json"), encode(entries))


def validate(rows):
    require(len(rows) == 28, "seat count")
    hosts = []
    for r in REGIONS:
        site = [x for x in rows if x["region"] == r]
        require(len(site) == 4, "region size")
        ip = host(site[0]["endpoint"]["host"])
        hosts.append(ip)
        for i, d in enumerate(sorted(site, key=lambda x: x["seat"])):
            G.check_declaration(d)
            require(
                d["network"] == NETWORK
                and d["seat"] == f"{r}-g{i}"
                and d["endpoint"] == {"host": ip, "port": 9645 + i},
                "seat mapping",
            )
    require(len(set(hosts)) == 7, "one overlay address per site")


def assemble(public, out, start):
    rows = []
    for r in REGIONS:
        a = decode((public / (r + ".public.json")).read_bytes())
        require(all(d["region"] == r for d in a), "region")
        rows.extend(a)
    validate(rows)
    g = G.assemble(
        NETWORK,
        params.accelerated(round_seconds=15),
        start,
        rows,
        secrets.token_hex(32),
    )
    create(out, encode(g))
    return G.fingerprint(g)


def install(root, r, genesis, pin, heal=False):
    raw = genesis.read_bytes()
    g = decode(raw)
    G.validate(g)
    require(
        g["network"] == NETWORK
        and g["params"] == params.accelerated(round_seconds=15).wire()
        and G.fingerprint(g) == pin,
        "genesis mismatch",
    )
    validate(g["operators"])
    require(r in REGIONS and root.is_dir(), "site")
    files = []
    for i in range(4):
        seat = f"{r}-g{i}"
        d = next(x for x in g["operators"] if x["seat"] == seat)
        folder = (root / seat).resolve()
        for k in KINDS:
            require(
                pq.public_key(keys.read_key(str(folder / "keys" / (k + ".key")), k))
                == d[k + "_key"],
                "local key mismatch",
            )
        ep = d["endpoint"]
        cfg = f"""[node]
name = "{seat}"
data_dir = {json.dumps(str(folder))}
genesis = "genesis.json"
fingerprint = "{pin}"

[p2p]
listen_host = "{ep['host']}"
listen_port = {ep['port']}
allow_private = true
connect_guardians = true

[api]
listen_host = "127.0.0.1"
listen_port = {8645+i}
"""
        if heal:
            # distributed checkpoints (heal/2): off unless the site operator opts in;
            # every site of the network must use the same interval and budget
            cfg += """
[heal]
enabled = true
interval = 4
budget = 0
"""
        files.extend(
            [(folder / "node.toml", cfg.encode()), (folder / "genesis.json", raw)]
        )
    require(all(not p.exists() for p, _ in files), "already installed")
    for p, data in files:
        create(p, data)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ["init", "install", "assemble"]:
        p = sub.add_parser(cmd)
        p.add_argument("folder", type=Path)
        if cmd != "assemble":
            p.add_argument("region", choices=REGIONS)
        if cmd == "init":
            p.add_argument("ip")
        else:
            p.add_argument("genesis", type=Path)
        if cmd == "install":
            p.add_argument("pin")
            p.add_argument("--heal", action="store_true", help="enable distributed checkpoints (heal/2)")
        if cmd == "assemble":
            p.add_argument("start_unix", type=int)
    a = parser.parse_args()
    if a.cmd == "init":
        init(a.folder, a.region, a.ip)
    if a.cmd == "assemble":
        print(assemble(a.folder, a.genesis, a.start_unix))
    if a.cmd == "install":
        install(a.folder, a.region, a.genesis, a.pin, heal=a.heal)
