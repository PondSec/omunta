#!/usr/bin/env python3
"""SYBIL-001 / POCC-002: attack simulations against the ``v32-pocc`` rules.

Every number is labelled: MEASURED (run here), CONSENSUS (computed with the
consensus functions of ``omunta.ocgp.pocc`` / ``omunta.v32.pocc``), MODELLED
(Monte Carlo over an assumed population) or EXTERNAL (cited source).

Sections
1. identities   - splitting one operator's resources over many credentials (real lottery order())
2. lottery      - 28-seat AQ7 configurations: liveness block and >= 10 seats vs unit share,
                  best region placement for the attacker, network sizes 1k / 10k / 100k households
3. rotation     - the dynamic rotation simulator (capped-weighted, genesis cohort): burst vs patient
4. self_dealing - vault / service receipts give no units (no path into the PoCC history)
5. replot       - measured chiapos plot and proof times vs the response deadline, GPU source
6. uplink       - shared uplink, declared and undeclared groups (registry allocation)
7. switching    - rotating one uplink between identity sets, several probe windows
8. prober_cap   - how many units one global probe window can measure
9. operator     - advantage of large operators: seat share per unit share, cost to block
10. beacon      - POCC-002d: grinding the lottery seed (proposer choosing among parent heads, an
                  operator choosing which credentials stand, withholding reveals) old vs new rule

Run: python tools/v32/sybil_attacks.py [--quick] [--out research/v32/sybil/sybil.json]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from omunta.core import params as PR  # noqa: E402
from omunta.core.quorum import AQ7, Geometry  # noqa: E402
from omunta.ocgp import pocc as PO  # noqa: E402
from omunta.research import space_tickets as T  # noqa: E402
from omunta.research.rotation26 import Simulator  # noqa: E402
from omunta.v32 import pocc as LAB  # noqa: E402

P = PR.cooperative(300, profile="v32-pocc")
CAP = P.pocc_unit_cap
B0 = P.pocc_b0_bps
MBIT = 1_000_000
GIB = 1 << 30
# ASSUMED household mix of PoCC units (same as tools/v32/economics.py UNIT_MIX)
UNIT_MIX = [(1, 0.55), (2, 0.25), (4, 0.15), (8, 0.05)]
# ASSUMED mid prices (tools/v32/economics.py PRICES["mid"]) and professional discount
EUR_TIB_MONTH, EUR_MBIT_MONTH, WATTS, EUR_KWH = 4.0, 1.0, 5.0, 0.25
PRO_COST_FACTOR = 0.35
GPU_K32_SECONDS = (80, 90)     # EXTERNAL: chia.net 2023-01-21, RTX 3090 / 4070 Ti class GPU
GPU_SOURCE = "https://www.chia.net/2023/01/21/gpu-plotting-is-real-and-very-fast/"


def geometry(n=4):
    return Geometry(tuple((f"r{i}", tuple(f"r{i}s{j}" for j in range(n))) for i in range(7)), AQ7)


GEO = geometry()
GEOS = {4: GEO}
SEATS = 4
BLOCK_CACHE: dict = {}


def blocks(counts: tuple, n: int = SEATS) -> bool:
    """Liveness: do the honest seats fail the AQ7 quorum when the attacker
    holds ``counts[r]`` seats of region r (seats are symmetric within a region)?"""
    key = (n, counts)
    if key not in BLOCK_CACHE:
        if n not in GEOS:
            GEOS[n] = geometry(n)
        geo = GEOS[n]
        honest = [f"r{r}s{j}" for r in range(7) for j in range(counts[r], n)]
        BLOCK_CACHE[key] = not geo.satisfied(honest)
    return BLOCK_CACHE[key]


def households(n, rng):
    units, weights = zip(*UNIT_MIX)
    return rng.choice(units, size=n, p=weights)


def identities(units: int) -> list:
    """Split a resource holding into credentials at the household cap."""
    out = [CAP] * (units // CAP)
    if units % CAP:
        out.append(units % CAP)
    return out


# ------------------------------------------------------------------ 1
def section_identities(trials):
    """One region, 100 honest households; the attacker holds 40 units and
    tries different splits. CONSENSUS: draws use ocgp.pocc.order."""
    rng = np.random.default_rng(1)
    honest = {f"h{i}": int(u) for i, u in enumerate(households(100, rng))}
    H = sum(honest.values())
    rows = []
    for label, split in (("1 x 40 (capped to 10)", [min(40, CAP)]), ("4 x 10", [10] * 4),
                         ("8 x 5", [5] * 8), ("40 x 1", [1] * 40)):
        w = dict(honest)
        w.update({f"a{i}": u for i, u in enumerate(split)})
        A = sum(split)
        first = seats = 0
        for t in range(trials):
            o = PO.order("chain", f"seed-{t}", 1, "r0", w, limit=SEATS)
            first += o[0].startswith("a")
            seats += sum(c.startswith("a") for c in o)
        rows.append({"split": label, "identities": len(split), "counted_units": A,
                     "expected_first_seat": round(A / (A + H), 4),
                     "measured_first_seat": round(first / trials, 4),
                     "measured_seat_share_of_4": round(seats / (SEATS * trials), 4)})
    return {"label": "CONSENSUS (order) over MODELLED population", "honest_units": H, "trials": trials,
            "rows": rows,
            "finding": "Splitting never raises the expected seats above the unit share; a single credential "
                       "above the household cap loses the units above the cap."}


# ------------------------------------------------------------------ 2
def draw_counts(hw_regions, attacker_regions, rng, seats=SEATS):
    """One configuration: per region 4 seats by weighted draw without
    replacement (Efraimidis-Spirakis keys, equivalent in law to order())."""
    counts = []
    for hw, aw in zip(hw_regions, attacker_regions):
        w = np.concatenate([aw, hw]) if len(aw) else hw
        keys = np.log(rng.random(len(w))) / w
        top = np.argpartition(-keys, seats)[:seats] if len(w) > seats else np.arange(len(w))
        counts.append(int((top < len(aw)).sum()))
    return tuple(counts)


def section_lottery(sizes, shares, trials, per_region=SEATS):
    rng = np.random.default_rng(7 + per_region)
    if per_region not in GEOS:
        GEOS[per_region] = geometry(per_region)
    geo = GEOS[per_region]
    N = 7 * per_region
    out = []
    for n in sizes:
        hh = households(n, rng)
        region = rng.integers(0, 7, size=n)
        hw_regions = [hh[region == r].astype(float) for r in range(7)]
        H = int(hh.sum())
        for share in shares:
            A = int(round(share / (1 - share) * H))
            best = None
            for k in range(1, 8):                      # concentrate the attacker in k regions
                per = [A // k + (1 if r < A % k else 0) if r < k else 0 for r in range(7)]
                aw = [np.array(identities(u), dtype=float) for u in per]
                blk = ge10 = seats = 0
                for _ in range(trials):
                    c = draw_counts(hw_regions, aw, rng, per_region)
                    blk += blocks(c, per_region)
                    ge10 += sum(c) >= geo.min_conflict_keys()
                    seats += sum(c)
                row = {"regions": k, "p_liveness_block": blk / trials, "p_ge10_seats": ge10 / trials,
                       "seat_share": seats / (N * trials)}
                if best is None or (row["p_liveness_block"], row["p_ge10_seats"]) > (best["p_liveness_block"], best["p_ge10_seats"]):
                    best = row
                if k == 7:
                    spread = row
            out.append({"households": n, "honest_units": H, "attacker_share": share, "attacker_units": A,
                        "attacker_credentials": len(identities(A)),
                        "best_placement": best, "spread_over_7": spread})
    return {"label": f"MODELLED (independent weighted draw of all {N} seats; cohort cap ignored = patient attacker)",
            "seats": N, "trials": trials, "min_blocking_seats": geo.min_blocking_keys(),
            "min_conflict_seats": geo.min_conflict_keys(),
            "note": "p_ge10_seats counts configurations with at least min_conflict_seats attacker seats", "rows": out}


# ------------------------------------------------------------------ 3
def section_rotation(weeks, shares, seed=5):
    """Dynamic: rotation26 'capped-weighted' with genesis cohort on 7 x 4.
    Honest members arrive daily (1, 2 or 4 units); the attacker brings the
    same total units either as one burst in week 1 or one credential per week."""
    rows = []
    for share in shares:
        for mode in ("burst", "patient"):
            rng = random.Random(seed)
            sim = Simulator((4,) * 7, model="capped-weighted", cap=1, cohort_rounds=2016, interval=20,
                            seed=seed, genesis_cohort=True)
            honest_units = 0
            arrivals = {}
            for day in range(weeks * 7):
                e = day * 288 // 20 + 1
                u = rng.choice((1, 1, 2, 4))
                arrivals.setdefault(e, []).append((day % 7, 0, u))
                honest_units += u
            A = int(round(share / (1 - share) * honest_units))
            creds = identities(A)
            for i, u in enumerate(creds):
                e = 1 if mode == "burst" else 1 + (i % weeks) * 2016 // 20
                arrivals.setdefault(e, []).append((i % 7, 1, u))
            samples = []
            for e in range(1, weeks * 2016 // 20 + 1):
                for region, adv, u in arrivals.get(e, []):
                    sim.arrive(region, adversary=adv, capacity_units=u)
                sim.step()
                if e > weeks * 2016 // 40:                 # second half: steady state
                    samples.append(sim.adversary_seats())
            rows.append({"attacker_unit_share": share, "mode": mode, "credentials": len(creds),
                         "mean_seat_share": round(sum(samples) / (28 * len(samples)), 4),
                         "max_seats": max(samples),
                         "p_ge8_seats": round(sum(x >= 8 for x in samples) / len(samples), 4)})
    return {"label": "MODELLED (rotation26 capped-weighted, genesis cohort, k = 1, W = 1 week)",
            "weeks": weeks, "rows": rows,
            "note": "The attacker share counts admitted units only. Rotation k = 1 per region and election "
                    "and the cohort cap slow a burst; a patient attacker reaches its unit share."}


# ------------------------------------------------------------------ 4
def section_self_dealing():
    """No vault or service record enters PoCC: the lab registry records them,
    the consensus book has no field for them (ocgp/pocc.py)."""
    p = LAB.PoCCParams(probation_epochs=3, validity_epochs=1, availability_permille=1000)
    r = LAB.Registry(p)
    r.register("selfdealer", "r0")
    for _ in range(5):
        r.close_epoch([], [], vault=[{"pid": "selfdealer", "bytes": 10 ** 15}],
                      service=[{"pid": "selfdealer", "receipts": 10 ** 6}])
    book = PO.initial()
    return {"label": "CONSENSUS", "vault_bytes_recorded": r.participants["selfdealer"]["vault"],
            "service_receipts_recorded": r.participants["selfdealer"]["service"],
            "qualified_units": r.qualified_units("selfdealer"),
            "consensus_book_fields": sorted(book), "finding": "Self-dealt storage proofs and receipts give 0 units."}


# ------------------------------------------------------------------ 5
def section_replot(ks=(18, 19, 20)):
    from omunta.core import pq
    from omunta.v32.pocc_prover import Prover, create_plot
    rows = []
    with tempfile.TemporaryDirectory(prefix="omunta-replot-") as d:
        pub, _ = pq.keypair()
        for i, k in enumerate(ks):
            path, sec = create_plot(d, pub, i, k)
            pr = Prover(pub, {i: path})
            t0 = time.perf_counter()
            ent = pr.space_entries("x", "beacon", 1, P.pocc_challenges)
            prove = time.perf_counter() - t0
            rows.append({"k": k, "plot_bytes": os.path.getsize(path), "plot_seconds": round(sec, 2),
                         "proofs": len(ent[0]["proofs"]), "prove_16_challenges_seconds": round(prove, 4)})
    t20 = rows[-1]["plot_seconds"]
    k20 = rows[-1]["k"]
    k32_cpu = t20 * (32 * 2 ** 32) / (k20 * 2 ** k20)
    deadline = (P.pocc_response_rounds + 1) * P.round_seconds    # worst case: beacon step to deadline step
    gpu = sum(GPU_K32_SECONDS) / 2
    return {"label": "MEASURED (k 18-20, chiapos 2.0.12, 1 thread) + MODELLED extrapolation + EXTERNAL GPU time",
            "rows": rows, "k32_cpu_single_thread_seconds_extrapolated": round(k32_cpu),
            "deadline_seconds_normative": deadline, "gpu_k32_seconds_external": list(GPU_K32_SECONDS),
            "gpu_source": GPU_SOURCE,
            "fake_plots_per_gpu_per_epoch": int(deadline // gpu),
            "fake_bytes_per_gpu": int(deadline // gpu) * T.plot_bytes(32),
            "finding": "A CPU cannot recompute a k32 plot inside the deadline. One fast GPU can recompute about "
                       f"{int(deadline // gpu)} plots ({int(deadline // gpu) * T.plot_bytes(32) / GIB:.0f} GiB) per "
                       "epoch, i.e. replace that much disk; with 300 s rounds the deadline is at least one round. "
                       "Compressed plots were not measured."}


# ------------------------------------------------------------------ 6
def allocate(total_bps, claims):
    """Registry allocation of one probe record (ocgp.pocc.PoCC.epoch)."""
    lab = PO.lab_params(P)
    total = LAB.tolerated_total(total_bps, lab)
    claimed = sum(claims)
    return [c if claimed <= total else c * total // claimed for c in claims]


def section_uplink():
    U = 20 * MBIT
    rows = []
    for K in range(1, 9):
        declared = allocate(U, [B0] * K)
        # undeclared: K separate groups, measured in the same window; each flow gets ~U/K
        undeclared = [allocate(U // K, [B0])[0] for _ in range(K)]
        rows.append({"identities": K, "uplink_mbit": U // MBIT,
                     "units_declared_group": sum(LAB.capacity(10 ** 15, b, PO.lab_params(P)) for b in declared),
                     "units_separate_groups": sum(LAB.capacity(10 ** 15, b, PO.lab_params(P)) for b in undeclared),
                     "credited_mbit_declared": round(sum(declared) / MBIT, 3)})
    honest_max = U // B0
    return {"label": "CONSENSUS allocation; flow split U/K is the physical premise checked by the multi-process run",
            "rows": rows, "honest_units_for_uplink": honest_max,
            "max_overclaim": round(1000 / (1000 - P.pocc_probe_tolerance_permille) - 1, 4)}


# ------------------------------------------------------------------ 7
def section_switching():
    probation, permille, validity = P.pocc_probation_epochs, P.pocc_availability_permille, P.pocc_validity_epochs
    rows = []
    for G in (1, 2, 3, 5):
        hist = [[1 if (e % G) == g else 0 for e in range(probation)] for g in range(G)]
        q = [LAB.qualified_from_history(h, probation, permille, validity) for h in hist]
        rows.append({"identity_sets_sharing_one_unit": G, "qualified_units_total": sum(q)})
    need = -(-probation * permille // 1000)
    windows = []
    for W in (1, 2, 4, 8):
        windows.append({"probe_windows_per_epoch": W, "units_from_one_unit_uplink": W,
                        "note": "each window sees the full uplink; protocol uses W = 1"})
    return {"label": "CONSENSUS (qualified_from_history) + MODELLED windows", "rotation": rows,
            "availability_slack_amplification": round(probation / need, 4), "windows": windows}


# ------------------------------------------------------------------ 8
def section_prober_cap():
    rows = []
    for seats in (28, 56, 112):
        for gbit in (1, 10):
            rows.append({"prober_seats": seats, "prober_download_gbit": gbit,
                         "units_per_global_window": seats * gbit * 1000 * MBIT // B0})
    return {"label": "MODELLED (each group is measured by one seat; download is the limit)", "rows": rows,
            "households_at_mean_units": {k: int(r["units_per_global_window"] / (sum(u * w for u, w in UNIT_MIX)))
                                         for k, r in (("28x1G", rows[0]), ("28x10G", rows[1]))}}


# ------------------------------------------------------------------ 9
def unit_month_eur():
    storage = P.pocc_s0_bytes / (1 << 40) * EUR_TIB_MONTH
    upload = B0 / MBIT * EUR_MBIT_MONTH
    energy = WATTS * 24 * 30.44 / 1000 * EUR_KWH
    return storage + upload + energy


def section_operator(lottery):
    per_unit = unit_month_eur()
    rows = []
    by_n = {}
    for r in lottery["rows"]:
        by_n.setdefault(r["households"], []).append(r)
    for n, rs in sorted(by_n.items()):
        rs.sort(key=lambda r: r["attacker_share"])
        first = next((r for r in rs if r["best_placement"]["p_liveness_block"] >= 0.01), None)
        half = next((r for r in rs if r["best_placement"]["p_liveness_block"] >= 0.5), None)
        ratio = [round(r["spread_over_7"]["seat_share"] / r["attacker_share"], 3) for r in rs]
        rows.append({"households": n, "honest_units": rs[0]["honest_units"],
                     "seat_share_per_unit_share_spread": ratio,
                     "share_for_1pct_block": first and first["attacker_share"],
                     "units_for_1pct_block": first and first["attacker_units"],
                     "eur_month_pro_for_1pct_block": first and round(first["attacker_units"] * per_unit * PRO_COST_FACTOR),
                     "share_for_50pct_block": half and half["attacker_share"],
                     "honest_eur_month_total": round(rs[0]["honest_units"] * per_unit)})
    return {"label": "MODELLED (mid prices and professional factor from tools/v32/economics.py, ASSUMED)",
            "eur_per_unit_month_household": round(per_unit, 2), "pro_cost_factor": PRO_COST_FACTOR, "rows": rows,
            "douceur": "No rule here can tell one operator with many credentials from many operators. The "
                       "best possible property is proportionality: seats per unit share ~ 1. A professional "
                       "operator pays less per unit, so its seat share per euro is about 1/0.35 times a household's."}


# ------------------------------------------------------------------ 10
def _sequential_order(seed, weights, limit):
    """The pre-POCC-002d draw (r = H(...) mod W over the remaining set), kept
    here only to measure subset grinding against it."""
    rest = sorted((c, w) for c, w in weights.items() if w > 0)
    out, i = [], 0
    while rest and i < limit:
        r = int(PO.H([PO.D_DRAW, "chain", seed, 1, "r0", i]), 16) % sum(w for _, w in rest)
        for j, (c, w) in enumerate(rest):
            if r < w:
                out.append(c)
                del rest[j]
                break
            r -= w
        i += 1
    return out


def section_beacon(trials, choices=(1, 2, 4, 16, 64, 256)):
    """One region (4 seats), 100 modelled honest households, attacker with
    about 15 % of the units in 8 credentials. The attacker gets to pick the
    best of N seeds (proposer grinding the parent head: N = variants it can
    try; withholding t reveals: N = 2^t) or the best of the 2^m subsets of its
    m credentials that stand (old sequential draw vs new per-candidate keys).
    CONSENSUS draws (order and the old rule), MODELLED population."""
    rng = np.random.default_rng(10)
    honest = {f"h{i}": int(u) for i, u in enumerate(households(100, rng))}
    H = sum(honest.values())
    atk_units = max(1, round(0.15 / 0.85 * H))
    m = 8
    atk = {f"a{i}": atk_units // m + (1 if i < atk_units % m else 0) for i in range(m)}
    w = {**honest, **atk}
    share = atk_units / (atk_units + H)

    def seats(o):
        return sum(c.startswith("a") for c in o)

    rows = []
    for n in choices:
        tot = 0
        for t in range(trials):
            tot += max(seats(PO.order("chain", f"s{t}-{j}", 1, "r0", w, limit=SEATS)) for j in range(n))
        rows.append({"seeds_to_choose_from": n, "withheld_reveals_equivalent": round(math.log2(n), 2),
                     "attacker_seats_of_4": round(tot / trials, 3)})
    subsets = []
    for label, fn in (("old sequential draw", lambda seed, ww: _sequential_order(seed, ww, SEATS)),
                      ("new per-candidate keys", lambda seed, ww: PO.order("chain", seed, 1, "r0", ww, limit=SEATS))):
        base = best = 0
        for t in range(trials // 4):
            seed = f"x{t}"
            base += seats(fn(seed, w))
            b = 0
            for mask in range(1, 1 << m):
                ww = {**honest, **{c: u for j, (c, u) in enumerate(sorted(atk.items())) if mask >> j & 1}}
                b = max(b, seats(fn(seed, ww)))
            best += b
        k = trials // 4
        subsets.append({"rule": label, "all_stand": round(base / k, 3), "best_subset": round(best / k, 3)})
    return {"label": "CONSENSUS draws over MODELLED population", "trials": trials, "attacker_unit_share": round(share, 4),
            "fair_seats_of_4": round(SEATS * share, 3), "best_of_n_seeds": rows, "subset_grinding": subsets,
            "finding": "Before POCC-002d the seed was the snapshot root, which contains the parent head: the "
                       "proposer of that step can try many variants (best-of-N row with large N). Now the seed is "
                       "the commit-reveal value; only withholding reveals is left (N = 2^t for t colluding "
                       "committed seats, visible). With per-candidate keys, choosing which own credentials stand "
                       "no longer helps."}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "research" / "v32" / "sybil" / "sybil.json"))
    a = ap.parse_args(argv)
    q = a.quick
    t0 = time.time()
    lottery = section_lottery((1000,) if q else (1000, 10_000, 100_000),
                              (0.1, 0.25) if q else (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.33, 0.40, 0.50),
                              200 if q else 2000)
    res = {
        "profile": P.profile, "params": {k: v for k, v in P.wire().items() if k.startswith("pocc_")},
        "identities": section_identities(300 if q else 3000),
        "lottery": lottery,
        "rotation": section_rotation(8 if q else 104, (0.1,) if q else (0.10, 0.25, 0.33)),
        "self_dealing": section_self_dealing(),
        "replot": section_replot((18,) if q else (18, 19, 20)),
        "uplink": section_uplink(),
        "switching": section_switching(),
        "prober_cap": section_prober_cap(),
        "beacon": section_beacon(200 if q else 500, (1, 2, 4) if q else (1, 2, 4, 16, 64)),
    }
    res["operator"] = section_operator(lottery)
    shares_big = (0.1, 0.25) if q else (0.10, 0.15, 0.20, 0.25, 0.30)
    res["lottery_larger"] = [section_lottery((10_000,), shares_big, 100 if q else 1000, n) for n in ((8,) if q else (8, 16))]
    res["seconds"] = round(time.time() - t0, 1)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    print(f"written {out} in {res['seconds']} s")
    return res


if __name__ == "__main__":
    main()
