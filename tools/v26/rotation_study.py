"""Guardian rotation study v0.26: models A-F, block attacks, 30-year runs (SIMULATION + EXACT).

Experiments (each writes one JSON section; reproduction command below):

* ``fifo``     – Model A in closed form (term, waiting, cycle, block
                 concentration) for every study size and pool, plus a check
                 of the closed form against the simulator.
* ``block``    – coordinated block attack: a group of credentials applies in
                 one burst (admitted at full capacity, consecutive), honest
                 members arrive continuously; maximal simultaneous seats of
                 the group per model A, B, C (3 seeds), D, F.
* ``thirty``   – 30 years of elections (157,788 at 300 s / 20 rounds) for
                 models A, D, F (B and C: 5 years, P <= 1,000, because they
                 touch the whole candidate list in every election): i.i.d.
                 15 % random-share label, a coordinated campaign of n
                 credentials every 5 years, turnover (mean stay 5 years),
                 waiting times, tenure fairness, cohort and founder
                 concentration.
* ``dynamics`` – growing and shrinking populations (16, 64, 202 seats).

Cohort parameters: 2,016 rounds per cohort (7 days), cap
``selection.recommended_cap(min_blocking)``. Deterministic for fixed seeds.

    python tools/v26/rotation_study.py --out research/v26/rotation-study.json --jobs 4
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta.ocgp import selection as SEL  # noqa: E402
from omunta.research import rotation26 as RS  # noqa: E402
from omunta.research.geom26 import STUDY_SIZES, Geo, study_geometry  # noqa: E402

W = 2016
EPY = 365.25 * 288 / 20            # elections per year (5,259.6)
E30 = int(30 * EPY)                # 157,788
POPS = (28, 56, 100, 500, 1000, 10_000, 100_000, 1_000_000)


def geo_of(n):
    g = study_geometry(n)
    return g, SEL.recommended_cap(g.min_blocking)


def predicates(g: Geo, per_region):
    tot = sum(per_region)
    block = tot >= g.n - g.flat + 1 or sum(b >= n - q + 1 for b, n, q in zip(per_region, g.sizes, g.local)) >= g.m - g.regional + 1
    control = tot >= g.flat and sum(b >= q for b, q in zip(per_region, g.local)) >= g.regional
    return block, tot >= g.min_conflict, control


# ------------------------------------------------------------------ FIFO exact
def fifo_exact():
    rows = []
    for n in STUDY_SIZES:
        g, _ = geo_of(n)
        for P in POPS:
            M = n + P                      # founders + pool
            if P < g.m:                    # pool smaller than the region count
                continue
            regions = []
            for n_r in g.sizes:
                M_r = round(M * n_r / n)
                k = 1
                regions.append({"seats": n_r, "pool": M_r, "term_elections": n_r // k,
                                "wait_between_mandates_elections": max(0, M_r - n_r) // k,
                                "cycle_elections": M_r // math.gcd(M_r, k), "tenure_share": f"{n_r}/{M_r}",
                                "max_block_concurrency": f"min(b_r, {n_r})"})
            worst_wait = max(r["wait_between_mandates_elections"] for r in regions)
            rows.append({"seats": n, "sizes": list(g.sizes), "population": P, "regions": regions,
                         "max_wait_elections": worst_wait, "max_wait_days": round(worst_wait * 20 * 300 / 86400, 2),
                         "term_days": round(g.sizes[0] * 20 * 300 / 86400, 3),
                         "block_full_capture": "a block of n_r consecutive credentials per region holds every seat"})
    return rows


def fifo_check():
    """Simulator agrees with the closed form (term, waiting, equal tenure)."""
    out = []
    for sizes, P in (((4,), 12), ((4, 4, 4, 4), 48), ((7,), 30)):
        sim = RS.Simulator(sizes, model="A", cap=1, cohort_rounds=W)
        for i in range(P):
            sim.arrive(i % len(sizes))
        for _ in range(P + 10):
            sim.step()
        start = sim.e
        cyc = (P // len(sizes) + sizes[0])
        for _ in range(cyc * 4):
            sim.step()
        ten = [sim.tenure(c) for c in range(len(sim.members))]
        out.append({"sizes": list(sizes), "pool": P, "elections": sim.e,
                    "tenure_min_max_after_warmup": [min(ten), max(ten)],
                    "closed_form_share": f"{sizes[0]}/{P // len(sizes) + sizes[0]}"})
    return out


# ------------------------------------------------------------------ block attacks
def run_block(args):
    n, P, model, b_kind, seed, adm = args
    g, cap = geo_of(n)
    m = g.m
    t0 = time.process_time()
    sim = RS.Simulator(g.sizes, model=model, cap=cap, cohort_rounds=W, admissions=adm, seed=seed)
    hist_elections = int(2 * EPY)
    rho = P / (m * hist_elections)
    acc = [0.0] * m
    if b_kind == "full":
        block = list(g.sizes)
    else:                              # targeted: just enough to block (regional or flat)
        need = [n_r - q + 1 for n_r, q in zip(g.sizes, g.local)]
        k_reg = m - g.regional + 1
        block = [need[i] if i < k_reg else 0 for i in range(m)]
        if sum(block) > g.n - g.flat + 1:
            block = [math.ceil((g.n - g.flat + 1) * n_r / n) for n_r in g.sizes]
    horizon = hist_elections + 3 * (P // m + max(block)) + 400
    maxadv, first_block, first_conf, block_el, peak_region = 0, None, None, 0, None
    for e in range(1, horizon + 1):
        for r in range(m):
            acc[r] += rho
            while acc[r] >= 1:
                acc[r] -= 1
                sim.arrive(r, 0)
        if e == hist_elections:
            for r in range(m):
                for _ in range(block[r]):
                    sim.arrive(r, 2)
        sim.step()
        cr = sim.camp_region
        a = sum(cr)
        if a > maxadv:
            maxadv, peak_region = a, list(cr)
        b, c, _ = predicates(g, cr)
        if b:
            block_el += 1
            first_block = first_block or e - hist_elections
        if c and first_conf is None:
            first_conf = e - hist_elections
    return {"seats": n, "population": P, "model": model, "block": b_kind, "block_sizes": block, "seed": seed,
            "admissions_per_region_election": adm,
            "cap": cap, "cohort_rounds": W, "max_concurrent": maxadv, "peak_per_region": peak_region,
            "min_blocking": g.min_blocking, "min_conflict": g.min_conflict,
            "elections_block_possible": block_el, "first_block_after": first_block,
            "first_conflict_nc_after": first_conf, "elections": horizon,
            "k1_bound": SEL.max_seats_for_span((sum(block) // m + 1) * 20, W, cap) if model == "F" else None,
            "cpu_s": round(time.process_time() - t0, 2)}


# ------------------------------------------------------------------ 30 years
def run_thirty(args):
    n, P, model, years, seed = args
    g, cap = geo_of(n)
    m = g.m
    t0 = time.process_time()
    elections = int(years * EPY)
    a = 1 if P <= 10_000 else 16
    sim = RS.Simulator(g.sizes, model=model, cap=cap, cohort_rounds=W, admissions=a, seed=seed)
    import random
    rng = random.Random(seed * 7919 + n)
    stay_mean = 5 * EPY
    # initial population arrives during year 1, afterwards replacement of departures
    init_el = int(EPY)
    rho0 = P / (m * init_el)
    rho = P / (m * stay_mean)
    acc = [0.0] * m
    camp_every = int(5 * EPY)
    stats = {"block": 0, "conflict_nc": 0, "control": 0, "rand_block": 0, "rand_conflict_nc": 0, "rand_control": 0}
    max_camp, max_rand, max_cohort, founder_trace, cohort_trace = 0, 0, 0, {}, []
    for e in range(1, elections + 1):
        rate = rho0 if e <= init_el else rho
        for r in range(m):
            acc[r] += rate
            while acc[r] >= 1:
                acc[r] -= 1
                stay = max(1, int(rng.expovariate(1 / stay_mean)))
                sim.arrive(r, 1 if rng.random() < 0.15 else 0, stay=stay)
        if e % camp_every == 0:
            for r in range(m):
                for _ in range(g.sizes[r]):
                    sim.arrive(r, 2, stay=int(2 * EPY))
        sim.step()
        cr, ar = sim.camp_region, sim.adv_region
        max_camp = max(max_camp, sum(cr))
        max_rand = max(max_rand, sum(ar))
        b, c, k = predicates(g, cr)
        stats["block"] += b
        stats["conflict_nc"] += c
        stats["control"] += k
        b, c, k = predicates(g, ar)
        stats["rand_block"] += b
        stats["rand_conflict_nc"] += c
        stats["rand_control"] += k
        if e % 50 == 0:
            mc_ = sim.max_cohort_seats(exclude_founders=True)
            max_cohort = max(max_cohort, mc_)
        y = e / EPY
        for mark in (0.5, 1, 2, 5, 10, 20, 30):
            if mark not in founder_trace and y >= mark:
                founder_trace[mark] = sim.founder_seats()
                cohort_trace.append({"year": mark, "distinct_cohorts": len(sim.cohort_count),
                                     "max_cohort_seats_excl_founders": sim.max_cohort_seats(True)})
    # fairness among credentials admitted in years 2..(years-3) that are still around at the end
    lo, hi = int(2 * EPY), int((years - 3) * EPY)
    waits, tenures, never, considered = [], [], 0, 0
    for mem in sim.members:
        if mem.cid in sim.founders or mem.adversary == 2 or not (lo <= mem.admitted_election <= hi):
            continue
        considered += 1
        if mem.first_mandate_election is None:
            never += 1
        else:
            waits.append(mem.first_mandate_election - mem.admitted_election)
        # tenure per election of presence (normalises different stays)
        present = min(mem.depart, sim.e) - mem.admitted_election
        if present > 0:
            tenures.append(sim.tenure(mem.cid) / present)
    waits.sort()
    def q(p):
        return waits[min(len(waits) - 1, int(p * len(waits)))] if waits else None
    return {"seats": n, "population": P, "model": model, "years": years, "elections": elections, "seed": seed,
            "cap": cap, "admissions_per_region": a, "members_created": len(sim.members),
            "min_blocking": g.min_blocking, "min_conflict": g.min_conflict,
            "campaign": {"max_concurrent": max_camp, "elections_block_possible": stats["block"],
                         "elections_conflict_nc": stats["conflict_nc"], "elections_control": stats["control"]},
            "random15": {"max_concurrent": max_rand, "elections_block_possible": stats["rand_block"],
                         "elections_conflict_nc": stats["rand_conflict_nc"], "elections_control": stats["rand_control"],
                         "share_block": stats["rand_block"] / elections},
            "waiting": {"considered": considered, "never_elected": never,
                        "never_share": round(never / considered, 4) if considered else None,
                        "mean": round(sum(waits) / len(waits), 1) if waits else None, "p50": q(0.5), "p99": q(0.99),
                        "max": waits[-1] if waits else None},
            "tenure_per_present_election": {"gini": round(RS.gini(tenures), 4) if tenures else None,
                                            "mean": round(sum(tenures) / len(tenures), 5) if tenures else None,
                                            "max": round(max(tenures), 5) if tenures else None},
            "founders_seats": founder_trace, "cohorts": cohort_trace, "max_cohort_excl_founders": max_cohort,
            "cpu_s": round(time.process_time() - t0, 1)}


def run_dynamics(args):
    n, kind, model = args
    g, cap = geo_of(n)
    m = g.m
    sim = RS.Simulator(g.sizes, model=model, cap=cap, cohort_rounds=W, admissions=4)
    years = 10
    acc = [0.0] * m
    trace = []
    import random
    rng = random.Random(n)
    for e in range(1, int(years * EPY) + 1):
        y = e / EPY
        base = 1000 / (m * EPY)
        rate = base * (1 + y) if kind == "growing" else (base * 3 if y < 2 else base * 0.05)
        for r in range(m):
            acc[r] += rate
            while acc[r] >= 1:
                acc[r] -= 1
                sim.arrive(r, 1 if rng.random() < 0.15 else 0, stay=int(rng.expovariate(1 / (3 * EPY))) + 1)
        sim.step()
        if e % int(EPY / 2) == 0:
            cand = sum(1 for r in range(m) for _ in sim.candidates_iter(r, sim.e * 20))
            trace.append({"year": round(y, 2), "admissible_candidates": cand, "founder_seats": sim.founder_seats(),
                          "distinct_cohorts": len(sim.cohort_count), "max_cohort": sim.max_cohort_seats(False),
                          "random_label_seats": sum(sim.adv_region)})
    return {"seats": n, "kind": kind, "model": model, "trace": trace}


def run_jobs(pool, fn, jobs, out_path, kind):
    """Run jobs in parallel; every finished job is appended to
    ``<out>.<kind>.jsonl`` at once, and jobs already there are not rerun
    (the run can be resumed). Results come back in job order."""
    part = f"{out_path}.{kind}.jsonl"
    done = {}
    if os.path.exists(part):
        with open(part) as f:
            for line in f:
                rec = json.loads(line)
                done[json.dumps(rec["job"])] = rec["result"]
    todo = [j for j in jobs if json.dumps(list(j)) not in done]
    with open(part, "a") as f:
        for job, res in pool.imap_unordered(_call, [(fn, j) for j in todo], chunksize=1):
            done[json.dumps(list(job))] = res
            f.write(json.dumps({"job": list(job), "result": res}) + "\n")
            f.flush()
            print(kind, len(done), "/", len(jobs), job, flush=True)
    return [done[json.dumps(list(j))] for j in jobs]


def _call(arg):
    fn, job = arg
    return job, fn(job)


def git_revision():
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="fifo,block,thirty,dynamics")
    ap.add_argument("--quick", action="store_true", help="small grid for tests")
    a = ap.parse_args(argv)
    only = set(a.only.split(","))
    out = {"version": "0.26", "kind": "SIMULATION (research model, deterministic seeds) + EXACT closed forms",
           "git_revision": git_revision(), "cohort_rounds": W, "elections_per_year": EPY,
           "caps": {n: geo_of(n)[1] for n in STUDY_SIZES}}
    if os.path.exists(a.out):
        with open(a.out) as f:
            prev = json.load(f)
        out.update({k: v for k, v in prev.items() if k in ("fifo", "fifo_check", "block", "thirty", "dynamics")})
    t = time.time()
    with Pool(a.jobs) as pool:
        if "fifo" in only:
            out["fifo"] = fifo_exact()
            out["fifo_check"] = fifo_check()
        if "block" in only:
            sizes = (4, 16, 64) if a.quick else STUDY_SIZES
            pops = (100,) if a.quick else (100, 1000)
            jobs = []
            for n in sizes:
                for P in pops:
                    for model in "ABCDF":
                        for b_kind in ("full", "targeted"):
                            seeds = (1, 2, 3) if model == "C" else (1,)
                            if model in "BC" and n > 64 and P > 100:
                                continue
                            for sd in seeds:
                                for adm in (1, 16):
                                    jobs.append((n, P, model, b_kind, sd, adm))
            out["block"] = run_jobs(pool, run_block, jobs, a.out, "block")
            print("block done", len(jobs), round(time.time() - t), flush=True)
        if "thirty" in only:
            # Grid (documented in docs/v26/THIRTY_YEAR_MODEL.md): A and F for every
            # size and population up to 10,000 over 30 years; D (adaptive cap) for
            # sizes <= 64 and populations <= 1,000; B and C over 5 years for sizes
            # <= 64 and populations <= 1,000; 100,000 for 16/64/202 seats and
            # 1,000,000 for 64/202 seats (A and F) plus 16 seats (A).
            jobs = []
            sizes = (4, 16) if a.quick else STUDY_SIZES
            for n in sizes:
                for P in (28, 56, 100, 500, 1000, 10_000):
                    if P < n // 2:
                        continue
                    for model in "AF":
                        jobs.append((n, P, model, 1 if a.quick else 30, 1))
                    if P <= 1000 and n <= 64:
                        jobs.append((n, P, "D", 1 if a.quick else 30, 1))
                        for model in "BC":
                            jobs.append((n, P, model, 1 if a.quick else 5, 1))
            if not a.quick:
                for n in (16, 64, 202):
                    for model in "AF":
                        jobs.append((n, 100_000, model, 30, 1))
                for n in (64, 202):
                    for model in "AF":
                        jobs.append((n, 1_000_000, model, 30, 1))
                jobs.append((16, 1_000_000, "A", 30, 1))
            jobs.sort(key=lambda j: -(j[1] * (j[3]) + j[0] * 1000))
            out["thirty"] = run_jobs(pool, run_thirty, jobs, a.out, "thirty")
            print("thirty done", len(jobs), round(time.time() - t), flush=True)
        if "dynamics" in only:
            jobs = [(n, kind, model) for n in (16, 64, 202) for kind in ("growing", "shrinking") for model in "ADF"]
            out["dynamics"] = run_jobs(pool, run_dynamics, jobs, a.out, "dynamics")
    out["wall_seconds"] = round(time.time() - t, 1)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
