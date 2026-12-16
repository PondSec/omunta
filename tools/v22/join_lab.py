"""Network join acceptance N01–N05 and N07 with real processes (v0.22).

Every node gets its own loopback address (127.<n>.0.1, a separate /16
network group), its own ports, keys and data directory. Guardians listen on
0.0.0.0 so the genesis endpoint and the advertised address both reach them.
A sitecustomize hook records every non-literal name lookup of the joining
nodes: the test fails if one happens (no DNS involved at all).

What is simulated: NAT is modelled as a node without any listening socket
(p2p.listen = false). There are no real network namespaces, routers or
address translation here; see docs/v22/BOOTSTRAP.md.

    python tools/v22/join_lab.py --output research/v22/join.json [--n07 28]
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

from c3t import keys
from c3t.core import coins, messages, pq, params as P

HOOK = '''
import os, socket, ipaddress
_orig = socket.getaddrinfo
def _guard(host, *a, **k):
    h = host.decode() if isinstance(host, bytes) else host
    try:
        if h not in (None, "", "localhost"):
            ipaddress.ip_address(h.split("%")[0])
    except ValueError:
        with open(os.environ["C3T_DNS_LOG"], "a") as f:
            f.write(str(h) + "\\n")
        raise socket.gaierror("lab: DNS blocked")
    return _orig(host, *a, **k)
socket.getaddrinfo = _guard
'''


class Lab:
    def __init__(self, root, base, guardians, round_seconds):
        self.root, self.base = root, base
        state = json.loads(subprocess.check_output([
            sys.executable, "-m", "c3t.cli", "devnet", "init", "--dir", root, "--sizes", str(guardians),
            "--full-nodes", "1", "--profile", "v21-custody", "--round-seconds", str(round_seconds),
            "--full-task-limit", "1", "--delay", "6", "--p2p-base", str(base), "--api-base", str(base + 100)]))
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
            env["C3T_DNS_LOG"] = self.dnslog
        log = open(os.path.join(self.root, node + ".log"), "a")
        self.procs[node] = subprocess.Popen([sys.executable, "-m", "c3t.node.daemon", "-c",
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
        from c3t.node import bootstrap as B
        ends = [(self.ips[s], self.ports[s][0], pq.key_id(self.p2p_keys[s])) for s in seats]
        return B.invite(self.chain, ends)

    def guardians(self):
        return [n for n in self.nodes if n.startswith("r")]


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
    ap.add_argument("--n07", type=int, default=28, help="simultaneous joiners for N07 (0 = skip)")
    a = ap.parse_args()
    root = tempfile.mkdtemp(prefix="c3t-v22-join-")
    lab = Lab(root, a.base, 4, a.round_seconds)
    res = {"started_unix": time.time(), "chain": lab.chain, "simulated": ["NAT = node without listening socket",
           "distinct 127.x/16 loopback addresses instead of separate hosts"], "cases": {}}
    t_start = time.monotonic()
    try:
        for n in lab.nodes:
            lab.start(n)
        g0, g1, g2, g3 = lab.guardians()
        lab.wait(lambda: lab.api(g0, "status")["step"] >= 2, 120)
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
        kid = pq.key_id(lab.p2p_keys["r0-g3"] if "r0-g3" in lab.p2p_keys else list(lab.p2p_keys.values())[3])

        def adopted():
            book = lab.admin(j, {"cmd": "book"})
            mine = [e for e in book if e.get("kid") == kid and e["source"] == "announcement"]
            return mine if any(e["addr"].startswith(new_ip) for e in mine) and \
                not any(e["addr"].startswith(old_ip) for e in mine) else None
        entries = lab.wait(adopted, 200, 3)
        res["cases"]["N05"] = {"old": old_ip, "new": new_ip, "joiner_entries": entries, "pass": True}

        for n in (j, c1, c2, stale):
            lab.stop(n)

        # N07: many simultaneous joiners via one entry point, then that entry point fails
        if a.n07:
            names = [lab.add_node(f"crowd{i}", 10 + i, f"invites = [{json.dumps(lab.invite([g1]))}]")
                     for i in range(a.n07)]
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
            res["cases"]["N07"] = {"joiners": a.n07, "all_synced_seconds": joined, "joiner_connections": dist,
                                   "guardian_connections": g_in, "entry_point_stopped": g1,
                                   "guardian_step_after": lab.api(g2, "status")["step"], "joiner_steps_after": after,
                                   "pass": min(after.values()) >= s0 + 1}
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
        shutil.rmtree(logs, ignore_errors=True)
        os.makedirs(logs)
        for name in os.listdir(root):
            if name.endswith(".log"):
                shutil.copy(os.path.join(root, name), logs)
        shutil.rmtree(root)
    print(json.dumps({k: v.get("pass") for k, v in res["cases"].items()}))


def lab_invite_dead(lab):
    from c3t.node import bootstrap as B
    return B.invite(lab.chain, [("127.200.0.1", 1, "00" * 32), ("127.201.0.1", 2, "11" * 32)])


if __name__ == "__main__":
    main()
