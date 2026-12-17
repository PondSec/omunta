"""Warm in-memory comparison of single-fragment repairs. No network or disk."""

import random, time, json, statistics
from omunta.heal import coding as ec
from omunta.core import pq


def rs_target(m, sent, i, omitted):
    # Eliminate the omitted variable directly. Decode only the requested fragment.
    z = ec.inv[(i + 1) ^ (omitted + 1)]
    x = 0
    for j, value in sent.items():
        ec.verify(m, j, value)
        c = ec.mul((j + 1) ^ (omitted + 1), z)
        x ^= int.from_bytes(value.translate(ec.tab[c]), "little")
    out = x.to_bytes(128 * m["w"], "little")
    ec.verify(m, i, out)
    return out


print(json.dumps(pq.info()))
for n in [65536, 1198720, 4194304]:
    data = random.Random(n).randbytes(n)
    codecs = {}
    for mode in ("RS", "MSR"):
        p = ec.encode(data, mode)
        codecs[mode] = p, ec.manifest(p, data, mode)
    times = {"RS": [], "MSR": []}
    for run in range(6):
        for i in range(7):
            for mode in (("RS", "MSR") if run % 2 else ("MSR", "RS")):
                p, m = codecs[mode]
                helpers = [j for j in range(7) if j != i]
                t = time.perf_counter_ns()
                if mode == "MSR":
                    sent = {j: ec.half(p[j], i, m["w"]) for j in helpers}
                    repaired = ec.fast(m, i, sent)
                else:
                    sent = {j: p[j] for j in helpers[:5]}
                    repaired = rs_target(m, sent, i, helpers[-1])
                dt = (time.perf_counter_ns() - t) / 1e6
                assert repaired == p[i]
                if run:
                    times[mode].append(dt)
                assert sum(map(len, sent.values())) == m["w"] * (
                    384 if mode == "MSR" else 640
                )
    for mode, measurements in times.items():
        print(
            json.dumps(
                dict(
                    size=n,
                    mode=mode,
                    n=len(measurements),
                    median_ms=statistics.median(measurements),
                    payload=(384 if mode == "MSR" else 640) * m["w"],
                    all_ms=measurements,
                )
            )
        )
