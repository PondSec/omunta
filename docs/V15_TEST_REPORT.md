# Executed v0.15 evidence

Base: complete v0.14 archive, `unzip -t` and its SHA256SUMS verified before editing. Original archive retained verbatim. Actual runs used Python 3.13.5, OpenSSL 3.5.5, cryptography 46.0.4, networkx 3.6.1 and pytest 9.0.2. Native ML-DSA-65 via existing `pq.py`, no fallback. Tests used local generated keys, not independent Internet operators.

| Run | Result |
|---|---|
| `pytest -q tests/test_regional_quorum.py` | 67 passed (7.69 s) |
| `pytest -q tests/test_rioc.py tests/test_resource_election.py tests/test_operator_credentials.py` | 115 passed (18.51 s) |
| Longer regression including `test_v12_admission.py` | TIMEOUT after 120 s; partial progress retained, not counted as passed |
| `tools/arq_model.py --output research/v15/arq-model.json` | Completed, all assertions passed |
| Independent exhaustive oracle | 564 small threshold shapes, 228,170 fault masks, 3,778 minimal quorums, 29,767 minimal-quorum pair intersections |
| Random fault and offline models (seed 151515) | 50,000; all 25,020 within-envelope configurations safe and with honest certificate capacity; 47,851 safe configurations across all sampled distributions; 386 explicit counterexample certificate pairs independently validated in first 10,000 scenarios |
| Global RIOC cut-budget models | 30,000, no violation; 1,177 within sufficient bound |

## Real signature tests

- 100 authorized keys across four regions: all 90 bad keys in one region produce an insufficient certificate; nine honest keys spanning the three unaffected regions produce a valid one.
- 217 authorized keys across seven regions: 112 compromised keys in the specified envelope cannot approve a conflicting decision, and 105 honest ML-DSA signatures complete a certificate.
- Counterexample: only 33 compromised keys in three regions can construct two valid 105-signature certificates for one step. The verifier accepts both in isolation; a separate signed conflict test verifies that a pinned observer presented both branches detects the conflict. This is a deliberately demonstrated weakness outside the assumed fault envelope.
- 1,500 extra genuine ML-DSA keypairs outside the pinned roster cannot vote; not a proof of independent ownership.
- Full 4-to-7-region certified rotation, disjoint old/new keysets, successor readiness, retired-key rejection, domain/role/chain/object/step replay, malformed policy and forged-signature checks.
- 217 candidate keys, 651 signed direct RIOC routes, 651 distinct roots; cross-region path reuse and untrusted roots rejected in small signed fixture. B=98 sufficient, B=99 not certified. Roots were generated locally; independence is NOT measured.
- SQLite restart, abrupt subprocess exit after commit, concurrent signers. Full SQLite snapshot rollback reproduces equivocation. No actual power-cut, storage hardware or HSM test.
- Negative tests explicitly reproduce same-controller fork, incompatible fresh-client histories and regional compromise. A green assertion for a counterexample means the attack was reproduced, not defeated.

Model output, JUnit XML and logs in `research/v15/`. The monetary branch, emission and P2P implementation are unchanged. No new autonomous network deployment or end-to-end payment test in ARQ; the signed states are abstract test objects. No full old regression result claimed. GitLab CI configuration updated but not executed on user's GitLab server.
