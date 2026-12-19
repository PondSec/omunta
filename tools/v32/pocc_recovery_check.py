"""POCC-002e. Reproducible simulation only. All synthetic inputs are public."""
import json
from pathlib import Path

import numpy as np

from sybil_attacks import households
from omunta.core import pq
from omunta.core.codec import H, encode
from omunta.ocgp.pocc import order
from omunta.v32.beacon_lab import F, GROUPS, N, context, freeze, receipt, recover


def experiment():
    ref = Path(__file__).resolve().parents[2] / "research/v32/sybil/sybil.json"
    baseline = json.loads(ref.read_text())["beacon"]
    trials = baseline["trials"]
    honest = {f"h{i}": int(u) for i, u in enumerate(households(100, np.random.default_rng(10)))}
    count = max(1, round(0.15 / 0.85 * sum(honest.values())))
    attack = {f"a{i}": count // 8 + int(i < count % 8) for i in range(8)}
    weights = {**honest, **attack}

    def score(seed):
        return sum(cid in attack for cid in order("chain", seed, 1, "r0", weights, limit=4))

    # Disposable reproducible lab fixtures only. Signatures are never seed inputs.
    keys = [bytes.fromhex(H(["public test fixture", s])) for s in range(N)]
    roster = [pq.public_key(key) for key in keys]
    chain, previous = H(["beacon experiment"]), "00" * 32
    totals = [0, 0, 0, 0]
    max_bytes = 0
    for t in range(trials):
        first, second = score(f"s{t}-0"), score(f"s{t}-1")
        args = (chain, t + 1, previous, roster)
        ctx = context(*args)
        secrets = {i: H(["public test opening", t, i]) for i in range(len(GROUPS))}
        stores = [{i: secrets[i] for i, g in enumerate(GROUPS) if s in g} for s in range(N)]
        rows = [receipt(ctx, s, stores[s], key) for s, key in enumerate(keys)]
        max_bytes = max(max_bytes, len(encode(rows)))
        frozen = freeze(*args, rows)
        full = recover(frozen, secrets.items())
        # Target a committee and silence seven signers, including its dealer.
        silent = set(GROUPS[t % len(GROUPS)][:F])
        surviving = {}
        for seat, store in enumerate(stores):
            if seat not in silent:
                surviving.update(store)
        after = recover(frozen, surviving.items())
        if full is None or full != after:
            raise RuntimeError(f"recovery failure at trial {t}")
        previous = full
        for i, value in enumerate((first, max(first, second), score(full), score(after))):
            totals[i] += value
    means = [round(x / trials, 3) for x in totals]
    if means[:2] != [r["attacker_seats_of_4"] for r in baseline["best_of_n_seeds"][:2]]:
        raise RuntimeError("sybil.json reference changed")
    return dict(trials=trials, model="public synthetic 7x4, fixed receipt set", groups=len(GROUPS),
                reference_one=means[0], reference_best_of_two=means[1],
                recovered_all=means[2], recovered_seven_silent=means[3],
                unequal_outputs=0, max_receipt_bytes=max_bytes)


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2))
