#!/usr/bin/env python3
"""30-step end-to-end acceptance run of a real multi-process devnet.

    python tools/v19/e2e_acceptance.py [--report research/v19/e2e-acceptance.md]

Starts 4 guardians and 1 full node as separate ``omuntad`` processes (TLS P2P on
loopback, accelerated-test profile), drives them only through the public
CLIs and HTTP APIs, injects crashes, an outage below the threshold, a double
spend and a real equivocation, and writes a pass/fail report. Every step
prints what it checked. Development keys only; everything lives in a
temporary directory that is deleted afterwards.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta import keys as K  # noqa: E402
from omunta.core import coins as C, evidence as EV, pq  # noqa: E402
from omunta.core.registry import REGISTRY  # noqa: E402
from omunta.wallet import address as ADDR  # noqa: E402

PY = sys.executable
ENV = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
GUARDIANS = ["r0-g0", "r0-g1", "r0-g2", "r0-g3"]


def free_base() -> int:
    for base in range(21000, 60000, 100):
        ok = True
        for off in range(10):
            s = socket.socket()
            try:
                s.bind(("127.0.0.1", base + off))
            except OSError:
                ok = False
            finally:
                s.close()
        if ok:
            return base
    raise RuntimeError("no free ports")


class Net:
    def __init__(self, tmp):
        self.tmp = tmp
        self.dir = os.path.join(tmp, "dn")
        base = free_base()
        self.p2p, self.api = base, base + 50
        self.procs: dict[str, subprocess.Popen] = {}
        self.fp = None

    def cli(self, *args, env=None, check=True, inp=None):
        r = subprocess.run([PY, "-m", "omunta.cli", *args], capture_output=True, text=True, env=env or ENV,
                           input=inp, timeout=120)
        if check and r.returncode:
            raise AssertionError(f"omunta {' '.join(args)} failed: {r.stderr.strip()[-400:]}")
        return r

    def init(self):
        out = json.loads(self.cli("devnet", "init", "--dir", self.dir, "--sizes", "4", "--accelerated",
                                  "--delay", "3", "--p2p-base", str(self.p2p), "--api-base", str(self.api)).stdout)
        self.fp = out["fingerprint"]
        self.names = out["nodes"]
        return out

    def url(self, name):
        return f"http://127.0.0.1:{self.api + self.names.index(name)}"

    def start(self, name):
        log = open(os.path.join(self.tmp, name + ".log"), "a")
        self.procs[name] = subprocess.Popen([PY, "-m", "omunta.node.daemon", "-c", os.path.join(self.dir, name, "node.toml")],
                                            stdout=log, stderr=subprocess.STDOUT, env=ENV)

    def kill(self, name, sig=signal.SIGKILL):
        p = self.procs.pop(name)
        p.send_signal(sig)
        p.wait(20)

    def stop_all(self):
        for n in list(self.procs):
            self.kill(n, signal.SIGTERM)

    def get(self, name, path, timeout=10):
        with urllib.request.urlopen(self.url(name) + path, timeout=timeout) as r:
            return json.loads(r.read())

    def post(self, name, path, data):
        req = urllib.request.Request(self.url(name) + path, data=json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def status(self, name):
        return self.get(name, "/v1/status")

    def wait(self, pred, timeout=60, every=0.5, what="condition"):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            try:
                if pred():
                    return
            except Exception as e:   # node restarting etc.
                last = e
            time.sleep(every)
        raise AssertionError(f"timeout waiting for {what}" + (f" (last error: {last})" if last else ""))

    def step(self, name="full0"):
        return self.status(name)["step"]


class Wallet:
    def __init__(self, net, name):
        self.net, self.path = net, os.path.join(net.tmp, name + ".json")
        pp = os.path.join(net.tmp, name + ".pass")
        with open(pp, "w") as f:
            f.write("e2e-passphrase-" + name)
        os.chmod(pp, 0o600)
        self.env = dict(ENV, OMUNTA_WALLET_PASSPHRASE_FILE=pp, OMUNTA_GENESIS_FINGERPRINT=net.fp)

    def run(self, *args, check=True):
        return self.net.cli("wallet", args[0], "--wallet", self.path, "--api", self.net.url("full0"), *args[1:],
                            env=self.env, check=check)

    def address(self):
        return json.loads(self.run("address").stdout)[0]["address"]

    def balance(self):
        out = self.run("balance").stdout
        m = re.search(r"spendable \(verified\):\s+([0-9.]+) OMT in (\d+) coins", out)
        state = re.search(r"sync state:\s+(\S+)", out).group(1)
        return int(m.group(1).replace(".", "")), int(m.group(2)), state


RESULTS = []


def check(n, title):
    def deco(fn):
        def run(ctx):
            t0 = time.time()
            try:
                detail = fn(ctx) or ""
                RESULTS.append((n, title, "PASS", detail, time.time() - t0))
                print(f"[{n:02d}] PASS  {title}  {detail}", flush=True)
                return True
            except Exception as e:
                RESULTS.append((n, title, "FAIL", f"{type(e).__name__}: {e}", time.time() - t0))
                print(f"[{n:02d}] FAIL  {title}  {type(e).__name__}: {e}", flush=True)
                if os.environ.get("E2E_TRACE"):
                    traceback.print_exc()
                return False
        run.n = n
        return run
    return deco


# ----------------------------------------------------------------- steps
@check(1, "devnet init writes per-node keys (mode 0600) and one pinned genesis")
def s01(c):
    out = c.net.init()
    for n in GUARDIANS:
        for k in ("guardian", "payout", "p2p"):
            mode = stat.S_IMODE(os.stat(os.path.join(c.net.dir, n, "keys", k + ".key")).st_mode)
            assert mode == 0o600, (n, k, oct(mode))
    v = json.loads(c.net.cli("genesis", "verify", os.path.join(c.net.dir, "full0", "genesis.json")).stdout)
    assert v["fingerprint"] == out["fingerprint"]
    return f"fingerprint {out['fingerprint'][:16]}…, premine {v.get('premine', 0)}"


@check(2, "node refuses to start with a wrong genesis pin")
def s02(c):
    cfg = os.path.join(c.net.dir, "full0", "node.toml")
    r = subprocess.run([PY, "-m", "omunta.node.daemon", "-c", cfg], capture_output=True, text=True, timeout=60,
                       env=dict(ENV, OMUNTA_GENESIS_FINGERPRINT="00" * 32))
    assert r.returncode != 0 and "does not match" in (r.stderr + r.stdout)
    return "exit code %d" % r.returncode


@check(3, "five omuntad processes start and report healthy")
def s03(c):
    for n in c.net.names:
        c.net.start(n)
    c.net.wait(lambda: all(c.net.get(n, "/healthz")["ok"] for n in c.net.names), 60, what="healthz")
    return ", ".join(c.net.names)


@check(4, "ML-DSA-65 / ML-KEM-768 provider active, no classical fallback")
def s04(c):
    cr = c.net.status("full0")["crypto"]
    assert cr["signature"] == "ML-DSA-65" and cr["kem"] == "ML-KEM-768" and cr["classical_fallback"] is False
    return f"{cr['backend']} ({cr['openssl']})"


@check(5, "TLS P2P mesh forms (every node sees ≥3 peers)")
def s05(c):
    c.net.wait(lambda: all(c.net.status(n)["peers_connected"] >= 3 for n in c.net.names), 60, what="peers")
    return str({n: c.net.status(n)["peers_connected"] for n in c.net.names})


@check(6, "registry chain advances autonomously")
def s06(c):
    a = c.net.step()
    c.net.wait(lambda: c.net.step() >= a + 5, 60, what="5 new steps")
    return f"step {a} -> {c.net.step()}"


@check(7, "all nodes agree on the head")
def s07(c):
    def same():
        st = [c.net.status(n) for n in c.net.names]
        k = min(s["step"] for s in st)
        heads = {c.net.get(n, f"/v1/registry/step/{k - 1}")["record"]["qc"]["value"] for n in c.net.names}
        return len(heads) == 1
    c.net.wait(same, 30, what="common head")
    return "identical step value on 5 nodes"


@check(8, "emission: 20 OMT per certified round, issued > 0, ≤ cap")
def s08(c):
    s = c.net.get("full0", "/v1/supply")
    assert s["current_reward"] == 20 * 10**8 and 0 < s["issued"] <= s["max_supply"] == 1681679994534540
    return f"issued {s['issued'] / 1e8:.2f} OMT after {s['rounds']} rounds"


@check(9, "supply invariant holds on every node")
def s09(c):
    for n in c.net.names:
        assert c.net.get(n, "/v1/supply")["conserved"] is True, n
    return "conserved on 5/5"


@check(10, "PoEA accounting: available + locked + claimed + penalty = earned, 46 % locked")
def s10(c):
    for g in c.net.get("full0", "/v1/guardians")["guardians"]:
        earned = g["minted"] + g["fees"] + g["recycled"]
        assert g["available"] + g["locked"] + g["claimed"] + g["penalty"] == earned
        assert g["locked"] <= earned * 46 // 100 + 1
    return "4 guardians consistent"


@check(11, "two wallets created (encrypted, mode 0600, recovery code shown once)")
def s11(c):
    c.A, c.B = Wallet(c.net, "alice"), Wallet(c.net, "bob")
    for w in (c.A, c.B):
        out = w.run("create").stdout
        assert "RECOVERY CODE" in out
        assert stat.S_IMODE(os.stat(w.path).st_mode) == 0o600
        raw = open(w.path).read()
        assert "seed" not in raw and "master" not in raw
    return f"A={c.A.address()[:14]}…  B={c.B.address()[:14]}…"


def claim(c, guardian, to, amount=None):
    args = ["guardian", "claim", "--keys", os.path.join(c.net.dir, guardian, "keys"), "--api",
            c.net.url(guardian), "--to", to]
    if amount:
        args += ["--amount", amount]
    return json.loads(c.net.cli(*args).stdout)


@check(12, "guardian claims its available credit to wallet A (payout key)")
def s12(c):
    r = claim(c, "r0-g0", c.A.address(), "30")
    assert r["accepted"]
    return f"claimed {r['amount']} OMT"


@check(13, "wallet A sees the claim coin as verified spendable")
def s13(c):
    c.net.wait(lambda: c.A.balance()[0] == 30 * 10**8, 60, what="A balance")
    bal, coins, state = c.A.balance()
    return f"{bal / 1e8} OMT in {coins} coin, sync {state}"


@check(14, "A pays 12.5 OMT to B")
def s14(c):
    out = json.loads(c.A.run("send", "--to", c.B.address(), "--amount", "12.5", "--yes").stdout.split("\n", 1)[1])
    c.tx1 = out["txid"]
    return f"tx {c.tx1[:16]}…"


@check(15, "payment becomes final (COMMIT certificate verified by the wallet)")
def s15(c):
    def final():
        h = json.loads(c.A.run("history").stdout)
        return any(x.get("txid") == c.tx1 and x["status"] == "finalized" for x in h)
    c.net.wait(final, 60, what="finalized")
    return "finalized"


@check(16, "B's balance is verified; A holds the change")
def s16(c):
    c.net.wait(lambda: c.B.balance()[0] == 1250000000, 30, what="B balance")
    assert c.A.balance()[0] == 30 * 10**8 - 1250000000 - 10_000
    return "B 12.5, A 17.4999"


@check(17, "atomic multi-input payment (2 coins -> 1 payment)")
def s17(c):
    claim(c, "r0-g1", c.A.address(), "5")
    c.net.wait(lambda: c.A.balance()[1] == 2, 60, what="second coin")
    out = json.loads(c.A.run("send", "--to", c.B.address(), "--amount", "20", "--yes").stdout.split("\n", 1)[1])
    assert out["inputs"] == 2
    c.tx2 = out["txid"]
    c.net.wait(lambda: c.net.get("full0", f"/v1/tx/{c.tx2}")["status"] == "finalized", 60, what="multi-input final")
    return f"tx {c.tx2[:16]}… with 2 inputs final"


@check(18, "fee is absorbed by the registry and paid to guardians (not burned)")
def s18(c):
    c.net.wait(lambda: c.net.get("full0", f"/v1/tx/{c.tx2}")["fee_absorbed"], 60, what="fee absorbed")
    s = c.net.get("full0", "/v1/supply")
    assert s["burned"] == 0 and s["conserved"]
    return f"absorbed fees {c.net.status('full0')['registry']['absorbed_fees']} atoms"


@check(19, "double spend of one coin to two nodes: at most one succeeds, value conserved")
def s19(c):
    claim(c, "r0-g2", c.B.address(), "3")
    c.net.wait(lambda: c.B.balance()[1] >= 3, 60, what="B third coin")
    w = __import__("omunta.wallet.store", fromlist=["Wallet"]).Wallet.open(c.B.path, "e2e-passphrase-bob")
    coins = [r["coin"] for r in c.net.get("full0", "/v1/address/" + w.key_id(0))["coins"] if r["status"] == "unspent"]
    coin = next(x for x in coins if x["amount"] == 3 * 10**8)
    seeds = w.seeds_by_owner()
    txs = []
    for dest in ("aa" * 32, "bb" * 32):
        t = C.make_tx(c.net.fp, [coin], [{"owner": dest, "amount": coin["amount"] - 10_000, "memo": None}], 10_000,
                      os.urandom(16).hex())
        txs.append(C.sign_tx(t, seeds))
    r1 = c.net.post("r0-g1", "/v1/submit", {"t": "tx", "tx": txs[0]})
    r2 = c.net.post("r0-g3", "/v1/submit", {"t": "tx", "tx": txs[1]})
    tids = [C.tx_id(t) for t in txs]

    def settled():
        st = [c.net.get("full0", f"/v1/tx/{t}").get("status") if c.net.get("full0", f"/v1/tx/{t}").get("tx") else None
              for t in tids]
        return sum(s == "finalized" for s in st) == 1 or all(s in ("failed-refunded", None) for s in st) and \
            c.net.get("full0", "/v1/coin/" + coin["id"])["status"] != "unspent"
    c.net.wait(settled, 60, what="double spend settled")
    paid = sum(r["coin"]["amount"] for d in ("aa" * 32, "bb" * 32)
               for r in c.net.get("full0", "/v1/address/" + d)["coins"])
    assert paid <= coin["amount"] - 10_000
    assert c.net.get("full0", "/v1/supply")["conserved"]
    return f"submit codes {r1[0]}/{r2[0]}; recipients got {paid / 1e8} OMT total (≤ coin)"


@check(20, "replaying a final transaction is rejected")
def s20(c):
    tx = c.net.get("full0", f"/v1/tx/{c.tx1}")["tx"]
    code, body = c.net.post("full0", "/v1/submit", {"t": "tx", "tx": tx})
    assert code == 422 and "replay" in body["error"], (code, body)
    time.sleep(4)
    assert c.net.get("full0", f"/v1/tx/{c.tx1}")["status"] == "finalized"
    return f"HTTP {code}: {body.get('error', body.get('status'))}"


@check(21, "transaction with a forged owner signature is rejected by the API")
def s21(c):
    tx = dict(c.net.get("full0", f"/v1/tx/{c.tx2}")["tx"])
    tx["nonce"] = os.urandom(16).hex()            # signatures no longer match the new txid
    code, body = c.net.post("full0", "/v1/submit", {"t": "tx", "tx": tx})
    assert code == 422, (code, body)
    return body["error"]


@check(22, "wallet refuses a node that serves another network")
def s22(c):
    env = dict(c.A.env, OMUNTA_GENESIS_FINGERPRINT="11" * 32)
    r = c.net.cli("wallet", "balance", "--wallet", c.A.path, "--api", c.net.url("full0"), env=env, check=False)
    assert r.returncode != 0 or "another network" in (r.stdout + r.stderr)
    return (r.stderr or r.stdout).strip().splitlines()[-1][:90]


@check(23, "crash (SIGKILL) of one guardian: network keeps finalizing")
def s23(c):
    c.net.kill("r0-g3")
    a = c.net.step()
    c.net.wait(lambda: c.net.step() >= a + 4, 60, what="progress with 3/4")
    return f"step {a} -> {c.net.step()}"


@check(24, "restarted guardian catches up to the common head")
def s24(c):
    c.net.start("r0-g3")
    c.net.wait(lambda: abs(c.net.step("r0-g3") - c.net.step()) <= 1, 90, what="catch-up")
    return f"r0-g3 at {c.net.step('r0-g3')}, full0 at {c.net.step()}"


@check(25, "below the threshold (2/4 guardians) there is no progress and no fallback")
def s25(c):
    c.net.kill("r0-g2")
    c.net.kill("r0-g3")
    time.sleep(3)
    a = c.net.step()
    time.sleep(12)
    b = c.net.step()
    assert b <= a + 1, (a, b)
    c.skipped_before = c.net.status("full0")["registry"]["skipped_slots"]
    return f"step {a} -> {b} in 12 s"


@check(26, "after recovery progress resumes; missed slots are skipped, not minted")
def s26(c):
    c.net.start("r0-g2")
    c.net.start("r0-g3")
    a = c.net.step()
    c.net.wait(lambda: c.net.step() >= a + 4, 90, what="resume")
    st = c.net.status("full0")["registry"]
    assert st["skipped_slots"] > c.skipped_before
    assert c.net.get("full0", "/v1/supply")["conserved"]
    return f"skipped_slots {c.skipped_before} -> {st['skipped_slots']}"


@check(27, "a real equivocation by r0-g1 is proven and gossiped")
def s27(c):
    seed = K.read_key(os.path.join(c.net.dir, "r0-g1", "keys", "guardian.key"), "guardian")
    q = c.net.get("full0", "/v1/quorum")
    st = c.net.status("full0")
    base = {"chain": c.net.fp, "obj": REGISTRY, "step": st["step"] + 1000, "parent": "11" * 32,
            "version": q["version"], "config": q["config_digest"], "phase": "commit", "view": 0}
    a, b = dict(base, value="aa" * 32), dict(base, value="bb" * 32, view=1)
    proof = EV.make(pq.public_key(seed), a, pq.sign(seed, EV.message(a)), b, pq.sign(seed, EV.message(b)))
    code, body = c.net.post("r0-g0", "/v1/submit", {"t": "evidence", "proof": proof})
    assert code == 200, body
    c.victim = pq.key_id(pq.public_key(seed))
    return "proof accepted"


@check(28, "No Mercy: certified ban, reserve confiscated into the recycling pool, nothing burned")
def s28(c):
    c.net.wait(lambda: c.net.get("full0", f"/v1/guardian/{c.victim}")["status"] == "banned", 60, what="ban")
    g = c.net.get("full0", f"/v1/guardian/{c.victim}")
    s = c.net.get("full0", "/v1/supply")
    assert g["locked"] == 0 and g["penalty"] > 0 and s["burned"] == 0 and s["conserved"]
    return f"confiscated {g['penalty'] / 1e8} OMT -> pool"


@check(29, "network continues with the remaining 3 guardians; recycling pays out")
def s29(c):
    a = c.net.step()
    c.net.wait(lambda: c.net.step() >= a + 4, 60, what="progress after ban")
    s = c.net.get("full0", "/v1/supply")
    return f"step {a} -> {c.net.step()}, pool {s['recycling_pool'] / 1e8} OMT, recycled {s['recycled'] / 1e8}"


@check(30, "no private key material in logs or API responses; admin sockets 0600")
def s30(c):
    secrets = []
    for n in GUARDIANS:
        for k in ("guardian", "payout", "p2p"):
            secrets.append(json.load(open(os.path.join(c.net.dir, n, "keys", k + ".key")))["seed"])
    blobs = [open(os.path.join(c.net.tmp, n + ".log")).read() for n in c.net.names]
    for n in c.net.names:
        for p in ("/v1/status", "/v1/guardians", "/v1/genesis", "/v1/peers", "/v1/evidence"):
            blobs.append(json.dumps(c.net.get(n, p)))
    leaks = [s[:8] for s in secrets if any(s in b for b in blobs)]
    assert not leaks, leaks
    for n in c.net.names:
        mode = stat.S_IMODE(os.stat(os.path.join(c.net.dir, n, "admin.sock")).st_mode)
        assert mode & 0o077 == 0, (n, oct(mode))
    return f"{len(secrets)} seeds checked against {len(blobs)} logs/responses"


STEPS = [s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19, s20,
         s21, s22, s23, s24, s25, s26, s27, s28, s29, s30]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="omunta-e2e-")

    class Ctx:
        pass
    c = Ctx()
    c.net = Net(tmp)
    t0 = time.time()
    try:
        for fn in STEPS:
            ok = fn(c)
            if not ok and fn.n in (1, 3, 11, 12):
                print("prerequisite failed; stopping")
                break
    finally:
        c.net.stop_all()
        if not a.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(r[2] == "PASS" for r in RESULTS)
    print(f"\n{passed}/{len(STEPS)} steps passed in {time.time() - t0:.0f} s")
    if a.report:
        info = pq.info()
        lines = ["# v0.19 end-to-end acceptance run", "",
                 f"Generated by `tools/v19/e2e_acceptance.py` on {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}. ",
                 f"Python {sys.version.split()[0]}, PQ provider {info['backend']} ({info['openssl']}), "
                 "4 guardians + 1 full node as separate processes on loopback, accelerated-test profile (2 s rounds). "
                 "Development keys; not independent operators.", "",
                 f"**Result: {passed}/{len(STEPS)} steps passed** in {time.time() - t0:.0f} s.", "",
                 "| # | Step | Result | Detail | s |", "|---:|---|---|---|---:|"]
        for n, title, res, detail, dt in RESULTS:
            lines.append(f"| {n} | {title} | {res} | {detail.replace('|', '/')} | {dt:.1f} |")
        with open(a.report, "w") as f:
            f.write("\n".join(lines) + "\n")
    sys.exit(0 if passed == len(STEPS) else 1)


if __name__ == "__main__":
    main()
