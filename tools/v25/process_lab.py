"""Real-process lab for v0.25 on loopback (MEASUREMENT + browser check).

Starts ``omuntad`` processes (4 guardians + 1 Full Node) from ``omunta
devnet init`` with disposable keys, measures CPU and RSS of every process
from /proc, submits one synthetic fraud proof through the node API, waits
for the certified conviction, then starts ``omunta-explorer`` and checks the
Economic Security page in Chromium (German and English, light and dark).
Run once for ``v24-open`` (baseline, no browser) and once for
``v25-secure``.

    python tools/v25/process_lab.py --profile v25-secure --out research/v25/process-v25.json --shots research/v25/gui
    python tools/v25/process_lab.py --profile v24-open   --out research/v25/process-v24.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tools", "v22")]

from join_lab import Lab  # noqa: E402
from omunta import keys as K  # noqa: E402
from omunta.core import evidence as ev, pq  # noqa: E402
from omunta.core.codec import H, encode  # noqa: E402

TICK = os.sysconf("SC_CLK_TCK")


def proc_stats(pid):
    with open(f"/proc/{pid}/stat") as f:
        parts = f.read().rsplit(")", 1)[1].split()
    cpu = (int(parts[11]) + int(parts[12])) / TICK
    rss = 0
    with open(f"/proc/{pid}/status") as f:
        for line in f:
            if line.startswith("VmHWM:"):
                rss = int(line.split()[1])
    return cpu, rss


def dir_bytes(path):
    """All bytes in the node's directory (database, WAL, keys, logs)."""
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs)


def submit(lab, node, msg):
    req = Request(f"http://127.0.0.1:{lab.ports[node][1]}/v1/submit", data=encode(msg),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=10) as f:
        return json.load(f)


def browser_check(url, shots):
    """Drive the explorer with the preinstalled Node Playwright (tools/v25/browser_check.js)."""
    js = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_check.js")
    r = subprocess.run(["node", js, url, shots], capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        return {"error": r.stderr[-2000:]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="v25-secure")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots")
    ap.add_argument("--seconds", type=int, default=150)
    ap.add_argument("--base", type=int, default=23000)
    a = ap.parse_args(argv)
    root = tempfile.mkdtemp(prefix="v25-proc-")
    extra = ["--obligation-rounds", "6", "--evidence-window", "6", "--lock-rounds", "18"] \
        if a.profile == "v25-secure" else []
    extra += ["--qualification-min-rounds", "0", "--qualification-min-tasks", "0"]
    lab = Lab(os.path.join(root, "net"), a.base, 4, 2, a.profile, extra)
    out = {"profile": a.profile, "round_seconds": 2, "seconds": a.seconds, "processes": {}}
    explorer = None
    try:
        for n in lab.nodes:
            lab.start(n)
        t_start = time.time()
        lab.wait(lambda: lab.api(lab.nodes[-1], "status")["step"] >= 3, 90)
        time.sleep(max(0, a.seconds - (time.time() - t_start)))
        st = lab.api(lab.nodes[-1], "status")
        out["steps_before_proof"] = st["step"]
        # synthetic fraud proof by guardian r0-g3 for the latest certified step
        seat = "r0-g3"
        seed = K.read_key(os.path.join(lab.root, seat, "keys", "guardian.key"), "guardian")
        k = st["step"] - 1
        rec = lab.api(lab.nodes[-1], f"registry/step/{k}")["record"]
        vote = {f: rec["qc"][f] for f in ev.VOTE_FIELDS.split()}
        vote["phase"] = "commit"
        other = dict(vote, value=H(["synthetic-conflict", vote["value"]]))
        proof = ev.make(pq.public_key(seed), vote, pq.sign(seed, ev.message(vote)), other,
                        pq.sign(seed, ev.message(other)))
        op = pq.key_id(pq.public_key(seed))
        before = lab.api(lab.nodes[-1], f"guardian/{op}")
        t0 = time.time()
        out["submit"] = submit(lab, lab.nodes[-1], {"t": "evidence", "proof": proof})
        ok = lab.wait(lambda: all(lab.api(n, f"guardian/{op}")["status"] == "banned" for n in lab.nodes), 120)
        out["conviction_seconds"] = round(time.time() - t0, 2)
        out["convicted_everywhere"] = bool(ok)
        after = lab.api(lab.nodes[-1], f"guardian/{op}")
        out["locked_before"], out["penalty_after"] = before["locked"], after["penalty"]
        out["supply_conserved"] = all(lab.api(n, "supply")["conserved"] for n in lab.nodes)
        time.sleep(10)
        for n in lab.nodes:
            p = lab.procs[n]
            cpu, rss = proc_stats(p.pid)
            out["processes"][n] = {"cpu_seconds": round(cpu, 2), "peak_rss_kib": rss,
                                   "data_bytes": dir_bytes(os.path.join(lab.root, n))}
        econ = lab.api(lab.nodes[-1], "economics?gain=10000000")
        out["economics"] = {"status": econ["security"]["status"], "green": econ["security"]["green"],
                            "reserve": econ["reserve"], "R": econ["security"]["inputs"]["R"],
                            "results": {c: r["display"] for c, r in econ["security"]["results"].items()},
                            "history_points": len(econ["history"])}
        out["final_step"] = lab.api(lab.nodes[-1], "status")["step"]
        if a.shots:
            port = a.base + 900
            log = open(os.path.join(root, "explorer.log"), "w")
            explorer = subprocess.Popen([sys.executable, "-m", "omunta.explorer.server", "--node",
                                         f"http://127.0.0.1:{lab.ports[lab.nodes[-1]][1]}", "--port", str(port)],
                                        stdout=log, stderr=log)
            time.sleep(2)
            with open(a.out, "w") as f:      # keep process results even if the browser step fails
                json.dump(out, f, indent=1)
            out["browser"] = browser_check(f"http://127.0.0.1:{port}", a.shots)
    finally:
        if explorer is not None:
            explorer.terminate()
        lab.stop(*list(lab.procs))
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "economics"}, indent=1)[:3000])


if __name__ == "__main__":
    main()
