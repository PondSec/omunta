# Executed v0.16 evidence

Base: v0.15 complete ZIP; extracted and SHA256SUMS checked before editing. Original archive retained. Python 3.13.5, OpenSSL 3.5.5, SciPy 1.17.0, NumPy 2.3.5, cryptography 46.0.4, networkx 3.6.1 and pytest 9.0.2. Native ML-DSA-65 adapter unchanged. No physical independent operators or real-money network tested.

| Run | Actual result |
|---|---|
| `pytest -q tests/test_resilience.py` | 61 passed (3.73s) |
| `pytest -q tests/test_regional_quorum.py tests/test_rioc.py` | 112 passed (21.78s) |
| `pytest -q tests/test_resource_election.py tests/test_operator_credentials.py tests/test_policy_codec.py` | 126 passed (0.69s) |
| `tools/resilience_model.py` | Completed, all assertions passed (3.917s) |
| `python -m c3t_cash.resilience_cli demo` | Completed, JSON preserved |

A total of 299 distinct selected tests (61 new, 238 previous) passed across three runs. No claim that the entire historical test suite was rerun. Regression results from prior releases remain archived, not counted again. GitLab CI was updated but not run on the user's instance.

Independent model oracle: 114 small standard threshold shapes; 500 correlated action/cost models, including custom thresholds; 26,773 exhaustive action-subset evaluations; 2,321 enumerated minimal quorums and 7,978 distinct quorum intersections summed across the cases; 1,000 solver-versus-oracle comparisons for correlated safety/blocking minima. 157 of the correlated goal instances were infeasible **within the supplied actions**. The oracle independently enumerates bit masks, not the solver's equations. The counts are not all separate random live-network tests. Scaling examples up to 90,601 keys use analytic bounds; smaller examples through 3,100 use the integer solver and were optimal. Real signed roster maximum remains 240.

## Important positive and negative signed tests

- Construct two conflicting valid regional certificates with 33 equivocating keys of 217. Reject the same signer sets under the new 145-signature hybrid requirement even when re-signed in the hybrid domain.
- Construct two actual valid hybrid certificates with 73 overlapping keys of 217. Verify signed equivocation evidence; reject same-decision accusation.
- Reject flat-only certificate missing enough regional groups, duplicate signers, bad signatures, replay from old ARQ domain and from another step, insufficient readiness, retired-key votes. A certified 16-to-28-key transition with old commit and successor readiness succeeds in the abstract signed-object model.
- A single modeled owner or shared privileged dependency covering 217 keys reduces capture and blocking costs to one modeled unit. This is a counterexample to using key count as a proxy for independent operators.
- Test overlapping actions without double-counting, explicit incomplete coverage, positive cost/canonical input validation, optimizer unknown result cannot pass a growth gate, separate compromise and availability cost models, growth with added common dependency rejected.
- Test exact reward rounding across halving, detection/exclusion sensitivity, no guarantee of attacker loss, strict comparison with hypothetical gains; tests do not establish profitability or a price.
- Test churn cooldown, no accumulation, region-label moves counted, missing changes rejected; uses externally supplied trusted emission counters, not a new integrated admission protocol.
- Verify exact signed-array byte calculation against canonical JSON; large shape exceeds roster/wire limits.

The logs, JUnit XML and full model witnesses are in `research/v16/`. The monetary branch, protocol parameters, v12 registry and v15 regional branch are unchanged. No new public P2P deployment, production consensus, proof of independence, historical fork resolution or measured economic security. A passing negative test means a counterexample was reproduced, not prevented.
