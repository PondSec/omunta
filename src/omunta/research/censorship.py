"""Inclusion delay of valid evidence, transactions and delivery receipts (model).

Runtime mechanisms reflected here:
* evidence is verified, stored and flooded to every reachable peer, so an
  honest observer can submit through any guardian or Full Node;
* the leader of each (step, view) is a hash of the instance, i.e. it rotates
  pseudo-randomly every step and on every view change (engine.leader);
* honest voters refuse a proposal that omits a fraud proof known for longer
  than one round (``Ledger._check_no_censorship``). There is *no* such rule
  for transactions or Full Node delivery receipts.

Consequences measured by ``simulate``:
* evidence: a corrupt leader's omission is refused, the view changes and an
  honest leader includes it in the same step (if n - f >= q);
* receipts: a corrupt leader can omit a valid receipt; receipts bind to the
  parent head, so the provider loses that slot's reward. Expected loss = the
  share of corrupt leaders. The experimental ``receipt_rule`` (voters refuse
  omissions of receipts they verified before the proposal) removes that loss
  in the model; it is not activated in the runtime;
* a blocking set (f > n - q) can stop progress and therefore enforcement; no
  protocol rule can force inclusion then. Nothing is confiscated for silence.
"""
from __future__ import annotations

import random


def simulate(n: int, q: int, corrupt: int, *, item: str = "evidence", rule: bool = True, trials: int = 2000,
             partition_views: int = 0, seed: int = 3) -> dict:
    rng = random.Random(seed)
    bad = set(range(corrupt))
    honest = n - corrupt
    delays, lost, never = [], 0, 0
    for _ in range(trials):
        views = 0
        while True:
            views += 1
            if views > 500:
                never += 1
                break
            if views <= partition_views:
                continue
            leader = rng.randrange(n)
            if leader not in bad:
                if honest >= q:
                    delays.append(views)
                    break
                continue                                  # corrupt voters withhold the quorum
            # corrupt leader omits the item
            refused = rule and honest > n - q              # enough honest refusals to block the omission
            if refused:
                continue                                  # view change, same step
            if corrupt + honest >= q:
                if item == "receipt":
                    lost += 1                              # slot finalised without the receipt: reward lost
                    break
                continue                                  # step finalised without it; retry next step
    delays.sort()
    pct = (lambda p: delays[min(len(delays) - 1, int(p * len(delays)))] if delays else None)
    return {"n": n, "q": q, "corrupt": corrupt, "item": item, "rule": rule, "trials": trials,
            "included": len(delays), "lost": lost, "never": never, "loss_share": round(lost / trials, 4),
            "p50_views": pct(0.5), "p95_views": pct(0.95), "max_views": delays[-1] if delays else None,
            "partition_views": partition_views}


def scenarios() -> list:
    rows = []
    for n, q in ((4, 3), (7, 5), (10, 7), (16, 11)):
        f = (n - 1) // 3
        rows.append(simulate(n, q, 0))
        rows.append(simulate(n, q, f))
        rows.append(simulate(n, q, f, item="receipt", rule=False))
        rows.append(simulate(n, q, f, item="receipt", rule=True))
        rows.append(simulate(n, q, f, item="transaction", rule=False))
        rows.append(simulate(n, q, n - q + 1))             # blocking set
    rows.append(simulate(4, 3, 1, partition_views=20))     # recovery after the partition heals
    return rows
