"""v0.31 lab: storage market, self-dealing attack, toy sealing, proof-of-space tickets.

Run:  python3 research/v31/lab.py            (writes research/v31/results/*.json)
Needs chiapos (pip install chiapos) for the proof-of-space part.
Every number that is not measured here is marked as an assumption in the output.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import random
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))

from omunta.core import pq                                   # noqa: E402
from omunta.core.codec import encode                         # noqa: E402
from omunta.research import porep_toy as T                   # noqa: E402
from omunta.research import space_tickets as P               # noqa: E402
from omunta.research import storage_market as S              # noqa: E402
from omunta.research import vault as V                       # noqa: E402

OUT = os.path.join(HERE, "results")
MiB, GiB, TiB = 1 << 20, 1 << 30, 1 << 40


def ms(t):
    return round(t * 1000, 2)


def storage_pipeline():
    pub, seed = pq.kem_keypair()
    rows = []
    for size in (8 * MiB, 64 * MiB):
        pt = os.urandom(size)
        t0 = time.perf_counter(); blob = S.encrypt(pt, pub)
        t1 = time.perf_counter(); prep = S.prepare(blob)
        t2 = time.perf_counter(); assert S.decrypt(blob, seed) == pt
        t3 = time.perf_counter()
        tx = S.anchor(prep, owner=pq.key_id(pq.keypair()[0]), duration_epochs=365, fee=36_500_000, burn_permille=200)
        combos = list(itertools.combinations(range(S.N), S.K))
        rebuild = []
        for c in (combos if size <= 8 * MiB else combos[:3]):
            a = time.perf_counter()
            assert S.rs_decode({i: prep["fragments"][i] for i in c})[:len(blob)] == blob
            rebuild.append(time.perf_counter() - a)
        n_leaves = prep["frag_len"] // S.LEAF
        ver = []
        for f in range(S.N):
            idx = S.challenge("beacon", tx["id"], 7, f, n_leaves, 8)
            r = S.respond(prep["fragments"][f], prep["levels"][f], idx)
            a = time.perf_counter(); assert S.verify_response(tx, f, idx, r); ver.append(time.perf_counter() - a)
        resp_bytes = sum(len(l) + 32 * sum(1 for p in path if p) for l, path in r)
        rows.append({"plaintext_mib": size // MiB, "encrypt_ms": ms(t1 - t0), "split_and_merkle_ms": ms(t2 - t1),
                     "decrypt_ms": ms(t3 - t2), "stored_total_bytes": S.N * prep["frag_len"],
                     "overhead_factor": round(S.N * prep["frag_len"] / size, 4),
                     "anchor_tx_bytes": len(encode(tx)), "anchor_without_owner_and_id_bytes":
                     len(encode({k: v for k, v in tx.items() if k not in ("owner", "id")})),
                     "rebuild_sets_tested": len(rebuild), "rebuild_ms_median": ms(statistics.median(rebuild)),
                     "check_q8_verify_ms_median": ms(statistics.median(ver)),
                     "check_q8_response_bytes": resp_bytes})
    return rows


def generation_attack():
    pub, _ = pq.kem_keypair()
    rows = []
    for size, h in ((64 * MiB, 4), (64 * MiB, 6), (64 * MiB, 8)):
        A = S.GenerationAttacker(pub, size, keep_height=h)
        prep = S.prepare(A.blob())
        tx = S.anchor(prep, owner="selfdealer", duration_epochs=365, fee=36_500_000, burn_permille=0)
        t0 = time.perf_counter(); kept = A.precompute_upper(); setup = time.perf_counter() - t0
        times, n_leaves = [], prep["frag_len"] // S.LEAF
        for e in range(20):
            for f in range(S.N):
                idx = S.challenge(f"b{e}", tx["id"], e, f, n_leaves, 8)
                a = time.perf_counter(); r = A.respond(f, idx); times.append(time.perf_counter() - a)
                assert S.verify_response(tx, f, idx, r)
        honest = S.N * prep["frag_len"]
        rows.append({"file_mib": size // MiB, "keep_height": h, "checks_passed": len(times),
                     "checks_total": len(times), "attacker_kept_bytes": kept, "honest_bytes": honest,
                     "kept_fraction": f"{kept / honest:.2e}", "one_time_setup_s": round(setup, 2),
                     "response_ms_median": ms(statistics.median(times)), "response_ms_max": ms(max(times))})
    return rows


def self_dealing_economics():
    # Pure arithmetic. A self-dealer pays fee F to its own nodes.
    rows = []
    for burn in (0, 200, 500):
        rows.append({"burn_permille": burn, "net_cost_per_100_fee": burn / 10,
                     "storage_actually_needed": "a few KiB (see generation_attack)",
                     "note": "fee returns to the payer except the burned part"})
    return rows


def toy_sealing():
    rid, rows = os.urandom(32), []
    leaves = [os.urandom(T.LEAF) for _ in range(256)]
    for rounds in (1, 1000, 20000):
        a = time.perf_counter(); sealed = T.seal(leaves[:32], rid, rounds); t = (time.perf_counter() - a) / 32
        assert T.unseal(sealed, rid, rounds) == leaves[:32]
        for deadline in (1.0, 5.0):
            every = max(1, int(deadline / t))
            frac = 32 / (every * T.LEAF)
            rows.append({"rounds": rounds, "pad_ms": round(t * 1000, 4), "deadline_s": deadline,
                         "checkpoint_every_leaves": every, "extra_bytes_per_GiB": int(GiB / T.LEAF / every * 32),
                         "sealed_fraction_stored": f"{frac:.2e}",
                         "honest_sealing_s_per_GiB": round(t * GiB / T.LEAF, 1)})
    # functional check of the cheater at one setting
    ch = T.CheckpointCheater(leaves, rid, 50, every=16)
    real = T.seal(leaves, rid, 50)
    assert all(ch.leaf(j) == real[j] for j in (0, 15, 16, 77, 255))
    return rows


def pospace():
    from chiapos import DiskPlotter, DiskProver, Verifier
    tmp = tempfile.mkdtemp(prefix="omunta-v31-plots-")
    ticket, _ = pq.keypair()
    other, _ = pq.keypair()
    rows, provers = [], {}
    for i, k in enumerate((18, 19, 20)):
        pid = P.plot_id(ticket, i)
        fn = f"t{k}.plot"
        a = time.perf_counter()
        DiskPlotter().create_plot_disk(tmp, tmp, tmp, fn, k, bytes(48), pid, 200, 32, 2000, 2, False)
        plot_s = time.perf_counter() - a
        pr = DiskProver(os.path.join(tmp, fn))
        provers[i] = pr
        counts, prove_t, verify_t, v = [], [], [], Verifier()
        for j in range(300):
            ch = hashlib.sha256(b"lab%d-%d" % (k, j)).digest()
            a = time.perf_counter(); qs = pr.get_qualities_for_challenge(ch)
            proofs = [pr.get_full_proof(ch, x) for x in range(len(qs))]; prove_t.append(time.perf_counter() - a)
            counts.append(len(qs))
            for x, proof in enumerate(proofs):
                a = time.perf_counter(); q = v.validate_proof(pid, k, ch, proof); verify_t.append(time.perf_counter() - a)
                assert q == qs[x]
                assert v.validate_proof(P.plot_id(other, i), k, ch, proof) is None   # wrong ticket binding fails
        size = os.path.getsize(os.path.join(tmp, fn))
        rows.append({"k": k, "plot_bytes": size, "formula_bytes": P.plot_bytes(k), "plot_s": round(plot_s, 2),
                     "proofs_per_challenge_mean": round(sum(counts) / len(counts), 3),
                     "prove_ms_median": ms(statistics.median(prove_t)), "verify_ms_median": ms(statistics.median(verify_t)),
                     "wrong_ticket_rejected": True})
    # one epoch end to end through the ticket API
    tk = P.Ticket(ticket, provers)
    proofs = tk.prove_epoch("beacon-e1", 1, 16)
    registered = {i: provers[i].get_size() for i in provers}
    ok = P.verify_epoch("beacon-e1", 1, ticket, registered, proofs, 16, min_k=18)
    replay = P.verify_epoch("beacon-e2", 2, ticket, registered, proofs, 16, min_k=18)
    stolen = P.verify_epoch("beacon-e1", 1, other, registered, proofs, 16, min_k=18)
    epoch = {"plots": len(provers), "challenges_per_plot": 16, "valid_proofs": ok,
             "replayed_next_epoch_valid": replay, "claimed_by_other_ticket_valid": stolen,
             "honest_fail_prob_1plot_r16_min8": f"{P.honest_fail_probability(1, 16, 8):.2e}",
             "honest_fail_prob_1plot_r32_min16": f"{P.honest_fail_probability(1, 32, 16):.2e}"}
    k32 = {"k": 32, "formula_GiB": round(P.plot_bytes(32) / GiB, 1),
           "note": "extrapolated from the formula fitted on chiapos sizes; not plotted here"}
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    return {"plots": rows, "epoch": epoch, "k32": k32}


# ------------------------------------------------------------------ fairness and blocking
HOUSEHOLD_MIX = [(100 * GiB, 0.30), (250 * GiB, 0.30), (500 * GiB, 0.20), (1 * TiB, 0.15), (4 * TiB, 0.05)]


def households(n, rng):
    sizes, weights = zip(*HOUSEHOLD_MIX)
    return rng.choices(sizes, weights, k=n)


def fairness(elections=1000):
    rng = random.Random(31)
    hh = households(1000, rng)
    floor = 100 * GiB
    caps = {"uncapped": None, "1 TiB": TiB, "equal tickets (cap = floor = 100 GiB)": 100 * GiB}
    m_per_gbit = P.per_ticket_overhead_limit(1e9, int(1.75 * MiB), 5)       # v0.30 shared probe window
    out = []
    for whale_space in (100 * TiB, 1 << 50):
        for cap_name, cap in caps.items():
            c = cap or 10 ** 18
            H = sum(P.weight(s, c, floor) for s in hh)
            for mode, uplinks_gbit in (("one ticket", 0), ("split, 1 Gbit/s", 1), ("split, 10 Gbit/s", 10)):
                if mode == "one ticket":
                    n = 1
                else:
                    # Splitting is limited by the per-ticket bandwidth probe and, under a cap,
                    # by the space needed to fill each ticket.
                    n = m_per_gbit * uplinks_gbit
                    n = min(n, whale_space // (cap or floor))
                per = whale_space // n
                tickets = {f"W{i}": P.weight(per, c, floor) for i in range(n)}
                A = sum(tickets.values())
                pool = dict(tickets)
                pool.update({f"h{i}": P.weight(s, c, floor) for i, s in enumerate(hh)})
                block = 0
                for e in range(elections):
                    seats = P.draw(f"fair-{whale_space}-{cap_name}-{mode}", e, pool, 28)
                    if sum(1 for s in seats if s.startswith("W")) >= 10:
                        block += 1
                out.append({"whale_TiB": whale_space // TiB, "cap": cap_name, "whale": mode,
                            "whale_tickets": n, "whale_weight_share": round(A / (A + H), 4),
                            "p_whale_ge_10_of_28_guardians": round(block / elections, 4),
                            "household_500GiB_vs_100GiB_weight": round(P.weight(500 * GiB, c, floor) / P.weight(100 * GiB, c, floor), 2)})
    return {"assumption_household_mix_GiB_share": [[s // GiB, p] for s, p in HOUSEHOLD_MIX],
            "households": 1000, "honest_capped_TiB": {k: round(sum(P.weight(s, v or 10 ** 18, floor) for s in hh) / TiB, 1) for k, v in caps.items()},
            "floor_GiB": floor // GiB, "tickets_per_gbit_shared_window_v030": m_per_gbit,
            "elections_per_row": elections, "proxy": ">=10 of 28 guardian seats blocks every Q7 pattern (v0.30 section 5); 8-9 block some, so this underestimates", "rows": out}


def cap_tradeoff():
    """Arithmetic only: attacker weight share for each cap, attacker disk and uplink.

    The attacker splits optimally: as many tickets as its uplink allows, each filled up to the cap."""
    rng = random.Random(31)
    hh = households(1000, rng)
    floor = 100 * GiB
    m = P.per_ticket_overhead_limit(1e9, int(1.75 * MiB), 5)
    rows = []
    for cap_gib in (100, 256, 1024, 4096, None):
        c = cap_gib * GiB if cap_gib else 10 ** 18
        H = sum(P.weight(x, c, floor) for x in hh)
        row = {"cap_GiB": cap_gib or "none", "honest_weight_TiB": round(H / TiB, 1)}
        for disk_tib in (10, 100, 1024):
            for gbit in (1, 10):
                S = disk_tib * TiB
                n = min(m * gbit, S // floor)
                A = min(S, n * c)
                row[f"{disk_tib}TiB_{gbit}Gbit"] = round(A / (A + H), 3)
        rows.append(row)
    return {"households": 1000, "floor_GiB": 100, "tickets_per_gbit": m, "rows": rows}


def vault():
    keys = V.Keys.new()
    code = V.paper_code(keys.master)
    shares = V.split_master(keys.master, 3, 5)
    rows = []
    for k, n in ((5, 7), (8, 14)):
        net = V.Network([V.Node(f"n{i}", f"r{i % 24}") for i in range(60)])
        doc = os.urandom(8 * MiB)
        a = time.perf_counter(); aid = net.store(keys, "doc.pdf", doc, duration=365, fee=365 * 1400, k=k, n=n)
        t_store = time.perf_counter() - a
        restored = V.Keys(V.join_master(shares[2:]))
        lost = net.holders[aid][: n - k]
        for h in lost:
            net.nodes[h].online = False
        a = time.perf_counter(); rep = sum(net.run_epoch()["repairs"] for _ in range(3)); t_rep = time.perf_counter() - a
        for h in net.holders[aid][: n - k]:
            net.nodes[h].online = False
        a = time.perf_counter(); name, back = net.retrieve(restored, aid); t_get = time.perf_counter() - a
        assert back == doc and net.my_anchors(restored) == [aid]
        rows.append({"code": f"{k} of {n}", "overhead": round(n / k, 2), "store_8MiB_s": round(t_store, 2),
                     "holders_lost_then_repaired": rep, "repair_3_epochs_s": round(t_rep, 2),
                     "retrieve_after_second_loss_s": round(t_get, 2), "restored_from_3_of_5_shares": True})
    durability = []
    for d in (0.001, 0.005, 0.02):
        for r in (1, 3):
            durability.append({"depart_per_day": d, "mean_repair_days": r,
                               **{f"{k}of{n}": f"{V.loss_probability(k, n, d, r):.1e}" for k, n in ((5, 7), (5, 9), (8, 14), (10, 16))}})
    correlated = []
    for share in (0.05, 0.10, 0.20, 0.30, 0.40):
        correlated.append({"operator_share": share,
                           **{f"{k}of{n}": f"{V.correlated_risk(k, n, operator_share=share)['lost_if_operator_vanishes']:.1e}"
                              for k, n in ((5, 7), (5, 9), (8, 14), (10, 16))}})
    regions = []
    for p in (0.01, 0.05, 0.10):
        regions.append({"region_down": p,
                        **{f"{k}of{n}": f"{V.correlated_risk(k, n, region_down=p)['unreachable_during_region_outages']:.1e}"
                           for k, n in ((5, 7), (5, 9), (8, 14), (10, 16))}})
    return {"paper_code_chars": len(code.replace("-", "")), "share_chars": len(shares[0].replace("-", "")),
            "operator_vanishes_loss": correlated, "region_outage_unreachable": regions,
            "end_to_end": rows, "loss_per_year_model": durability,
            "assumption": "departures independent, permanent, constant rate; repair geometric; no correlated outages"}


def cost_curve():
    rows = []
    for honest_tib in (250, 1000, 10000):
        for p in (0.10, 1 / 3, 0.5):
            rows.append({"honest_capped_TiB": honest_tib, "target_share": round(p, 4),
                         "attacker_TiB": round(P.required_attacker_space(p, honest_tib), 1)})
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    parts = {"storage_pipeline": storage_pipeline, "generation_attack": generation_attack,
             "self_dealing": self_dealing_economics, "toy_sealing": toy_sealing,
             "pospace": pospace, "fairness": fairness, "cap_tradeoff": cap_tradeoff, "vault": vault, "cost_curve": cost_curve}
    only = sys.argv[1:] or list(parts)
    meta = {"pq": pq.info(), "python": sys.version.split()[0], "cpus": os.cpu_count()}
    for name in only:
        a = time.perf_counter(); res = parts[name](); dt = time.perf_counter() - a
        with open(os.path.join(OUT, f"{name}.json"), "w") as fh:
            json.dump({"meta": meta, "runtime_s": round(dt, 1), "result": res}, fh, indent=1)
        print(name, round(dt, 1), "s")


if __name__ == "__main__":
    main()
