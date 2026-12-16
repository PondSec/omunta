"""Run every v0.22 research model and write reproducible raw results.

    python tools/v22/models.py --output research/v22/models.json
"""
import argparse
import json

from omunta.research import aliases, beacon, censorship, economics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    out = {"note": "research models; nothing here is activated in a runtime profile"}
    out["withholding_bias"] = [beacon.withholding_bias(600, 28, 4, t, 4) for t in (0, 1, 2, 3)]
    out["fairness"] = [beacon.fairness(500, 4, 4, 28, {100: 4, 250: 8}, mode=m) for m in ("beacon", "mixed")]
    out["censorship"] = censorship.scenarios()
    out["aliases"] = [aliases.assignment_share(28, n, 4, 2000) for n in (0, 1, 28, 100, 1500)]
    out["aliases_capacity"] = [aliases.assignment_share(28, 1500, 4, 2000, capacity=c, alias_first=f)
                               for c in (64, 256) for f in (True, False)]
    out["alias_capital_1500_bonds_omt"] = aliases.capital(1500, 1000 * 10**8) / 10**8
    out["seat_capture"] = [aliases.seat_capture(h, x, s) for s in (4, 16) for h, x in ((28, 28), (28, 1500), (100, 10))]
    out["economics_epochs"] = economics.epoch_rows()
    out["economics_operate"] = [economics.operate(e, guardians=16, full_nodes=28, tasks=4, tx_per_day=t,
                                                  fee_per_tx=0.001, service_omunta_per_day=s, recycle_pool_omt=0,
                                                  fee_share_full_percent=sh)
                                for e in (0, 10, 30, 31) for t, s, sh in ((0, 0, 0), (100_000, 10, 0), (100_000, 10, 30))]
    out["fee_replacement"] = [economics.replacement(r["emission_per_year_omt"], f)
                              for r in economics.epoch_rows()[:3] for f in (0.001, 0.01)]
    out["break_even_assumptions"] = [economics.break_even(c, p, 44, 0.001) for c in (60.0, 150.0) for p in (0.1, 1.0)]
    with open(a.output, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print(json.dumps({"bias": [(r["colluders"], round(r["biased_share"], 4)) for r in out["withholding_bias"]],
                      "aliases": [(r["aliases"], r["alias_share"]) for r in out["aliases"]],
                      "capacity": [(r["capacity"], r["honest_admitted"], r["alias_share"]) for r in out["aliases_capacity"]],
                      "fair": [(r["mode"], round(r["rate_min"], 4), round(r["rate_max"], 4), r["longest_unassigned_max"],
                                r["joiner_rate_mean"]) for r in out["fairness"]]}))


if __name__ == "__main__":
    main()
