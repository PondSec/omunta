"""PERF-001a. Linux, single process, fixed AQ7 geometry and disposable SQLite state."""
import argparse
import json
import math
import platform
import resource
import sys
import tempfile
import time
from pathlib import Path


def summary(samples):
    ordered = sorted(samples)
    return {f"p{p}": ordered[math.ceil(p * len(samples) / 100) - 1] for p in (50, 95, 99)}


def run(root, seats, rounds):
    sys.path[:0] = [str(root / "src"), str(root / "tests/v32")]
    from epoch_lab import Lab
    from omunta.core import pq
    from omunta.core.codec import encode

    elapsed, sizes = [], []
    with tempfile.TemporaryDirectory(prefix="omunta-perf-") as work:
        lab = Lab(seats // 7, max_candidates_per_region=seats // 7, workdir=work)
        try:
            lab.step()  # Open journals and initialise the provider before sampling.
            cpu = time.process_time()
            for height in range(2, rounds + 2):
                start = time.perf_counter_ns()
                _, cert = lab.step()
                elapsed.append((time.perf_counter_ns() - start) / 1e6)
                if lab.node.height != height or len(cert) != seats:
                    raise RuntimeError("incomplete finality round")
                sizes.append(len(encode(cert)))
            cpu = time.process_time() - cpu
        finally:
            lab.node.db.close()
            for guardian in lab.guardians.values():
                guardian.journal.db.close()
    return dict(python=platform.python_version(), provider=pq.info(), seats=seats, rounds=rounds,
                warmup=1, finality_ms=summary(elapsed), certificate_bytes=summary(sizes),
                cpu_seconds=cpu, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                network_bytes=None, samples_ms=elapsed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--seats", type=int, choices=(28, 56, 84), default=28)
    parser.add_argument("--rounds", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 500:
        parser.error("expected 1 to 500 measured rounds")
    for kind, cap in [(resource.RLIMIT_CPU, 180), (resource.RLIMIT_AS, 2 * 1024**3)]:
        soft, hard = resource.getrlimit(kind)
        resource.setrlimit(kind, (cap if soft == resource.RLIM_INFINITY else min(cap, soft), hard))
    print(json.dumps(run(args.root.resolve(), args.seats, args.rounds)))
