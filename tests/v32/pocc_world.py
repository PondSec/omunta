"""Registry harness for the profile ``v32-pocc`` (7 regions x 4 seats, real
ML-DSA signatures, real chiapos plots with k = 18 and lab-sized parameters)."""
from __future__ import annotations

from ocgp_world import World
from omunta.core import pq
from omunta.ocgp import pocc as PO
from omunta.research import space_tickets as T
from omunta.v32.pocc_prover import Prover, create_plot

MBIT = 1_000_000
# Lab values: S0 = one k = 18 plot, 5-round epochs, 3-epoch probation, cap 2 units.
LAB = dict(pocc_epoch_rounds=5, pocc_response_rounds=1, pocc_probation_epochs=3, pocc_availability_permille=1000,
           pocc_validity_epochs=2, pocc_s0_bytes=T.plot_bytes(18), pocc_b0_bps=5 * MBIT, pocc_min_k=18,
           pocc_challenges=16, pocc_min_proofs=4, pocc_unit_cap=2)


class Plots:
    """Creates and caches ticket-bound k = 18 plots in one directory."""

    def __init__(self, directory):
        self.dir = str(directory)
        self.seconds = []

    def ticket(self, n_plots=1, k=18):
        pub, seed = pq.keypair()
        paths = {}
        for i in range(n_plots):
            paths[i], sec = create_plot(self.dir, pub, i, k)
            self.seconds.append(sec)
        return {"pub": pub, "seed": seed, "prover": Prover(pub, paths)}


class PoccWorld(World):
    def __init__(self, *, profile="v32-pocc", **kw):
        values = {**LAB, **kw}
        if profile in ("v32-pocc-strict", "v32-pocc-units"):
            values["pocc_validity_epochs"] = kw.get("pocc_validity_epochs", 1)
        if profile == "v32-pocc-units":
            values["pocc_unit_cap"] = 1
        else:
            values.setdefault("cohort_rounds", 40)
        values.setdefault("admissions_per_election", 16)
        super().__init__((4,) * 7, full=0, profile=profile, **values)

    @property
    def book(self):
        return self.reg.s["ocgp"]["pocc"]

    def ticket_change(self, cid, ticket, group, plots=None, *, guardian_seed=None):
        s = self.reg.s
        plots = ticket["prover"].registration() if plots is None else plots
        msg = PO.ticket_message(self.chain, cid, s["head"], ticket["pub"], plots, group)
        g = guardian_seed if guardian_seed is not None else self.seed[cid]
        return {"kind": "pocc_ticket", "cred": cid, "ticket": ticket["pub"], "plots": plots, "group": group,
                "sigs": {"guardian": pq.sign(g, msg), "ticket": pq.sign(ticket["seed"], msg)}}

    def register(self, cid, ticket, group, *, settle=True):
        """Register a ticket. It counts from epoch + 2 (POCC-002d); with ``settle``
        one epoch boundary is passed, so the *next* opened epoch is the first
        counting one (as before the commit-reveal beacon)."""
        out = self.step(self.ticket_change(cid, ticket, group), with_round=False)
        if settle:
            self.to_epoch_open()
        return out

    def to_epoch_open(self):
        """Advance to the round at which a new PoCC epoch (beacon) opens."""
        self.step()
        while self.reg.s["rounds"] % self.reg.params.pocc_epoch_rounds:
            self.step()

    def space(self, cid, ticket, only=None, *, beacon=None, epoch=None):
        b = self.book
        return ticket["prover"].space_entries(cid, beacon or b["beacon"], epoch or b["epoch"],
                                              self.reg.params.pocc_challenges, only)

    def assigned(self, group):
        b = self.book
        return PO.prober_seats(self.chain, b["rand"]["value"], group, self.reg.config().eligible,
                               self.reg.params.pocc_probers)

    def probe(self, group, total_bps, members, *, reports=None):
        """Probe entry; by default every assigned prober reports ``total_bps``.
        ``reports``: {seat: total} to model missing, foreign or lying probers."""
        b = self.book
        cfg = self.reg.config()
        seeds = self.seat_seeds(cfg)
        mem = [[c, bps] for c, bps in sorted(members.items())]
        reports = reports if reports is not None else {s: total_bps for s in self.assigned(group)}
        out = []
        for seat, t in reports.items():
            msg = PO.probe_message(self.chain, b["epoch"], b["beacon"], group, t, mem)
            out.append([seat, t, pq.sign(seeds[seat], msg)])
        return {"group": group, "members": mem, "reports": out}

    def evidence(self, space=(), probes=()):
        return self.step({"kind": "pocc_epoch", "epoch": self.book["epoch"], "space": list(space),
                          "probes": list(probes)}, with_round=False)

    def honest_epoch(self, holders, *, bw=None, advance=True):
        """One epoch in which every holder (cid -> ticket) proves all plots and is
        probed alone in its own group at ``bw`` (default: units x B0). With
        ``advance`` the next epoch is opened first, else the open one is used."""
        if advance:
            self.to_epoch_open()
        space, probes = [], []
        for cid, t in sorted(holders.items()):
            space += self.space(cid, t)
            rate = bw if bw is not None else len(t["prover"].provers) * self.reg.params.pocc_b0_bps
            probes.append(self.probe(self.book["tickets"][cid]["group"], rate, {cid: rate}))
        self.evidence(space, probes)
