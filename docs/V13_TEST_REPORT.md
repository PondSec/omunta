# v0.13 executed research evidence

Reference environment: Python 3.13.5, OpenSSL 3.5.5, cryptography 46.0.4, networkx 3.6.1, pytest 9.0.2 (Linux container). Native ML-DSA-65 via the existing OpenSSL adapter. No physical independence, live public network, HSM or economic attack experiment was performed.

## New suite and model runs

| Test | Result |
|---|---|
| `PYTHONPATH=src python -m pytest -q tests/test_rioc.py` | 45 passed, 18.22 seconds; includes deliberate counterexamples, not 45 blocked attacks |
| Real PQ alias graph | 1,626 ML-DSA identities; 1,500 aliases, 93 roots, 30 other candidates, 3 gateways; 4,593 directed signed edges; 1,530 signed candidate proofs. All aliases can individually reuse three paths, but only one can join a simultaneous 31-seat, K=3 certificate. A proposed roster with two aliases and 29 other candidates is rejected. All keys were generated in one test process. |
| Cut theorem exhaustive fixture | All 8,192 possible malicious regions of a 13-key signed graph; bound holds for every region. |
| Fixed-target min-cut | Six two-seat target subsets checked against exhaustive costs of all 8,192 hypothetical regions; exact match. |
| Random graph comparison | 1,000 symbolic graphs at multiple edge densities; independent exact simple-path enumeration and path-assignment search agrees with max flow: 579 feasible, 421 infeasible; 18,528 additional sampled cut regions. |
| Young network model | 200 deliberately constructed symbolic 100-node graphs, exactly 90 adversarial identities; 1,000 fixed-roster feasibility checks, four seats, K=1. Maximum supported adversarial seats exactly 0,1,2,3,4 for respective ingress sizes 0..4; all 40 trials per size agree. At one ingress, 86 aliases individually qualify, but at most one seat jointly. Two ingress edges exceed this 4-seat group's Byzantine budget. |
| Cross-view oracle | 1,225 pairs of 4-seat rosters from seven symbolic keys; 19,600 quorum pairs exhaustively checked; minimum intersection formula matches in every pair. |
| CLI smoke | Actual signed demo generation, separate policy/proposal audit, exported certificate and independent re-verification. Reports identical on re-verification. |
| Historical accumulation | Algebraic 1,000-epoch illustration (not real simulation): even one malicious seat per epoch does not cap distinct historical malicious identities over time. |

Reproduced negative examples: the same process controls all keys in an otherwise valid bundle; wrong local fault assumptions do not establish objective safety; two different rosters can pass the same capacity rule; different locally accepted views may fail the overlap test. No test establishes human uniqueness, actual root independence or global admission agreement. Tests deliberately identify these limits.

Artifacts: `research/v13/rioc-tests.log`, `rioc-tests.xml`, `rioc-model.json`, `rioc-demo.json`, `rioc-audit.json`, `rioc-reverify.json`. The public `LOCAL-DEMO-POLICY.json`, `proposal.json`, and `cert.json` contain synthetic public keys and signatures only; their example assumptions are not suitable for real use.

## Reproduction

```sh
export PYTHONPATH=src
python -m pytest -q tests/test_rioc.py
python tools/rioc_model.py --output /tmp/rioc-model.json
python -m c3t_cash.rioc_cli demo --write-demo-dir /tmp/new-rioc-demo
python -m c3t_cash.rioc_cli audit /tmp/new-rioc-demo/proposal.json --policy /tmp/new-rioc-demo/LOCAL-DEMO-POLICY.json
```

All original v12 implementation files and tests (except the package version metadata) are byte-identical to the supplied archive. The exact original ZIP is preserved under `research/archive/`. The monetary rules and actual currency consensus remain unchanged. The new GitLab-CI configuration has not been run on the maintainer's GitLab installation.

## Prior regression suite re-run

`PYTHONPATH=src python -m pytest -q --ignore=tests/test_rioc.py` completed successfully: **332 passed in 382.11 seconds** (exit 0). The complete logs and JUnit results are `research/v13/baseline-tests.log` and `baseline-tests.xml`. Together with the separate 45-test RIOC run, 377 automated tests passed. This count includes intentional reproductions of attacks and does not imply 377 attacks were prevented.
