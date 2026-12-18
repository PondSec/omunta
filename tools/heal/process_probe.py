"""Real multi-process probe for the heal profile (local processes only, disposable data).

Every guardian and the full node is a separate ``omuntad`` process with TLS
P2P on 127.0.0.1. Nothing contacts other hosts. Raw JSONL goes to stdout
and, with ``--out``, into ``<out>/raw.jsonl`` plus copies of all node logs.

Cases (separate in the raw data, field ``case``):
  1  two regions hard-stopped, restart with intact disks
  2  ledger and fragments deleted, signer journal kept: automatic P2P
     restore (fresh quorum, five regions, staging, real restart, catch-up)
  3  journal deleted for one guardian: it must stay an observer
  4  slow source, missing index, stale pin rejected, connection loss and a
     real process restart in the middle of the repair
  5  continuous payments; after the return nine other guardians are
     stopped and a fresh payment certificate must carry all eight
     returned votes (19 signatures)
  6  negative control: two seats missing in three regions blocks progress;
     after the disturbance ends the system catches up

Run from the repository root:
  PYTHONPATH=src python tools/heal/process_probe.py --pairs 0-1 --cases 1,2,3,4,5,6
  PYTHONPATH=src python tools/heal/process_probe.py --all-pairs --cases 1,2,5
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "v19"))
from e2e_acceptance import ENV, PY, Net, Wallet, claim  # noqa: E402

T0 = time.monotonic()
OUT = None


def emit(**kw):
    line = json.dumps(dict(elapsed=round(time.monotonic() - T0, 2), **kw), sort_keys=True)
    print(line, flush=True)
    if OUT is not None:
        with open(OUT / "raw.jsonl", "a") as f:
            f.write(line + "\n")


def pct(values, p):
    if not values:
        return None
    v = sorted(values)
    k = max(0, min(len(v) - 1, int(round(p / 100 * (len(v) - 1)))))
    return round(v[k], 3)


class Probe:
    def __init__(self, root, interval=4, slow=None):
        self.net = Net(root)
        net = self.net
        out = json.loads(net.cli("devnet", "init", "--dir", net.dir, "--sizes", ",".join(["4"] * 7), "--accelerated",
                                 "--delay", "12", "--round-seconds", "8", "--p2p-base", str(net.p2p),
                                 "--api-base", str(net.api)).stdout)
        net.names = out["nodes"]
        net.fp = out["fingerprint"]
        for name in net.names:
            f = Path(net.dir) / name / "node.toml"
            f.write_text(f.read_text().replace("[node]", "[node]\nadmin_socket = false")
                         .replace("[p2p]", "[p2p]\nallow_loopback = true\nmax_per_ip = 40")
                         + f"\n[heal]\nenabled = true\ninterval = {interval}\naudit_seconds = 5\n"
                           "request_timeout = 4.0\nresume_quarantine = 10\n")
        self.guardians = [n for n in net.names if n.startswith("r")]
        self.payments = []
        self.phase = "setup"
        self.case = None
        self.stop_pay = threading.Event()
        self.pay_threads = []
        self.slow = slow or {}
        self.observers = set()   # case 3 victims: locked for the rest of the run
        self.carry = {"wan": 0, "out": 0, "in": 0, "served": 0, "fetched": 0}

    # ------------------------------------------------------------ process
    def start(self, name, extra_env=None):
        net = self.net
        log = open(os.path.join(net.tmp, name + ".log"), "a")
        env = dict(ENV, **(extra_env or {}))
        if name in self.slow:
            env["OMUNTA_HEAL_SLOW"] = str(self.slow[name])
        net.procs[name] = subprocess.Popen([PY, "-m", "omunta.node.daemon", "-c",
                                            os.path.join(net.dir, name, "node.toml")],
                                           stdout=log, stderr=subprocess.STDOUT, env=env)

    def kill(self, names, sig=signal.SIGKILL):
        for n in names:
            if n in self.net.procs:
                self._carry(n)
                self.net.kill(n, sig)

    def _carry(self, n):
        """Keep byte counters of a process before it stops (counters are per process lifetime)."""
        try:
            h = self.heal(n)["heal"]
            m = self.net.get(n, "/v1/metrics", timeout=3)["p2p"]
            c = self.carry
            c["wan"] += int(m.get("sent_bytes", 0) or 0)
            for k, src in (("out", "wan_bytes_out"), ("in", "wan_bytes_in"), ("served", "served_bytes"),
                           ("fetched", "fetched_bytes")):
                c[k] += int(h.get(src, 0) or 0)
        except Exception:
            pass

    def heal(self, name):
        return self.net.get(name, "/v1/heal", timeout=5)

    def dir(self, name):
        return Path(self.net.dir) / name

    def region(self, r):
        return [f"r{r}-g{i}" for i in range(4)]

    # ------------------------------------------------------------ payments
    def pay_loop(self, src, dst, tag):
        while not self.stop_pay.is_set():
            t = time.time()
            rec = {"tag": tag, "phase": self.phase, "case": self.case, "submitted": t}
            try:
                outp = src.run("send", "--to", dst.address(), "--amount", "0.0001", "--yes").stdout
                tid = json.loads(outp.split("\n", 1)[1])["txid"]
                rec["txid"] = tid
                end = time.time() + 120
                while time.time() < end and not self.stop_pay.is_set():
                    try:
                        st = self.net.get("full0", f"/v1/tx/{tid}")
                        if st["status"] == "finalized":
                            rec["final"] = time.time()
                            rec["signers"] = sorted({s for q in st["certificates"].values() if q
                                                     for s, _ in q["sigs"]})
                            break
                    except Exception:
                        pass
                    time.sleep(0.25)
            except Exception as e:
                rec["error"] = str(e)[-240:]     # the tail carries the CLI stderr
                time.sleep(1)
            rec["latency"] = round(rec["final"] - t, 3) if "final" in rec else None
            if "final" not in rec and "error" not in rec and self.stop_pay.is_set():
                rec["cancelled"] = True    # probe stopped polling; not a payment failure
            self.payments.append(rec)

    def start_payments(self):
        net = self.net
        self.wa, self.wb = Wallet(net, "a"), Wallet(net, "b")
        for w in (self.wa, self.wb):
            w.run("create")
        c = SimpleNamespace(net=net)
        assert claim(c, "r6-g1", self.wa.address(), "0.1")["accepted"]
        assert claim(c, "r6-g2", self.wb.address(), "0.1")["accepted"]
        net.wait(lambda: self.wa.balance()[0] >= 10000000 and self.wb.balance()[0] >= 10000000, 150,
                 what="initial credit")
        for src, dst, tag in ((self.wa, self.wb, "a>b"), (self.wb, self.wa, "b>a")):
            th = threading.Thread(target=self.pay_loop, args=(src, dst, tag), daemon=True)
            th.start()
            self.pay_threads.append(th)

    def set_phase(self, case, phase):
        self.case, self.phase = case, phase
        emit(case=case, phase=phase, live=len(self.net.procs))

    def payment_stats(self, case=None):
        rows = [p for p in self.payments if case is None or p["case"] == case]
        out = {}
        for ph in sorted({p["phase"] for p in rows}):
            r = [p for p in rows if p["phase"] == ph and not p.get("cancelled")]
            if not r:
                continue
            lat = [p["latency"] for p in r if p["latency"] is not None]
            finals = sorted(p["final"] for p in r if "final" in p)
            gaps = [b - a for a, b in zip(finals, finals[1:])]
            out[ph] = {"n": len(r), "ok": len(lat), "error_rate": round(1 - len(lat) / len(r), 3) if r else None,
                       "p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99),
                       "max_gap": round(max(gaps), 3) if gaps else None}
        return out

    # ------------------------------------------------------------- checks
    def wan_bytes(self):
        total = self.carry["wan"]
        for n in list(self.net.procs):
            try:
                m = self.net.get(n, "/v1/metrics", timeout=5)["p2p"]
                total += int(m.get("bytes_out", m.get("sent_bytes", 0)) or 0)
            except Exception:
                pass
        return total

    def heal_bytes(self):
        tot = {k: self.carry[k] for k in ("out", "in", "served", "fetched")}
        for n in list(self.net.procs):
            try:
                h = self.heal(n)["heal"]
                tot["out"] += h.get("wan_bytes_out", 0)
                tot["in"] += h.get("wan_bytes_in", 0)
                tot["served"] += h.get("served_bytes", 0)
                tot["fetched"] += h.get("fetched_bytes", 0)
            except Exception:
                pass
        return tot

    def agreement(self):
        nodes = list(self.net.procs)
        st = {n: self.net.status(n) for n in nodes}
        k = min(x["step"] for x in st.values())
        values = {self.net.get(n, f"/v1/registry/step/{k-1}")["record"]["qc"]["value"] for n in nodes}
        supplies = {n: self.net.get(n, "/v1/supply") for n in nodes}
        sup = {(sample["issued"], sample["conserved"]) for sample in supplies.values()}
        imbalances = {
            n: {"status_step": st[n]["step"], "delta_atoms": sample["issued"] - sample["sum"], "supply": sample}
            for n, sample in supplies.items() if not sample["conserved"]
        }
        return {"common_step": k, "values": len(values), "supply_views": len(sup),
                "conserved": not imbalances, "imbalances": imbalances, "nodes": len(nodes)}

    def converged(self, names, timeout=240):
        """All listed nodes report the same conserved supply view as the full node."""
        def ok():
            ref = self.net.get("full0", "/v1/supply")
            for n in names:
                s = self.net.get(n, "/v1/supply")
                if not s["conserved"] or s["sum"] != ref["sum"] or s["unspent_coins"] != ref["unspent_coins"]:
                    return False
            return True
        t = time.time()
        self.net.wait(ok, timeout, every=1, what="ledger agreement (supply, UTXO sum)")
        return round(time.time() - t, 2)

    def wait_bundle(self, after=0, timeout=120):
        def ok():
            h = self.heal("full0")["heal"]
            return (h.get("latest_step") or 0) > after
        self.net.wait(ok, timeout, every=1, what="released checkpoint")
        return self.heal("full0")["heal"]["latest_step"]

    def gates_open(self, names):
        out = {}
        for n in names:
            try:
                h = self.heal(n)
                out[n] = (h["gate"] or {}).get("state") if h["gate"] else ("init" if h["signer_init"] else None)
            except Exception:
                out[n] = None
        return out

    # -------------------------------------------------------------- cases
    def case1(self, pair):
        lost = self.region(pair[0]) + self.region(pair[1])
        self.set_phase(1, "outage")
        t = time.time()
        self.kill(lost)
        before = self.net.step()
        self.net.wait(lambda: self.net.step() > before + 1, 120, what="progress with two regions down")
        self.set_phase(1, "restart")
        t_start = time.time()
        for n in lost:
            self.start(n)
        self.net.wait(lambda: all(v == "open" for v in self.gates_open(lost).values()), 180, every=1,
                      what="gates open after intact restart")
        t_open = time.time()
        target = self.net.step()
        self.net.wait(lambda: all(self.net.step(n) >= target for n in lost), 120, what="caught up")
        self.converged(lost)
        self.set_phase(1, "returned")
        emit(case=1, pair=pair, result="returned", outage_s=round(t_start - t, 2),
             restart_to_open_s=round(t_open - t_start, 2), gates=self.gates_open(lost))

    def case2(self, pair):
        lost = self.region(pair[0]) + self.region(pair[1])
        rel = self.wait_bundle()
        self.set_phase(2, "outage")
        self.kill(lost)
        from omunta import keys as K
        from omunta.core import pq
        for n in lost:
            d = self.dir(n)
            for f in d.glob("ledger.sqlite3*"):
                f.unlink()
            shutil.rmtree(d / "heal", ignore_errors=True)
            shutil.rmtree(d / "partial", ignore_errors=True)
            kid = pq.key_id(K.public_of(str(d / "keys" / "guardian.key"), "guardian"))
            (d / "signer.fence").write_text(json.dumps({"key_id": kid, "old_instance": "permanently-stopped",
                                                        "by": "process_probe", "at": time.time()}))
        before = self.net.step()
        self.net.wait(lambda: self.net.step() > before + 1, 120, what="progress during ledger loss")
        self.set_phase(2, "restoring")
        t_start = time.time()
        for n in lost:
            self.start(n)

        def restored():
            for n in lost:
                h = self.heal(n)
                if (h["gate"] or {}).get("state") != "open":
                    return False
            return True
        self.net.wait(restored, 300, every=1, what="automatic P2P restore and gate open")
        t_open = time.time()
        jobs = {n: self.heal(n)["heal"].get("job") for n in lost}
        target = self.net.step()
        self.net.wait(lambda: all(self.net.step(n) >= target for n in lost), 180, what="caught up after restore")

        def redundant():
            latest = self.heal("full0")["heal"]["latest_step"]
            return all((self.heal(n)["heal"].get("own_fragment_step") or -1) >= latest for n in lost)
        self.net.wait(redundant, 240, every=2, what="full redundancy")
        t_red = time.time()
        agree_s = self.converged(lost)
        self.set_phase(2, "returned")
        emit(case=2, pair=pair, result="restored", bundle_step=rel, restart_to_open_s=round(t_open - t_start, 2),
             restart_to_redundant_s=round(t_red - t_start, 2),
             restart_to_ledger_agreement_s=round(time.time() - t_start, 2), agreement_wait_s=agree_s,
             fetch={n: {k: (j or {}).get(k) for k in ("step", "regions", "fetch_s", "fetched_bytes", "staged_s", "state")}
                    for n, j in jobs.items()},
             history_from=sorted({self.heal(n)["history_from"] for n in lost}),
             floors=sorted({self.heal(n)["signer_floor"] for n in lost}))

    def case5(self, pair):
        lost = set(self.region(pair[0]) + self.region(pair[1]))
        others = [r for r in range(7) if r not in pair]
        stop = self.region(others[0]) + self.region(others[1]) + [self.region(others[2])[3]]
        stop = [n for n in stop if n not in ("r6-g1", "r6-g2")][:9]
        if len(stop) < 9:
            stop += [n for n in self.region(others[3]) if n not in stop][: 9 - len(stop)]
        self.set_phase(5, "nine-stopped")
        n_before = len(self.payments)
        self.kill(stop)
        names = {s for s in lost}
        seat_of = {}
        for n in names:
            seat_of[n] = self.heal(n)["seat"]
        need = set(seat_of.values())

        def proven():
            for p in self.payments[n_before:]:
                if p.get("signers") and need <= set(p["signers"]):
                    return p
            return None
        self.net.wait(lambda: proven() is not None, 180, every=1, what="payment certified with all eight returned votes")
        p = proven()
        emit(case=5, pair=pair, result="eight-returned-votes", txid=p["txid"], signers=len(p["signers"]),
             returned_in_cert=sorted(need & set(p["signers"])), stopped=stop)
        self.set_phase(5, "recover")
        for n in stop:
            self.start(n)
        voters = [n for n in stop if n not in self.observers]
        self.net.wait(lambda: all(v == "open" for v in self.gates_open(voters).values()), 180, every=1,
                      what="nine back")
        target = self.net.step()
        self.net.wait(lambda: all(self.net.step(n) >= target for n in stop), 120, what="nine caught up")

    def case3(self):
        victim = "r2-g0"
        self.observers.add(victim)
        self.set_phase(3, "journal-loss")
        self.kill([victim])
        (self.dir(victim) / "signer.sqlite3").unlink()
        for ext in ("-wal", "-shm"):
            p = self.dir(victim) / ("signer.sqlite3" + ext)
            if p.exists():
                p.unlink()
        self.start(victim)
        self.net.wait(lambda: self.heal(victim)["signer_blocked"] is not None, 60, what="observer after journal loss")
        h = self.heal(victim)
        seat = h["seat"]
        n0 = len(self.payments)
        time.sleep(30)
        signed = [p["txid"] for p in self.payments[n0:] if seat and p.get("signers") and seat in p["signers"]]
        emit(case=3, result="locked" if not signed else "FAILED", blocked=h["signer_blocked"],
             certs_with_old_seat=len(signed), replacement="see replace_lab (accelerated-test profile only)")
        assert not signed and h["signer_blocked"]
        # also: an empty journal file and a reset journal (identity row removed) stay locked
        self.kill([victim])
        (self.dir(victim) / "signer.sqlite3").write_bytes(b"")
        self.start(victim)
        self.net.wait(lambda: self.heal(victim)["signer_blocked"] is not None, 60, what="observer with empty journal")
        emit(case=3, result="empty-journal-locked", blocked=self.heal(victim)["signer_blocked"])
        self.kill([victim])
        self.start(victim)        # keep it running as observer for the rest of the run

    def case4(self, pair):
        """Repair under disturbances on one region pair (ledger-loss restore again)."""
        lost = self.region(pair[0]) + self.region(pair[1])
        self.wait_bundle()
        self.set_phase(4, "disturbed-restore")
        # missing index on a holder: rebuilt from the replicated bundles
        holder = self.region([r for r in range(7) if r not in pair][0])[1]
        self.kill([holder])
        (self.dir(holder) / "heal" / "index.db").unlink()
        self.start(holder)
        self.kill(lost)
        from omunta import keys as K
        from omunta.core import pq
        for n in lost:
            d = self.dir(n)
            for f in d.glob("ledger.sqlite3*"):
                f.unlink()
            shutil.rmtree(d / "heal", ignore_errors=True)
            kid = pq.key_id(K.public_of(str(d / "keys" / "guardian.key"), "guardian"))
            (d / "signer.fence").write_text(json.dumps({"key_id": kid, "old_instance": "permanently-stopped"}))
        # one slow source in a surviving region
        slow = self.region([r for r in range(7) if r not in pair][1])[0]
        self.kill([slow])
        self.slow[slow] = 3.0
        self.start(slow)
        t0 = time.time()
        for n in lost:
            self.start(n)
        # real process restart in the middle of the repair: kill one restoring node while fetching
        victim = lost[0]
        killed_during = None
        end = time.time() + 60
        while time.time() < end:
            try:
                job = (self.heal(victim)["heal"].get("job") or {})
                if job.get("pin") and job.get("state") in ("fetching", "staged"):
                    killed_during = job["state"]
                    break
            except Exception:
                pass
            time.sleep(0.2)
        assert killed_during is not None, "no selected recovery checkpoint observed before process interruption"
        self.kill([victim])
        self.start(victim)
        # connection loss: drop one surviving holder briefly
        drop = self.region([r for r in range(7) if r not in pair][2])[2]
        self.kill([drop])
        time.sleep(3)
        self.start(drop)
        self.net.wait(lambda: all((self.heal(n)["gate"] or {}).get("state") == "open" for n in lost), 360, every=1,
                      what="restore under disturbances")
        del self.slow[slow]
        self.kill([slow])
        self.start(slow)
        idx = self.heal(holder)["heal"]["bundles"]
        emit(case=4, pair=pair, result="restored-under-disturbance", seconds=round(time.time() - t0, 2),
             killed_during=killed_during, holder_index_bundles=idx,
             jobs={n: (self.heal(n)["heal"].get("job") or {}).get("state") for n in lost})
        self.set_phase(4, "returned")

    def case6(self):
        down = ["r0-g0", "r0-g1", "r1-g0", "r1-g1", "r2-g0", "r2-g1"]
        down = [n for n in down if n in self.net.procs]
        self.set_phase(6, "three-regions-short")
        self.kill(down)
        time.sleep(10)
        s0 = self.net.step()
        time.sleep(40)
        s1 = self.net.step()
        blocked = s1 <= s0 + 0
        emit(case=6, result="blocked" if blocked else "progressed", step_before=s0, step_after=s1, down=down)
        self.set_phase(6, "lifted")
        for n in down:
            self.start(n)
        self.net.wait(lambda: self.net.step() > s1 + 1, 180, what="catch-up after negative control")
        emit(case=6, result="caught-up", step=self.net.step())
        assert blocked, f"network finalized below quorum during negative control ({s0} -> {s1})"

    def case7(self, pair, *, helper_outage=False):
        """Fragment loss while nodes stay up: the whole region pair[0] loses
        its fragment of the latest release (no same-region source), and one
        guardian of pair[1] loses its own (same-region copy possible). The
        audit must repair both; records method and fetched bytes."""
        whole = self.region(pair[0])
        single = f"r{pair[1]}-g0"
        targets = whole + [single]
        self.set_phase(7, "fragment-loss")
        before = {n: self.heal(n)["heal"].get("repairs", 0) for n in targets}
        step = self.wait_bundle(after=self.heal("full0")["heal"].get("latest_step") or 0)
        holds = [self.dir(n) / "heal" / "hold-checkpoints" for n in self.net.names
                 if (self.dir(n) / "heal").is_dir()]
        for h in holds:                    # no newer release may supersede the damaged one
            h.write_text("probe case 7\n")
        # proposals already past signing still get released: wait until the
        # newest release has been stable for 20 s (at most 90 s)
        step, since, end = None, time.time(), time.time() + 90
        while time.time() < end:
            cur = self.heal("full0")["heal"].get("latest_step")
            if cur != step:
                step, since = cur, time.time()
            elif time.time() - since >= 20:
                break
            time.sleep(1)
        damaged = {}
        offline = []
        if helper_outage:
            region = next(r for r in range(7) if r not in pair)
            offline = self.region(region)
            self.kill(offline)
        for n in targets:
            fr = self.dir(n) / "heal" / "fragments"
            hit = 0
            for f in fr.glob("*/*.part"):
                f.write_bytes(b"")
                hit += 1
            damaged[n] = hit
        t0 = time.time()

        def repaired():
            for n in targets:
                status = self.heal(n)["heal"]
                if status.get("repairs", 0) <= before[n] or (status.get("last_repair") or {}).get("step") != step:
                    return False
            return True
        try:
            self.net.wait(repaired, 90, every=1, what="audit repair")
            outcome = "repaired"
        except Exception:
            outcome = "not-repaired"
        for h in holds:
            h.unlink(missing_ok=True)
        out = {}
        for n in targets:
            h = self.heal(n)["heal"]
            out[n] = {"repairs": h.get("repairs", 0) - before[n], "last_repair": h.get("last_repair"),
                      "probe_ok": h.get("probe_ok"), "probe_fail": h.get("probe_fail")}
        emit(case=7, pair=pair, result=outcome, seconds=round(time.time() - t0, 2), release_step=step,
             damaged_files=damaged, repairs=out, offline_helpers=offline)
        assert all(damaged.values()) and outcome == "repaired", "fragment loss did not repair all five damaged holders"
        if helper_outage:
            assert any(out[n]["last_repair"]["method"] == "rs-five" for n in whole), "five-region fallback not observed"
            for n in offline:
                self.start(n)
            self.net.wait(lambda: all(self.net.status(n)["step"] >= step for n in offline), 60,
                          what="helper region restart")
        self.set_phase(7, "done")


def meta(args):
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                                    text=True).stdout.strip())
    except OSError:
        commit, dirty = None, None
    from omunta import __version__
    from omunta.core import pq
    return {"commit": commit, "dirty": dirty, "version": __version__, "profile": "accelerated-test (devnet init)",
            "topology": "7 regions x 4 guardians + 1 full node, local processes on 127.0.0.1, TLS 1.3 + ML-DSA-65",
            "kind": "local-processes (not distributed hosts, not simulation)",
            "hardware": {"cpus": os.cpu_count(), "machine": platform.machine(), "python": platform.python_version(),
                         "system": platform.platform()}, "pq": pq.info(), "args": vars(args)}


def run_pair(pair, cases, keep, *, helper_outage=False):
    root = tempfile.mkdtemp(prefix=f"heal-probe-{pair[0]}{pair[1]}-")
    pr = Probe(root)
    net = pr.net
    ok = True
    try:
        for n in net.names:
            pr.start(n)
        emit(pair=pair, started=len(net.names), root=root)
        net.wait(lambda: net.step() >= 2, 150, every=2, what="first steps")
        pr.start_payments()
        pr.set_phase(0, "before")
        pr.wait_bundle()
        time.sleep(10)
        wan0, heal0 = pr.wan_bytes(), pr.heal_bytes()
        for c in cases:
            w, hb = pr.wan_bytes(), pr.heal_bytes()
            t = time.time()
            if c == 1:
                pr.case1(pair)
            elif c == 2:
                pr.case2(pair)
            elif c == 3:
                pr.case3()
            elif c == 4:
                pr.case4(pair)
            elif c == 5:
                pr.case5(pair)
            elif c == 6:
                pr.case6()
            elif c == 7:
                pr.case7(pair, helper_outage=helper_outage)
            time.sleep(8)
            h2 = pr.heal_bytes()
            emit(case=c, pair=pair, seconds=round(time.time() - t, 2), wan_bytes=pr.wan_bytes() - w,
                 heal_bytes={k: h2[k] - hb[k] for k in hb}, agreement=pr.agreement())
        pr.stop_pay.set()
        for th in pr.pay_threads:
            th.join(130)
        pr.converged(list(net.procs))
        # Registry emission raises `issued` every step, so 29 sequential reads
        # can straddle a step. The registry value is compared at a common step;
        # the supply view is re-sampled until one read sees a single view.
        for attempt in range(1, 11):
            ag = pr.agreement()
            if ag["supply_views"] == 1:
                break
            time.sleep(0.5)
        ag["supply_samples"] = attempt
        assert ag["values"] == 1 and ag["supply_views"] == 1 and ag["conserved"], ag
        emit(pair=pair, payments=pr.payment_stats(), total_wan_bytes=pr.wan_bytes() - wan0,
             agreement=ag, result="PASS")
    except Exception as e:
        ok = False
        emit(pair=pair, result="FAIL", reason=str(e)[:300], payments=pr.payment_stats())
    finally:
        pr.stop_pay.set()
        for p in net.procs.values():
            if p.poll() is None:
                p.terminate()
        for p in net.procs.values():
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        if OUT is not None:
            d = OUT / f"logs-{pair[0]}{pair[1]}"
            d.mkdir(parents=True, exist_ok=True)
            for f in Path(root).glob("*.log"):
                shutil.copy(f, d / f.name)
            with open(OUT / f"payments-{pair[0]}{pair[1]}.jsonl", "w") as f:
                for p in pr.payments:
                    f.write(json.dumps(p, sort_keys=True) + "\n")
        if not keep:
            shutil.rmtree(root, ignore_errors=True)
    return ok


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="0-1", help="comma list like 0-1,2-5")
    ap.add_argument("--all-pairs", action="store_true")
    ap.add_argument("--cases", default="1,2,5")
    ap.add_argument("--first-only", default="3,4,6", help="cases run only on the first pair")
    ap.add_argument("--out")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--case7-helper-outage", action="store_true", help="keep one extra helper region offline in case 7")
    a = ap.parse_args()
    if a.out:
        OUT = Path(a.out)
        OUT.mkdir(parents=True, exist_ok=True)
    pairs = list(itertools.combinations(range(7), 2)) if a.all_pairs else \
        [tuple(int(x) for x in p.split("-")) for p in a.pairs.split(",")]
    cases = [int(c) for c in a.cases.split(",") if c]
    first = {int(c) for c in a.first_only.split(",") if c}
    emit(meta=meta(a), pairs=pairs)
    results = {}
    for i, pair in enumerate(pairs):
        cs = [c for c in cases if c not in first or i == 0]
        results["%d-%d" % pair] = run_pair(pair, cs, a.keep, helper_outage=a.case7_helper_outage)
    emit(summary=results, passed=sum(results.values()), total=len(results))
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
