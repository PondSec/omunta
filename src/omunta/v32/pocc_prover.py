"""Prover side of the ``v32-pocc`` profile: plotting and epoch proofs (lab helper).

Plots are created with chiapos in a child process (chiapos changes the
process's RLIMIT_NOFILE), with the plot id bound to the ticket key
(``space_tickets.plot_id``). ``space_entries`` produces the ``space`` part of
a ``pocc_epoch`` change exactly as ``ocgp.pocc`` verifies it.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
import warnings

from ..research import space_tickets as T

_PLOT = """
import sys
import chiapos
d, name, k, plot_id = sys.argv[1:]
chiapos.DiskPlotter().create_plot_disk(d, d, d, name, int(k), bytes(48), bytes.fromhex(plot_id), 200, 32, 2000, 2, False)
"""


def create_plot(directory: str, ticket_pub: str, index: int, k: int = 18) -> tuple:
    """Create one plot bound to ``ticket_pub``; returns (path, seconds)."""
    name = f"t{T.plot_id(ticket_pub, index).hex()[:16]}-{index}-k{k}.plot"
    path = os.path.join(directory, name)
    t0 = time.perf_counter()
    if not os.path.exists(path):
        subprocess.run([sys.executable, "-c", _PLOT, directory, name, str(k), T.plot_id(ticket_pub, index).hex()],
                       check=True, capture_output=True)
    return path, time.perf_counter() - t0


class Prover:
    """Holds the plots of one ticket: {index: path}."""

    def __init__(self, ticket_pub: str, plots: dict):
        from chiapos import DiskProver
        self.paths = dict(plots)
        self.pub = ticket_pub
        self.provers = {i: DiskProver(p) for i, p in plots.items()}
        for i, pr in self.provers.items():
            if bytes(pr.get_id()) != T.plot_id(ticket_pub, i):
                raise ValueError("plot not bound to this ticket")

    def registration(self) -> list:
        return [[i, self.provers[i].get_size()] for i in sorted(self.provers)]

    def space_entries(self, cid: str, beacon: str, epoch: int, challenges: int, only=None) -> list:
        out = []
        for i in sorted(self.provers):
            if only is not None and i not in only:
                continue
            pr = self.provers[i]
            proofs = []
            for j, ch in enumerate(T.epoch_challenges(beacon, self.pub, i, epoch, challenges)):
                try:
                    qualities = pr.get_qualities_for_challenge(ch)
                except RuntimeError as exc:
                    # chiapos can request a full block across EOF on small lab plots.
                    # Never synthesize a proof or renumber the remaining challenges.
                    match = re.fullmatch(r"badbit or failbit after reading size 9998 at position ([0-9]+)", str(exc))
                    if not match or pr.get_size() != 18:
                        raise
                    offset = int(match[1])
                    if not offset < os.path.getsize(self.paths[i]) < offset + 9998:
                        raise
                    warnings.warn(f"k18 plot {i}, challenge {j} omitted: {exc}", RuntimeWarning)
                    continue
                for x in range(len(qualities)):
                    proofs.append([j, bytes(pr.get_full_proof(ch, x)).hex()])
            out.append({"cred": cid, "index": i, "proofs": proofs[:4 * challenges]})
        return out
