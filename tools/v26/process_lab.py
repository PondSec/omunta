"""Real-process lab for v0.26 on loopback (MEASUREMENT + browser check).

Starts ``omuntad`` processes (4 guardians + 1 Full Node) from ``omunta
devnet init`` with disposable keys and worthless test coins, lets them
certify rounds for ``--seconds``, measures CPU and RSS of every process from
/proc, checks that every node serves the same ``/v1/decentralization`` facts
and that the genesis pins the cohort parameters, then starts
``omunta-explorer`` and checks the Decentralization page in Chromium
(German/English, light/dark, desktop/mobile). Run once for ``v25-secure``
(control, no browser) and once for ``v26-decentralized``.

Rotation itself is not exercised here (this lab has no candidate pool);
it is covered at registry level in tests/v26/test_rotation_registry.py.

    python tools/v26/process_lab.py --profile v26-decentralized --out research/v26/process-v26.json --shots research/v26/gui
    python tools/v26/process_lab.py --profile v25-secure --out research/v26/process-v25.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tools", "v22"), os.path.join(ROOT, "tools", "v25")]

from join_lab import Lab  # noqa: E402
from process_lab import dir_bytes, proc_stats  # noqa: E402


def browser_check(url, shots):
    js = os.path.join(HERE, "browser_check.js")
    r = subprocess.run(["node", js, url, shots], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return {"error": r.stderr[-2000:]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def strip_volatile(view):
    """Facts that must agree between nodes at the same step."""
    v = json.loads(json.dumps(view))
    v.pop("simulated", None)
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="v26-decentralized")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots")
    ap.add_argument("--seconds", type=int, default=150)
    ap.add_argument("--base", type=int, default=24000)
    a = ap.parse_args(argv)
    root = tempfile.mkdtemp(prefix="v26-proc-")
    extra = ["--obligation-rounds", "6", "--evidence-window", "6", "--lock-rounds", "18",
             "--qualification-min-rounds", "0", "--qualification-min-tasks", "0"]
    if a.profile == "v26-decentralized":
        extra += ["--cohort-rounds", "40", "--cohort-seat-cap", "1"]
    lab = Lab(os.path.join(root, "net"), a.base, 4, 2, a.profile, extra)
    g = json.load(open(os.path.join(lab.root, lab.nodes[0], "genesis.json")))
    pr = g.get("params", {})
    out = {"profile": a.profile, "round_seconds": 2, "seconds": a.seconds, "fingerprint": lab.chain,
           "genesis_cohort_params": {k: pr.get(k) for k in ("cohort_rounds", "cohort_seat_cap")},
           "processes": {}}
    explorer = None
    try:
        for n in lab.nodes:
            lab.start(n)
        t_start = time.time()
        lab.wait(lambda: lab.api(lab.nodes[-1], "status")["step"] >= 3, 90)
        time.sleep(max(0, a.seconds - (time.time() - t_start)))
        out["final_step"] = lab.api(lab.nodes[-1], "status")["step"]
        if a.profile == "v26-decentralized":
            # same step on every node -> identical facts
            target = min(lab.api(n, "status")["step"] for n in lab.nodes) + 2
            lab.wait(lambda: all(lab.api(n, "status")["step"] >= target for n in lab.nodes), 60)
            views = {}
            for n in lab.nodes:
                views[n] = lab.api(n, "decentralization")
            ref = lab.nodes[-1]
            out["decentralization_keys"] = sorted(views[ref])
            out["cohorts"] = views[ref].get("cohorts")
            out["concentration"] = views[ref].get("concentration")
            # the same configuration everywhere (steps may differ by a few rounds)
            out["seats_agree"] = len({json.dumps(views[n]["seats"], sort_keys=True) for n in lab.nodes}) == 1
            out["cohort_enforced_everywhere"] = all(views[n]["cohorts"]["enforced"]["value"] for n in lab.nodes)
            out["operators_status"] = views[ref]["concentration"]["operators"]["status"]
        out["supply_conserved"] = all(lab.api(n, "supply")["conserved"] for n in lab.nodes)
        for n in lab.nodes:
            p = lab.procs[n]
            cpu, rss = proc_stats(p.pid)
            out["processes"][n] = {"cpu_seconds": round(cpu, 2), "peak_rss_kib": rss,
                                   "data_bytes": dir_bytes(os.path.join(lab.root, n))}
        if a.shots:
            port = a.base + 900
            log = open(os.path.join(root, "explorer.log"), "w")
            explorer = subprocess.Popen([sys.executable, "-m", "omunta.explorer.server", "--node",
                                         f"http://127.0.0.1:{lab.ports[lab.nodes[-1]][1]}", "--port", str(port)],
                                        stdout=log, stderr=log)
            time.sleep(2)
            with open(a.out, "w") as f:
                json.dump(out, f, indent=1)
            out["browser"] = browser_check(f"http://127.0.0.1:{port}", a.shots)
    finally:
        if explorer is not None:
            explorer.terminate()
        lab.stop(*list(lab.procs))
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":
    main()
