#!/usr/bin/env python3
"""Omunta v0.31 vault lab CLI. Research only: the "network" is a local folder.

  vault_cli.py new                              print a new paper code (write it down)
  vault_cli.py split --t 3 --n 5                paper code from stdin -> n share slips
  vault_cli.py join                             share slips from stdin (one per line) -> paper code
  vault_cli.py net-init STATE [--nodes 40 --regions 20]
  vault_cli.py store STATE FILE [--k 8 --n 14 --epochs 365 --fee 511000]
  vault_cli.py list STATE                       documents of the owner
  vault_cli.py get STATE ANCHOR OUT
  vault_cli.py fail STATE NODE... / vault_cli.py epoch STATE [--count 3]
  vault_cli.py status STATE

Commands that need the owner read the paper code from the terminal (hidden)
or from the environment variable OMUNTA_VAULT_CODE. The code is never written to disk.
"""
import argparse
import getpass
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

from omunta.core.codec import Reject                        # noqa: E402
from omunta.research import vault as V                      # noqa: E402


def owner_keys():
    code = os.environ.get("OMUNTA_VAULT_CODE") or getpass.getpass("Papiercode: ")
    return V.Keys(V.from_paper_code(code))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Omunta v0.31 vault lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("new")
    sp = sub.add_parser("split"); sp.add_argument("--t", type=int, default=3); sp.add_argument("--n", type=int, default=5)
    sub.add_parser("join")
    sp = sub.add_parser("net-init"); sp.add_argument("state"); sp.add_argument("--nodes", type=int, default=40)
    sp.add_argument("--regions", type=int, default=20)
    sp = sub.add_parser("store"); sp.add_argument("state"); sp.add_argument("file")
    sp.add_argument("--k", type=int, default=8); sp.add_argument("--n", type=int, default=14)
    sp.add_argument("--epochs", type=int, default=365); sp.add_argument("--fee", type=int, default=511_000)
    sp = sub.add_parser("list"); sp.add_argument("state")
    sp = sub.add_parser("get"); sp.add_argument("state"); sp.add_argument("anchor"); sp.add_argument("out")
    sp = sub.add_parser("fail"); sp.add_argument("state"); sp.add_argument("nodes", nargs="+")
    sp = sub.add_parser("epoch"); sp.add_argument("state"); sp.add_argument("--count", type=int, default=1)
    sp = sub.add_parser("status"); sp.add_argument("state")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "new":
            print(V.paper_code(V.Keys.new().master))
        elif a.cmd == "split":
            for s in V.split_master(V.from_paper_code(sys.stdin.readline()), a.t, a.n):
                print(s)
        elif a.cmd == "join":
            print(V.paper_code(V.join_master([l.strip() for l in sys.stdin if l.strip()])))
        elif a.cmd == "net-init":
            require_new = not os.path.exists(os.path.join(a.state, "state.json"))
            if not require_new:
                raise Reject("state folder already holds a network")
            V.save_network(V.Network([V.Node(f"n{i}", f"r{i % a.regions}") for i in range(a.nodes)]), a.state)
            print(f"{a.nodes} nodes in {a.regions} regions")
        elif a.cmd == "store":
            keys, net = owner_keys(), V.load_network(a.state)
            with open(a.file, "rb") as fh:
                data = fh.read()
            aid = net.store(keys, os.path.basename(a.file), data, duration=a.epochs, fee=a.fee, k=a.k, n=a.n)
            V.save_network(net, a.state)
            print(aid)
        elif a.cmd == "list":
            keys, net = owner_keys(), V.load_network(a.state)
            for aid in net.my_anchors(keys):
                tx = net.ledger[aid]
                print(aid, f"{tx['k']}of{tx['n']}", tx["blob_len"], "bytes")
        elif a.cmd == "get":
            keys, net = owner_keys(), V.load_network(a.state)
            name, data = net.retrieve(keys, a.anchor)
            with open(a.out, "wb") as fh:
                fh.write(data)
            V.save_network(net, a.state)
            print(name, len(data), "bytes")
        elif a.cmd == "fail":
            net = V.load_network(a.state)
            for n in a.nodes:
                net.nodes[n].online = False
            V.save_network(net, a.state)
        elif a.cmd == "epoch":
            net = V.load_network(a.state)
            for _ in range(a.count):
                print(net.run_epoch())
            V.save_network(net, a.state)
        elif a.cmd == "status":
            net = V.load_network(a.state)
            for aid, h in net.holders.items():
                print(aid[:16], " ".join(f"{x}{'' if net.nodes[x].online else '(off)'}" for x in h))
            print("repairs:", len(net.log), "paid:", sum(net.paid.values()))
    except Reject as e:
        print("Fehler:", e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
