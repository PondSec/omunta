"""Proof of Continuous Capacity (PoCC), v0.32 isolated research profile ``v32-pocc-lab``.

PoCC asks whether *simultaneously* bound storage and upload capacity, proven
continuously over a probation period, can serve as a resource-based admission
basis for guardian candidacy without a coin deposit. It is a research draft;
docs/v32/aq7/POCC.md separates what is proven, measured, modelled and assumed.

Capacity of a participant (integer units):

    C(S, B) = min(floor(S / S0), floor(B / B0))

* S counts only **cryptographically bound space**: chiapos proof-of-space
  plots whose plot id is bound to the participant's ticket key (v0.31,
  ``research/space_tickets``) with k >= ``min_k``. Ordinary vault storage
  (user files with storage proofs) is useful service but is **not** counted:
  a storage proof over self-supplied data can be made cheaply (self-dealing,
  docs/v31/SYBIL_UND_SPEICHER.md) and is therefore no Sybil resource.
* B counts only upload capacity measured in a **concurrent** probe window:
  every unit a participant claims, and every participant that declared the
  same uplink group, is probed in the same window, so one uplink cannot be
  presented several times one after another. B is a measurement by assigned
  probers (attestation), not a cryptographic proof (ASSUMED honest-majority
  of probers per window).
* Units are exclusive: a plot id is counted for exactly one unit per epoch
  (global index), a probe slot counts once.
* Proofs expire after ``validity_epochs``. Qualification needs at least
  ``probation_epochs`` epochs of history and an availability of at least
  ``availability_permille`` over the probation window. A lapse restarts
  nothing silently: the record is visible and qualification resumes only when
  the window condition holds again.

Non-amplification (Satz P1, docs/v32/aq7/MATHEMATICAL_PROOFS.md):
``sum_i C(S_i, B_i) <= C(sum S_i, sum B_i)``. Splitting resources over keys
never yields more units. This says nothing about whether two identities are
two people (they need not be); it only bounds what a fixed physical resource
can claim.

PoCC confers no vote weight: each qualified unit is one candidacy entry; a
seat drawn from it is one equal seat. No OMT is required or counted.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from ..core.codec import H, hexstr, integer, require
from ..research import space_tickets as T

DOMAIN = "OMUNTA/v0.32/pocc"
PROFILE = "v32-pocc-lab"   # lab-only; not a genesis profile, no node can enable it
GIB = 1 << 30
MBIT = 1_000_000


def plot_bytes(k: int) -> int:
    """Uncompressed chiapos plot size model (same formula as v0.31)."""
    return int(0.762 * k * (1 << k))


@dataclass(frozen=True)
class PoCCParams:
    s0_bytes: int = 64 * GIB
    b0_bps: int = 5 * MBIT
    availability_permille: int = 980
    probation_epochs: int = 180            # one epoch = one day
    validity_epochs: int = 2
    min_k: int = 32
    challenges: int = 16
    min_proofs_per_plot: int = 4
    probe_seconds: int = 20                # measured window T
    probe_lead_seconds: int = 4            # lead-in L before T: absorbs RTT <= 600 ms and TCP slow start
    probe_tolerance_permille: int = 30     # accepted shortfall of a group's measured total

    def __post_init__(self):
        require(integer(self.s0_bytes, 1) and integer(self.b0_bps, 1), "S0/B0")
        require(integer(self.availability_permille, 0, 1000) and integer(self.probation_epochs, 1, 10_000)
                and integer(self.validity_epochs, 1, 1000), "availability/probation/validity")
        require(integer(self.min_k, 18, 50) and integer(self.challenges, 1, 1024)
                and integer(self.min_proofs_per_plot, 0, 1024) and integer(self.probe_seconds, 1, 3600), "proof params")
        require(integer(self.probe_lead_seconds, 0, 600) and integer(self.probe_tolerance_permille, 0, 200),
                "probe lead-in/tolerance")

    def wire(self) -> dict:
        return asdict(self)

    def compatibility(self) -> dict:
        """Can S0 be filled with plots of the admitted size? (v0.31 floor k >= 32)."""
        ks = [k for k in range(self.min_k, 40) if plot_bytes(k) <= self.s0_bytes]
        best = max(ks) if ks else None
        return {"s0_gib": self.s0_bytes / GIB, "min_k": self.min_k,
                "k32_plot_gib": plot_bytes(32) / GIB, "largest_k_fitting": best,
                "plots_per_unit": 0 if best is None else self.s0_bytes // plot_bytes(best),
                "bound_bytes_per_unit": 0 if best is None else (self.s0_bytes // plot_bytes(best)) * plot_bytes(best),
                "compatible": best is not None}


def probe_bytes(p: PoCCParams) -> int:
    """Bytes one unit streams per probe: B0 over lead-in plus window (15 MB with the defaults)."""
    return p.b0_bps * (p.probe_lead_seconds + p.probe_seconds) // 8


def window_bps(bytes_in_window: int, p: PoCCParams) -> int:
    """Credited rate of a stream: only bytes that ARRIVED inside [t0 + L, t0 + L + T]
    count (POCC-001 windowed probe, tools/v32/pocc_probe_window.py). The arrival
    rate is bounded by the bottleneck uplink, so the lead-in adds no over-claim."""
    require(integer(bytes_in_window), "window bytes")
    return bytes_in_window * 8 // p.probe_seconds


def tolerated_total(total_bps: int, p: PoCCParams) -> int:
    """A group's measured total plus the accepted shortfall. Measured worst honest
    shortfall: 2.1 % (4 flows behind one uplink at exactly n * B0, RTT up to 600 ms);
    30 permille keeps about one percentage point of margin and limits the
    over-claim to 1000 / 970 - 1 = 3.1 % (docs/v32/aq7/POCC.md)."""
    return total_bps * 1000 // (1000 - p.probe_tolerance_permille)


def capacity(S: int, B: int, p: PoCCParams) -> int:
    require(integer(S) and integer(B), "resources")
    return min(S // p.s0_bytes, B // p.b0_bps)


def qualified_from_history(hist: list, probation: int, permille: int, validity: int) -> int:
    """Continuous capacity: the largest c such that at least ``ceil(probation *
    permille / 1000)`` of the last ``probation`` epochs had >= c units, capped by
    the best unit count of the last ``validity`` epochs (current proofs). 0 if the
    history is shorter than the probation period or all current proofs lapsed.
    Shared by the lab registry and the consensus path (``ocgp/pocc.py``)."""
    if len(hist) < probation:
        return 0
    window = hist[-probation:]
    recent = hist[-validity:]
    if all(u == 0 for u in recent):
        return 0                                       # proofs expired
    need = -(-probation * permille // 1000)            # ceil
    best = 0
    for c in sorted(set(window), reverse=True):
        if c > 0 and sum(u >= c for u in window) >= need:
            best = c
            break
    return min(best, max(recent))


# ------------------------------------------------------------------ registry
KINDS = ("space", "vault", "service")


class Registry:
    """Deterministic PoCC state (replicated by every full node).

    Inputs per epoch are *verified* evidence records (the chiapos and probe
    verification happens before, see ``tools/v32/pocc_lab.py``):

    * ``space``:  {"pid", "plot_id", "k"[, "index"]} - a plot of participant pid passed the epoch challenges.
      If the participant registered a ticket key, the record must carry the plot
      ``index`` and ``plot_id`` must equal ``space_tickets.plot_id(ticket_pub, index)``;
      otherwise the record is ignored and claims no ownership (POCC-001: a foreign
      plot id can neither be counted nor squatted by another participant).
    * ``probe``:  {"group", "total_bps", "members": {pid: bps}} - one concurrent probe window
    * ``vault``:  {"pid", "bytes"} - ordinary storage service (recorded, not counted)
    * ``service``: {"pid", "receipts"} - useful work receipts (recorded, not counted as capacity)
    """

    def __init__(self, params: PoCCParams):
        self.p = params
        self.epoch = 0
        self.participants: dict = {}          # pid -> {"region", "history": [units per epoch], "joined"}
        self.plot_owner: dict = {}            # plot_id -> pid (exclusive, permanent binding)
        self.last_units: dict = {}
        self.log: list = []

    def register(self, pid: str, region: str, ticket_pub: str | None = None) -> None:
        require(type(pid) is str and 1 <= len(pid) <= 64 and pid not in self.participants, "participant id")
        require(type(region) is str and len(region) <= 32, "region")
        require(ticket_pub is None or (type(ticket_pub) is str and 0 < len(ticket_pub) <= 8192), "ticket key")
        self.participants[pid] = {"region": region, "history": [], "joined": self.epoch, "vault": 0, "service": 0}
        if ticket_pub is not None:
            self.participants[pid]["ticket"] = ticket_pub

    def bound_to(self, pid: str, plot: str, index) -> bool:
        """Plot id derived from the participant's registered ticket key (if any)."""
        pub = self.participants[pid].get("ticket")
        if pub is None:
            return True                                   # legacy record: binding checked upstream only
        return integer(index, 0, 1 << 20) and T.plot_id(pub, index).hex() == plot

    def close_epoch(self, space: list, probes: list, vault=(), service=()) -> dict:
        """Apply one epoch of verified evidence. Returns {pid: units}."""
        self.epoch += 1
        bound: dict = {}
        used_plots = set()
        for ev in space:
            pid, plot, k = ev["pid"], ev["plot_id"], ev["k"]
            require(pid in self.participants and hexstr(plot, 32) and integer(k), "space evidence")
            if k < self.p.min_k:
                continue                                   # below admitted plot size: not counted
            if not self.bound_to(pid, plot, ev.get("index")):
                continue                                   # foreign or unbound plot id: no count, no ownership
            owner = self.plot_owner.setdefault(plot, pid)
            if owner != pid or plot in used_plots:
                continue                                   # exclusive binding: a plot counts once, for one owner
            used_plots.add(plot)
            bound[pid] = bound.get(pid, 0) + plot_bytes(k)
        # concurrent probes: one record per probe window and uplink group. All members
        # are measured at the same time; the credited bandwidths of the members can
        # never exceed the measured group total plus the tolerance (scaled down
        # proportionally). The tolerance is applied per group, not per member,
        # because flows behind one uplink do not share it evenly.
        bw: dict = {}
        for ev in probes:
            require(type(ev) is dict and integer(ev.get("total_bps")) and type(ev.get("members")) is dict, "probe evidence")
            mem = ev["members"]
            require(all(pid in self.participants and integer(b) for pid, b in mem.items()), "probe members")
            claimed = sum(mem.values())
            total = tolerated_total(ev["total_bps"], self.p)
            for pid in sorted(mem):
                b = mem[pid] if claimed <= total else mem[pid] * total // claimed
                require(pid not in bw, "participant probed twice in one epoch")
                bw[pid] = b
        for ev in vault:
            self.participants[ev["pid"]]["vault"] += ev["bytes"]
        for ev in service:
            self.participants[ev["pid"]]["service"] += ev["receipts"]
        units = {}
        for pid, d in self.participants.items():
            u = capacity(bound.get(pid, 0), bw.get(pid, 0), self.p)
            d["history"].append(u)
            units[pid] = u
        self.last_units = units
        self.log.append(H([DOMAIN, "epoch", self.epoch, sorted(units.items())]))
        return units

    def qualified_units(self, pid: str) -> int:
        """Units for which the participant is qualified now (see ``qualified_from_history``)."""
        p = self.p
        return qualified_from_history(self.participants[pid]["history"], p.probation_epochs,
                                      p.availability_permille, p.validity_epochs)

    def qualified_per_region(self, regions: list) -> list:
        out = {r: 0 for r in regions}
        for pid, d in self.participants.items():
            if d["region"] in out:
                out[d["region"]] += self.qualified_units(pid)
        return [out[r] for r in regions]

    def candidates(self, keys: dict) -> list:
        """Committed candidate list: one entry per qualified unit (id pid#j)."""
        out = []
        for pid in sorted(self.participants):
            q = self.qualified_units(pid)
            for j in range(q):
                out.append({"id": f"{pid}#{j}", "region": self.participants[pid]["region"],
                            "key": keys[pid], "admitted": self.participants[pid]["joined"]})
        return out

    def state_root(self) -> str:
        return H([DOMAIN, "state", self.epoch, sorted((k, v["region"], v["history"]) for k, v in self.participants.items()),
                  sorted(self.plot_owner.items())])


# ------------------------------------------------------------- analysis
def honest_qualification_probability(p_epoch_fail: float, P: int, permille: int) -> float:
    """P(an honest participant with independent per-epoch failure probability
    reaches the availability threshold) - binomial, exact summation."""
    import math
    need = -(-P * permille // 1000)
    allowed_fail = P - need
    return sum(math.comb(P, j) * p_epoch_fail ** j * (1 - p_epoch_fail) ** (P - j) for j in range(allowed_fail + 1))


def epoch_fail_probability(plots: int, challenges: int, min_proofs_per_plot: int) -> float:
    """A plot answers ~Poisson(1) proofs per challenge (chiapos). Each plot must
    return >= min_proofs over `challenges` challenges; the unit fails if any plot fails."""
    import math
    lam = challenges
    one = sum(math.exp(-lam) * lam ** j / math.factorial(j) for j in range(min_proofs_per_plot))
    return 1 - (1 - one) ** plots
