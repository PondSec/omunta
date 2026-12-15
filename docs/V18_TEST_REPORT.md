# v0.18 executed research evidence

All tests concern a research-only branch; a passing counterexample test means the documented unsafe condition was reproduced, not that it was prevented.

| Run | Result | Artifact |
|---|---:|---|
| `python -m pytest -q tests/test_poea_v18.py` | 71 passed | `research/v18/pytest-v18.log`, `.xml` |
| Targeted v17 PoEA, v16 resilience, regional quorum, RIOC, operator credentials, resource election and policy/codec regression | 348 passed | `research/v18/pytest-regression.log`, `.xml` |
| Independent event-calendar oracle | 2,187 exhaustive five-round histories / 10,935 checked steps | `research/v18/model.json` |
| Seeded independent oracle | 500 histories / 25,523 checked steps, 4–31 seats | same |
| Default-horizon accounting model | 155,521 ticks, reserve built and all forfeiture recycled given continued participation | same |
| Quota-censorship model | one of four seats collects only its 25% quota, even after 100 ticks of exclusive participation | same |
| Independent intersection optimizer | 33 / 73 / 73 keys: regional / flat / hybrid, 217-key geometry | same |
| Local TCP demo | seven replica stores/servers, six hops, 15 certified records, key rotation, conviction, nomination, probation, activation, recycling, restart | `research/v18/gossip-demo.json` |

The first model run stopped after its accounting checks at an incorrectly named optimizer-result assertion; `model-initial-run.log` preserves that failed run. The adapter was corrected and the complete model rerun successfully. The final model uses the solver result `status=solver_optimal` and `minimum` rather than the witness's inner `cost`. The model is not a formal end-to-end proof.

Signed tests cover native ML-DSA-65 committees of 4, 7, 31 and 100 keys, stale/cross-chain signatures, invalid proofs, unauthorized historic votes, duplicate proofs across rotations, old/new quorum handoff, no mutation on invalid records, maturity boundaries, retirement tail, omitted proofs, permanent lineage, exact integer supply, deterministic quota isolation, full recycling, local persistent sign-once journal and conflict freeze, replica restart and proof dissemination. The local demo uses short test-only lock horizons and a test harness to assemble certificates; seven localhost servers are not seven independent machines or autonomous consensus participants. The long-horizon run is an accounting simulation only.

The unknown-alias and corrupt-quorum censorship counterexamples deliberately succeed as attacks in the test model. A correct local signer refuses omitted evidence; a corrupt quorum can use raw keys, and certified release can eliminate the reserve before conviction. Permanent identity linkage and mature reserves do not establish human independence or guaranteed attack costs. The full historical test suite was not rerun. No external review or mainnet claim.
