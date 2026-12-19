"""POCC-002c. Local challenge-to-verified-proof timings, never consensus time."""
import argparse
import json
import secrets
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from omunta.core import params, pq
from omunta.ocgp.pocc import _verify_plot
from omunta.research.space_tickets import plot_id
from omunta.v32.pocc_prover import Prover, create_plot


def measure(path, ticket, index, repeats, compressed=False):
    p = params.cooperative(300, profile="v32-pocc")
    prover = Prover(ticket, {index: str(path)})
    plot = prover.provers[index]
    if bytes(plot.get_id()) != plot_id(ticket, index):
        raise ValueError("plot does not belong to this ticket")
    level, k = plot.get_compression_level(), plot.get_size()
    if compressed and (level <= 0 or k != 32):
        raise ValueError("expected a compressed k32 plot")
    rows = []
    for epoch in range(1, repeats + 1):
        beacon = secrets.token_hex(32)
        start = time.perf_counter_ns()
        entries = prover.space_entries("lab", beacon, epoch, p.pocc_challenges)
        produced = time.perf_counter_ns()
        count = _verify_plot(beacon, epoch, ticket, index, k, entries[0]["proofs"], p)
        end = time.perf_counter_ns()
        margin = p.pocc_probe_seconds * 10**9 - (end - start)
        rows.append(dict(epoch=epoch, beacon=beacon, valid=count, prove_ns=produced - start,
                         verify_ns=end - produced, margin_ns=margin,
                         passed=count >= p.pocc_min_proofs and margin >= 0))
    return dict(chiapos=version("chiapos"), k=k, compression=level, bytes=path.stat().st_size,
                window_s=p.pocc_probe_seconds, challenges=p.pocc_challenges, required=p.pocc_min_proofs,
                passed=sum(r["passed"] for r in rows), samples=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", type=Path)
    parser.add_argument("--ticket", help="public ticket key in hex")
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--compressed-k32", action="store_true")
    parser.add_argument("--repeat", type=int, default=20)
    a = parser.parse_args()
    if a.repeat < 1 or a.index < 0 or bool(a.plot) != bool(a.ticket) or (a.compressed_k32 and not a.plot):
        parser.error("use positive repeats, nonnegative index and supply plot and public ticket together")
    if a.ticket and not pq.valid_public(a.ticket):
        parser.error("expected a valid public ticket key")
    with tempfile.TemporaryDirectory() as directory:
        path, ticket = a.plot, a.ticket
        if not path:
            ticket, _ = pq.keypair()
            path = Path(create_plot(directory, ticket, a.index, 18)[0])
        result = measure(path, ticket, a.index, a.repeat, a.compressed_k32)
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] == a.repeat else 1


if __name__ == "__main__":
    raise SystemExit(main())
