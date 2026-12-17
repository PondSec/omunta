"""Record a v25-secure history with the v0.25 code base (REPLAY FIXTURE).

Run with the *baseline* source tree on PYTHONPATH (dev @ cb94dba):

    git worktree add /tmp/base cb94dba
    PYTHONPATH=/tmp/base/src python3 tools/v26/record_v25_fixture.py \
        --tests /tmp/base/tests --out tests/v26/fixtures/v25-secure-history.json

The history has admissions, three certified handovers (rotation), a
conviction with confiscation and further rounds. tests/v26/test_v26_compat.py
replays it with the v0.26 code and requires identical state roots.
"""
import argparse
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.tests, "v23")]
    from ocgp_world import World
    from omunta.core import evidence, pq
    from omunta.core.registry import REGISTRY
    import omunta
    w = World((4,), profile="v25-secure", obligation_rounds=5, evidence_window=3, lock_rounds=12,
              admissions_per_election=4)
    records = []
    apply = w.apply

    def rec(body, ready=None):
        eff = apply(body, ready)
        s = w.reg.summary()
        records.append({"body": body, "ready": ready, "root": w.reg.state_root(),
                        "summary": {k: s[k] for k in ("step", "rounds") if k in s}})
        return eff
    w.apply = rec
    for i in range(6):
        if i and i % 4 == 0:
            w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
        w.admit("r0")
    handovers = 0
    while handovers < 3:
        w.until_round((w.reg.s["ocgp"]["election"] + 1) * 20)
        if w.reg.s["ocgp"]["plan"] is not None:
            w.execute_plan()
            handovers += 1
    seats = w.reg.config().keys
    op = next(o for o in w.ops if any(k == o.guardian_key for _, k in seats))
    last = w.reg.s["last"]
    vote = dict(chain=w.chain, obj=REGISTRY, step=last["step"], parent=last["parent"], version=last["version"],
                config=last["config"], view=0, phase="commit", value=last["value"])
    other = dict(vote, value="ee" * 32)
    proof = evidence.make(op.guardian_key, vote, pq.sign(op.guardian_seed, evidence.message(vote)),
                          other, pq.sign(op.guardian_seed, evidence.message(other)))
    w.apply(dict(w.base(rnd=w.round_body()), evidence=[proof]))
    w.rounds(15)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump({"recorded_with": "v0.25 dev @ cb94dba", "omunta_module": omunta.__file__,
                   "genesis": w.genesis, "records": records}, f)
    print(len(records), "records", handovers, "handovers")


if __name__ == "__main__":
    main()
