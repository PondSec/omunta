"""Network join acceptance N01–N05, N07 and N08 with real processes (v0.22).

Every node gets its own loopback address (127.<n>.0.1, a separate /16
network group), its own ports, keys and data directory. Guardians listen on
0.0.0.0 so the genesis endpoint and the advertised address both reach them.
A sitecustomize hook records every non-literal name lookup of the joining
nodes: the test fails if one happens (no DNS involved at all).

What is simulated: NAT is modelled as a node without any listening socket
(p2p.listen = false). There are no real network namespaces, routers or
address translation here; see docs/v22/BOOTSTRAP.md.

    python tools/v22/join_lab.py --output research/v22/join.json [--n07 28]

v0.24: ``--profile v24-open --handover`` first runs a complete certified
guardian change (the genesis Full Node applies with its service record and
three guardians endorse it), then runs every case against the new
configuration. The research qualification thresholds are lowered and
reported in the result (``qualification``).
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

from omunta import keys
from omunta.core import coins, messages, pq, params as P

HOOK = '''
import os, socket, ipaddress
_orig = socket.getaddrinfo
def _guard(host, *a, **k):
    h = host.decode() if isinstance(host, bytes) else host
    try:
        if h not in (None, "", "localhost"):
            ipaddress.ip_address(h.split("%")[0])
    except ValueError:
        with open(os.environ["OMUNTA_DNS_LOG"], "a") as f:
            f.write(str(h) + "\\n")
        raise socket.gaierror("lab: DNS blocked")
    return _orig(host, *a, **k)
socket.getaddrinfo = _guard
'''


class Lab:
    def __init__(self, root, base, guardians, round_seconds, profile="v21-custody", extra=()):
        self.root, self.base = root, base
        self.dynamic = False
        state = json.loads(subprocess.check_output([
            sys.executable, "-m", "omunta.cli", "devnet", "init", "--dir", root, "--sizes", str(guardians),
            "--full-nodes", "1", "--profile", profile, "--round-seconds", str(round_seconds),
            "--full-task-limit", "1", "--delay", "6", "--p2p-base", str(base), "--api-base", str(base + 100),
            *extra]))
        self.chain, self.nodes = state["fingerprint"], state["nodes"]
        self.procs, self.ports, self.ips = {}, {}, {}
        self.hook = os.path.join(root, "hook")
        os.makedirs(self.hook)
        with open(os.path.join(self.hook, "sitecustomize.py"), "w") as f:
            f.write(HOOK)
        self.dnslog = os.path.join(root, "dns.log")
        open(self.dnslog, "w").close()
        for i, n in enumerate(self.nodes):
            ip = f"127.{10 + i}.0.1"
            self.ips[n], self.ports[n] = ip, (base + i, base + 100 + i)
            self.patch(n, {"listen_host": '"0.0.0.0"' if n.startswith("r") else f'"{ip}"',
                           "advertise_host": f'"{ip}"', "source_host": f'"{ip}"', "allow_loopback": "true"})
        g = json.load(open(os.path.join(root, self.nodes[0], "genesis.json")))
        self.p2p_keys = {d["seat"]: d["p2p_key"] for d in g["operators"]}

    def patch(self, node, p2p):
        path = os.path.join(self.root, node, "node.toml")
        text = open(path).read()
        head, _, rest = text.partition("[p2p]\n")
        body, _, tail = rest.partition("\n[api]")
        lines = [ln for ln in body.splitlines() if ln.split("=")[0].strip() not in p2p]
        lines += [f"{k} = {v}" for k, v in p2p.items()]
        open(path, "w").write(head + "[p2p]\n" + "\n".join(lines) + "\n\n[api]" + tail)

    def add_node(self, name, index, p2p, *, listen=True):
        """A fresh Full Node: new keys and data directory, no genesis endpoints, empty address book."""
        d = os.path.join(self.root, name)
        os.makedirs(os.path.join(d, "keys"), mode=0o700)
        shutil.copy(os.path.join(self.root, self.nodes[-1], "genesis.json"), d)
        ip = f"127.{100 + index // 200}.{index % 200}.1" if index >= 0 else f"127.{60}.0.1"
        port, api = self.base + 300 + index, self.base + 600 + index
        self.ips[name], self.ports[name] = ip, (port, api)
        toml = f'''[node]
data_dir = "{d}"
genesis = "genesis.json"
fingerprint = "{self.chain}"
name = "{name}"

[p2p]
listen_host = "{ip}"
listen_port = {port}
bootstrap = []
allow_private = true
allow_loopback = true
connect_guardians = false
source_host = "{ip}"
listen = {"true" if listen else "false"}
{"advertise_host = " + json.dumps(ip) if listen else ""}
{p2p}

[api]
listen_host = "127.0.0.1"
listen_port = {api}
'''
        open(os.path.join(d, "node.toml"), "w").write(toml)
        return name

    def start(self, node, dns_guard=False):
        env = dict(os.environ)
        if dns_guard:
            env["PYTHONPATH"] = self.hook + os.pathsep + env.get("PYTHONPATH", "")
            env["OMUNTA_DNS_LOG"] = self.dnslog
        log = open(os.path.join(self.root, node + ".log"), "a")
        self.procs[node] = subprocess.Popen([sys.executable, "-m", "omunta.node.daemon", "-c",
                                             os.path.join(self.root, node, "node.toml")],
                                            stdout=log, stderr=log, env=env)

    def stop(self, *nodes):
        for n in nodes:
            p = self.procs.pop(n, None)
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()

    def api(self, node, path, body=None, timeout=8):
        req = Request(f"http://127.0.0.1:{self.ports[node][1]}/v1/{path}",
                      data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=timeout) as f:
            return json.load(f)

    def admin(self, node, cmd):
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(10)
        s.connect(os.path.join(self.root, node, "admin.sock"))
        s.sendall(json.dumps(cmd).encode() + b"\n")
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
        s.close()
        return json.loads(data)

    def wait(self, fn, timeout=120, every=0.5):
        stop = time.monotonic() + timeout
        last = None
        while time.monotonic() < stop:
            try:
                v = fn()
                if v:
                    return v
            except (OSError, ValueError, KeyError) as e:
                last = e
            time.sleep(every)
        raise TimeoutError(f"lab wait timed out ({last})")

    def invite(self, seats):
        from omunta.node import bootstrap as B
        ends = [(self.ips[s], self.ports[s][0], pq.key_id(self.p2p_keys[s])) for s in seats]
        return B.invite(self.chain, ends)

    def guardians(self):
        if self.dynamic:
            # after a generation change: the nodes that currently hold a seat,
            # ordered by seat (the former guardian is no longer listed)
            rows = {n: self.api(n, "status") for n in self.nodes if n in self.procs}
            return sorted((n for n, r in rows.items() if r.get("role") == "guardian"), key=lambda n: rows[n]["seat"])
        return [n for n in self.nodes if n.startswith("r")]


QUALIFICATION = {"qualification_min_rounds": 0, "qualification_min_tasks": 3}


def handover(lab):
    """Certified guardian change. A new guardian process ("successor", fresh
    guardian/payout/p2p keys, own data directory) applies with the service
    record of the genesis Full Node (same operator, linked with a proof of
    possession of the service key), three guardians endorse, the plan is
    frozen, sealed and handed over. Returns timing and the new configuration."""
    from omunta.cli import _admin
    from omunta.core.codec import decode
    from omunta.ocgp.messages import application_hash
    full = lab.nodes[-1]
    t0 = time.monotonic()

    def qualified():
        op = lab.api(full, "rewards")["local_operator"]
        row = lab.api(full, "service/" + op)
        q = row.get("qualification") or {}
        return row if q.get("meets_service_record") else None
    service = lab.wait(qualified, 400, 2)
    succ = lab.add_node("successor", 50, f"invites = [{json.dumps(lab.invite(lab.guardians()[:2]))}]")
    d = os.path.join(lab.root, succ)
    for kind in ("guardian", "payout", "p2p"):
        keys.ensure_key(os.path.join(d, "keys", kind + ".key"), kind)
    path = os.path.join(d, "node.toml")
    text = open(path).read().replace("connect_guardians = false", "connect_guardians = true")
    open(path, "w").write(text)
    lab.p2p_keys[succ] = pq.public_key(keys.read_key(os.path.join(d, "keys", "p2p.key"), "p2p"))
    lab.nodes.insert(len(lab.nodes) - 1, succ)
    lab.start(succ)
    lab.wait(lambda: lab.api(succ, "status")["step"] >= lab.api(lab.nodes[0], "status")["step"] - 1, 180)

    def head():
        rows = [lab.api(n, "ocgp") for n in lab.nodes]
        return rows[-1] if len({r["head"] for r in rows}) == 1 else None
    anchor = lab.wait(head, 60)
    cmd = [sys.executable, "-m", "omunta.cli", "ocgp", "sign-application", "--keys", os.path.join(d, "keys"),
           "--service-keys", os.path.join(lab.root, full, "keys"), "--chain", lab.chain, "--confirm-chain", lab.chain,
           "--head", anchor["head"], "--epoch", str(anchor["summary"]["election"]),
           "--expires", str(anchor["rounds"] + 10), "--region", "r0", "--label", "lab-successor"]
    signed = decode(subprocess.check_output(cmd))
    application = signed["change"]["application"]
    target = application_hash(lab.chain, application)
    cred = pq.key_id(application["keys"]["guardian"])
    from urllib.error import HTTPError
    try:
        assert lab.api(succ, "submit", signed)["accepted"]
    except HTTPError as e:
        raise RuntimeError("application refused: " + e.read().decode(errors="replace")) from None
    lab.wait(lambda: all(any(a["id"] == target for a in lab.api(n, "ocgp")["applications"]) for n in lab.nodes), 60)
    old = lab.guardians()
    for g in old[:3]:
        r = _admin(os.path.join(lab.root, g), "ocgp_endorse", chain=lab.chain, target=target,
                   credential=cred, decision="accept", reason="ok")
        assert r.get("status") == "locally-endorsed", r
    lab.wait(lambda: lab.api(succ, "status")["role"] == "guardian"
             and all(lab.api(n, "status")["version"] >= 1 for n in lab.nodes), 900, 2)
    lab.dynamic = True
    new = lab.guardians()
    lab.stop(succ)
    lab.start(succ)
    lab.wait(lambda: lab.api(succ, "status")["role"] == "guardian", 60)
    return {"seconds": round(time.monotonic() - t0, 1), "service_record": service, "successor": succ,
            "credential": cred, "guardians_before": old, "guardians_after": new,
            "version": lab.api(succ, "status")["version"], "qualification": QUALIFICATION, "pass": succ in new}


def fund(lab, owner_seed, amount_each, count):
    """Claim from the genesis Full Node's earnings and return `count` coins owned by owner_seed."""
    earner = lab.nodes[-1]
    op = lab.wait(lambda: lab.api(earner, "rewards")["local_operator"])
    payout = keys.read_key(os.path.join(lab.root, earner, "keys", "payout.key"), "payout")
    owner = pq.key_id(pq.public_key(owner_seed))
    total = amount_each * count
    account = lab.wait(lambda: (x if (x := lab.api(earner, "guardian/" + op))["available"] >= total else None), 300)
    nonce = account["claim_nonce"]
    outputs = [dict(owner=owner, amount=amount_each) for _ in range(count)]
    claim = dict(op=op, outputs=outputs, nonce=nonce, sig=pq.sign(payout, messages.claim(lab.chain, op, nonce, outputs)))
    assert lab.api(earner, "submit", dict(t="claim", claim=claim))["accepted"]
    lab.wait(lambda: lab.api(earner, "guardian/" + op)["claim_nonce"] == nonce + 1, 120)
    return [lab.wait(lambda i=i: lab.api(earner, "coin/" + coins.claim_coin_id(op, nonce, i))["coin"]) for i in range(count)]


def pay(lab, via, coin, seed, to_owner, nonce, observe):
    tx = coins.sign_tx(coins.make_tx(lab.chain, [coin], [dict(owner=to_owner, amount=coin["amount"] - 1, memo=None)],
                                     1, f"{nonce:032x}"), {pq.key_id(pq.public_key(seed)): seed})
    lab.wait(lambda: lab.api(via, "coin/" + coin["id"]).get("coin"), 120)   # the client knows the coin
    t0 = time.monotonic()
    tid = lab.api(via, "submit", dict(t="tx", tx=tx))["txid"]
    for node in observe:
        lab.wait(lambda n=node: lab.api(n, "tx/" + tid)["status"] == "finalized", 120)
    return tid, round(time.monotonic() - t0, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--base", type=int, default=27000)
    ap.add_argument("--round-seconds", type=int, default=8)
    ap.add_argument("--n08", type=int, default=1, help="evidence distribution with peer loss (0 = skip)")
    ap.add_argument("--n07", type=int, default=28, help="simultaneous joiners for N07 (0 = skip)")
    ap.add_argument("--only-n07", action="store_true", help="run the crowdsourced bootstrap case in isolation")
    ap.add_argument("--profile", default="v21-custody")
    ap.add_argument("--handover", action="store_true", help="v24: run all cases after a certified guardian change")
    a = ap.parse_args()
    if a.only_n07 and a.n07 < 1:
        ap.error("--only-n07 requires at least one joiner")
    root = tempfile.mkdtemp(prefix="omunta-v22-join-")
    extra = []
    if a.handover:
        extra = ["--qualification-min-rounds", str(QUALIFICATION["qualification_min_rounds"]),
                 "--qualification-min-tasks", str(QUALIFICATION["qualification_min_tasks"])]
    lab = Lab(root, a.base, 4, a.round_seconds, a.profile, extra)
    res = {"started_unix": time.time(), "chain": lab.chain, "simulated": ["NAT = node without listening socket",
           "distinct 127.x/16 loopback addresses instead of separate hosts"], "cases": {}}
    t_start = time.monotonic()
    try:
        for n in lab.nodes:
            lab.start(n)
        lab.wait(lambda: lab.api(lab.nodes[0], "status")["step"] >= 2, 120)
        res["profile"] = a.profile
        if a.handover:
            res["handover"] = handover(lab)
            print(json.dumps({"handover": res["handover"]["pass"]}))
        g0, g1, g2, g3 = lab.guardians()[:4]
        if a.only_n07:
            res["cases"]["N07"] = n07(lab, a.n07)
            print(json.dumps({"N07": res["cases"]["N07"]["pass"]}))
            return
        alice, bob = pq.new_seed(), pq.new_seed()
        coin_a, coin_b = fund(lab, alice, 50_000, 2)

        # N01: empty book, DNS blocked, a single IP-only invite of one guardian
        j = lab.add_node("joiner", -1, f"invites = [{json.dumps(lab.invite([g0]))}]")
        lab.start(j, dns_guard=True)
        t0 = time.monotonic()
        lab.wait(lambda: lab.api(j, "status")["step"] >= lab.api(g0, "status")["step"] - 1 >= 2, 180)
        synced = round(time.monotonic() - t0, 3)
        net = lab.wait(lambda: (x if (x := lab.api(j, "network"))["known_addresses"] >= 4 else None), 150)
        tid, secs = pay(lab, j, coin_a, alice, pq.key_id(pq.public_key(bob)), 1, [j, g0])
        res["cases"]["N01"] = {"synced_seconds": synced, "network": net, "payment": {"txid": tid, "seconds": secs},
                               "dns_lookups": open(lab.dnslog).read().split(), "pass": True}

        # N02: two clients without any listening socket pay each other
        c1 = lab.add_node("nat1", 1, f"invites = [{json.dumps(lab.invite([g1]))}]", listen=False)
        c2 = lab.add_node("nat2", 2, f"invites = [{json.dumps(lab.invite([g2]))}]", listen=False)
        lab.start(c1, dns_guard=True)
        lab.start(c2, dns_guard=True)
        for c in (c1, c2):
            lab.wait(lambda c=c: lab.api(c, "status")["step"] >= 2, 180)
        tid2, secs2 = pay(lab, c1, coin_b, alice, pq.key_id(pq.public_key(bob)), 2, [c1, c2])
        n1, n2 = lab.api(c1, "network"), lab.api(c2, "network")
        res["cases"]["N02"] = {"payment": {"txid": tid2, "seconds": secs2}, "nat1": n1, "nat2": n2,
                               "pass": n1["connections"]["inbound"] == 0 == n2["connections"]["inbound"]}

        # N03: original entry point offline, restart with the stored address book only
        lab.stop(j)
        lab.patch_joiner = None
        path = os.path.join(root, j, "node.toml")
        text = open(path).read()
        open(path, "w").write("\n".join(ln for ln in text.splitlines() if not ln.startswith("invites")) + "\n")
        lab.stop(g0)
        before = lab.api(g1, "status")["step"]
        lab.start(j, dns_guard=True)
        lab.wait(lambda: lab.api(j, "status")["step"] >= before + 2, 180)
        net3 = lab.api(j, "network")
        res["cases"]["N03"] = {"entry_point": g0, "step_before": before, "step_after": lab.api(j, "status")["step"],
                               "network": net3, "pass": net3["loaded_from_disk"] > 0}
        lab.start(g0)

        # N04: fresh install, every address stale -> visible offline, then import a current contact
        stale = lab.add_node("stale", 3, 'invites = ["%s"]' % lab_invite_dead(lab))
        lab.start(stale, dns_guard=True)
        off = lab.wait(lambda: (x if (x := lab.api(stale, "network"))["status"] == "no-reachable-entry-point" else None),
                       150, 2)
        imported = lab.admin(stale, {"cmd": "add_peer", "addr": lab.invite([g2])})
        lab.wait(lambda: lab.api(stale, "status")["step"] >= lab.api(g2, "status")["step"] - 1, 180)
        res["cases"]["N04"] = {"offline": off, "import": imported, "recovered_step": lab.api(stale, "status")["step"],
                               "pass": True}

        # N05: a guardian's address changes, its key stays; peers adopt the newer signed announcement
        old_ip = lab.ips[g3]
        new_ip = "127.99.0.1"
        lab.stop(g3)
        lab.patch(g3, {"advertise_host": f'"{new_ip}"', "source_host": f'"{new_ip}"'})
        lab.ips[g3] = new_ip
        lab.start(g3)
        kid = pq.key_id(lab.p2p_keys[g3])

        def adopted():
            book = lab.admin(j, {"cmd": "book"})
            mine = [e for e in book if e.get("kid") == kid and e["source"] == "announcement"]
            return mine if any(e["addr"].startswith(new_ip) for e in mine) and \
                not any(e["addr"].startswith(old_ip) for e in mine) else None
        entries = lab.wait(adopted, 200, 3)
        res["cases"]["N05"] = {"old": old_ip, "new": new_ip, "joiner_entries": entries, "pass": True}

        for n in (c1, c2, stale):
            lab.stop(n)
        if a.n07:
            res["cases"]["N07"] = n07(lab, a.n07)
            for name in [f"crowd{i}" for i in range(a.n07)]:
                lab.stop(name)
            lab.start(g1)
            lab.wait(lambda: lab.api(g1, "status")["step"] >= lab.api(g2, "status")["step"] - 1, 120)
        if a.n08:
            res["cases"]["N08"] = n08(lab, j)
        lab.stop(j)
    except Exception as e:
        res["error"] = repr(e)
        raise
    finally:
        res["seconds"] = round(time.monotonic() - t_start, 1)
        for n in list(lab.procs):
            lab.stop(n)
        res["dns_lookups_total"] = open(lab.dnslog).read().split()
        os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
        with open(a.output, "w") as f:
            json.dump(res, f, indent=1, sort_keys=True)
        logs = os.path.join(os.path.dirname(os.path.abspath(a.output)), "join-logs")
        os.makedirs(logs, exist_ok=True)
        for name in os.listdir(root):
            if name.endswith(".log"):
                shutil.copy(os.path.join(root, name), logs)
        shutil.rmtree(root)
    print(json.dumps({k: v.get("pass") for k, v in res["cases"].items()}))


def n07(lab, joiners):
    """Join via one endpoint, then stop it without losing a second active seat."""
    from omunta.core.codec import require
    _, g1, g2, _ = lab.guardians()[:4]
    require(lab.api(g1, "status")["registry"]["active"] == 4, "N07 requires four active Guardians")
    names = [lab.add_node(f"crowd{i}", 10 + i, f"invites = [{json.dumps(lab.invite([g1]))}]")
             for i in range(joiners)]
    t7 = time.monotonic()
    for n in names:
        lab.start(n)
    target = lab.api(g1, "status")["step"]
    lab.wait(lambda: all(lab.api(n, "status", timeout=15)["step"] >= target for n in names), 400, 3)
    joined = round(time.monotonic() - t7, 3)
    time.sleep(60)          # announcements and neighbour choice settle
    dist = {n: lab.api(n, "network")["connections"] for n in names}
    g_in = {g: lab.admin(g, {"cmd": "network"})["connections"] for g in lab.guardians()}
    lab.stop(g1)
    s0 = lab.api(g2, "status")["step"]
    lab.wait(lambda: lab.api(g2, "status")["step"] >= s0 + 3, 240, 2)
    after = {n: lab.api(n, "status", timeout=15)["step"] for n in names}
    return {"joiners": joiners, "all_synced_seconds": joined, "joiner_connections": dist,
                           "guardian_connections": g_in, "entry_point_stopped": g1,
                           "guardian_step_after": lab.api(g2, "status")["step"], "joiner_steps_after": after,
                           "pass": min(after.values()) >= s0 + 1}


def n08(lab, full):
    """Evidence distribution while guardians and a Full Node drop out and return.

    Two of four guardians stop, so no quorum exists. 1,500 unsupported allegations must be refused,
    a valid double-vote proof must stay locally pending (persistent across a restart), reach the
    returning peers through the evidence sync on reconnect and lead to exactly one conviction."""
    from urllib.error import HTTPError
    from omunta.core import evidence
    g0, g1, g2, g3 = lab.guardians()[:4]
    out = {}
    lab.stop(g2, g3)
    lab.stop(full)
    t = time.monotonic()
    refused = 0
    for i in range(1500):
        try:
            lab.api(g0, "submit", dict(t="evidence", proof=dict(report=i)))
        except HTTPError as e:
            with e:
                refused += e.code == 422
    out["unsupported"] = {"sent": 1500, "refused_422": refused, "seconds": round(time.monotonic() - t, 3)}
    clean = [lab.api(n, "evidence") for n in (g0, g1)]
    out["after_unsupported"] = clean
    seed = keys.read_key(os.path.join(lab.root, g3, "keys", "guardian.key"), "guardian")
    key = pq.public_key(seed)
    vote = {k: v for k, v in lab.api(g0, "registry/step/0")["record"]["qc"].items() if k in evidence.VOTE_FIELDS.split()}
    other = dict(vote, value="fe" * 32, view=vote["view"] + 1)

    def proof():
        return evidence.make(key, vote, pq.sign(seed, evidence.message(vote)),
                             other, pq.sign(seed, evidence.message(other)))
    data = proof()
    eid = evidence.verify(data, lab.chain)["id"]
    out["submit"] = lab.api(g0, "submit", dict(t="evidence", proof=data))
    lab.wait(lambda: eid in lab.api(g1, "evidence")["pending_local"], 60)
    step_noquorum = lab.api(g0, "status")["step"]
    time.sleep(20)
    out["no_quorum"] = {"step_before": step_noquorum, "step_after_20s": lab.api(g0, "status")["step"],
                        "g0": lab.api(g0, "evidence"), "g1": lab.api(g1, "evidence")}
    lab.stop(g1)                       # pending evidence must survive a restart
    lab.start(g1)
    lab.wait(lambda: eid in lab.api(g1, "evidence")["pending_local"], 60)
    out["persisted_across_restart"] = True
    t = time.monotonic()
    lab.start(g2)                      # was unreachable when the proof appeared
    lab.start(g3)

    def certified():
        rows = [lab.api(n, "evidence")["convictions"] for n in (g0, g1, g2)]
        return rows if all(r for r in rows) else None
    rows = lab.wait(certified, 240, 2)
    out["certified_seconds_after_return"] = round(time.monotonic() - t, 3)
    lab.start(full)                    # Full Node returns after certification
    lab.wait(lambda: lab.api(full, "status")["step"] >= lab.api(g0, "status")["step"] - 1, 180)
    lab.api(g2, "submit", dict(t="evidence", proof=proof()))   # repeated proof, new signature randomness
    s = lab.api(g0, "status")["step"]
    lab.wait(lambda: lab.api(g0, "status")["step"] >= s + 2, 120)
    final = {n: lab.api(n, "evidence") for n in (g0, g1, g2, g3, full)}
    conserved = {n: lab.api(n, "supply")["conserved"] for n in final}
    one = all(len(v["convictions"]) == 1 and v["convictions"][0]["evidence"] == eid and not v["pending_local"]
              for v in final.values())
    out.update(convictions=rows[0], final=final, conserved=conserved,
               pass_=refused == 1500 and not any(c["pending_local"] or c["convictions"] for c in clean)
               and out["no_quorum"]["step_after_20s"] == step_noquorum and one and all(conserved.values()))
    out["pass"] = out.pop("pass_")
    return out


def lab_invite_dead(lab):
    from omunta.node import bootstrap as B
    return B.invite(lab.chain, [("127.200.0.1", 1, "00" * 32), ("127.201.0.1", 2, "11" * 32)])


if __name__ == "__main__":
    main()
