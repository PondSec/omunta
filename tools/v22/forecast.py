"""Disk forecast for the 60 GiB VM from a closed storage-lab history (v0.22).

    python tools/v22/forecast.py research/v22/storage-15s-final.json --output research/v22/forecast.json

Steady-state growth per certified step = stored registry + delivery bytes per step (both forms are
measured on the same closed history) + the guardian signer journal per step. observed_votes is
bounded (8,192 rows) and WAL files are bounded (journal_size_limit), so they enter as one-time
amounts. A step is one round when the network is idle; payments add coin decisions on top
(not included: the lab had none). Assumptions are printed in the result."""
import argparse
import json

GIB, MB = 1024 ** 3, 1000 ** 2
OBSERVED_CAP = 8192
WAL_BOUND = 4 * 1024 * 1024 + 2 * 1024 * 1024     # journal_size_limit + shm/headroom, per database


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--legacy-signer-per-step", type=float, default=None,
                    help="bytes per step of the unpruned signer journal (from the legacy run)")
    ap.add_argument("--guardians", type=int, default=4)
    ap.add_argument("--full", type=int, default=28)
    ap.add_argument("--disk-gib", type=float, default=60)
    ap.add_argument("--reserve-gib", type=float, default=12)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    d = json.load(open(a.run))
    g = d["closed"]["r0-g0"]
    sh = g["same_history"]
    steps = sh["compact"]["rows"]["registry"]
    signer = g["files"]["signer.sqlite3"]["allocated"] / steps
    legacy_signer = a.legacy_signer_per_step if a.legacy_signer_per_step is not None else signer
    out = {"source": a.run, "steps_measured": steps, "assumptions": [
        "idle network: one registry step per round, no payments",
        f"observed_votes bounded at {OBSERVED_CAP} rows, WAL bounded by journal_size_limit",
        f"{a.reserve_gib} GiB reserve for OS, Docker images and logs out of {a.disk_gib} GiB"], "forms": {}}
    usable = (a.disk_gib - a.reserve_gib) * GIB
    for form in ("compact", "legacy"):
        st, rows = sh[form]["stored"], sh[form]["rows"]
        per_step = (st["registry"] + st["deliveries"] + st["registry_service"]) / steps
        ov_row = st["observed_votes"] / max(1, rows["observed_votes"])
        sg = signer if form == "compact" else legacy_signer
        full_step, guard_step = per_step, per_step + sg
        once = (a.guardians + a.full) * (ov_row * OBSERVED_CAP + WAL_BOUND) + a.guardians * WAL_BOUND
        lab_step = a.guardians * guard_step + a.full * full_step
        res = {"full_bytes_per_step": round(full_step), "guardian_bytes_per_step": round(guard_step),
               "observed_votes_cap_bytes_per_node": round(ov_row * OBSERVED_CAP), "one_time_bytes_lab": round(once),
               "lab_bytes_per_step": round(lab_step), "rounds": {}}
        for secs in (15, 300):
            per_hour = lab_step * 3600 / secs
            res["rounds"][str(secs)] = {"lab_mb_per_hour": round(per_hour / MB, 1),
                                        "lab_mb_per_day": round(per_hour * 24 / MB, 1),
                                        "days_until_reserve": round((usable - once) / per_hour / 24, 1),
                                        "guardian_mb_per_day": round(guard_step * 86400 / secs / MB, 1),
                                        "full_mb_per_day": round(full_step * 86400 / secs / MB, 1)}
        out["forms"][form] = res
    with open(a.output, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
