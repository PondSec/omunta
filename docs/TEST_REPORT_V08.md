# Executed evidence — C³T Cash v0.8.0a1

Reference execution: 15 December 2026; Linux x86_64, Python 3.13.5, SQLite 3.46.1, cryptography 46.0.4, pytest 9.0.2, NetworkX 3.6.1, libsodium runtime. No HSM, independent remote machines or quantum-resistant signature implementation available. All counts below are local runs, not an external audit. Previous archives are retained unmodified; they are not added to current test totals.

## Automated regression suite: 104 distinct tests passed, zero failures

| Batch | Passed | Evidence |
|---|---:|---|
| Monetary rules, codec, lab controller, abrupt process crashes | 70 | `research/pytest-unit-crash.xml` |
| Security A | 21 | `research/pytest-security-a.xml` |
| Security B | 10 | `research/pytest-security-b.xml` |
| Security C (bootstrap, fast clocks, lost fifth key) | 3 | `research/pytest-security-c.xml` |
| **Total** | **104** | Non-overlapping final batches |

Tests were run in separate batches due to execution time limits. An earlier whole-suite attempt timed out at the tool boundary; it is not counted as a passing run. The final batches cover every collected test exactly once. `pytest -q` reproduces the combined suite on an unrestricted local machine. This is not a statement/branch coverage measurement or formal verification.

Coverage areas: all 31 positive halving eras; exact cap and payout arithmetic; invalid numeric types; 10,000 seeded random byte strings through bounded codec; duplicate JSON keys, oversized messages, malformed encoding, domain mismatch; genesis pin and zero premine; altered receipts and owner authorization; double spend against old valid prefix; five live child commitments; four live witnesses fail closed; split/conservation; early issuance and two fast clocks; signed view-change recovery, prepared lock preservation; four in-process interruption windows; four actual abrupt subprocess exits; receipt recovery, no regenerated retired key; coin and mint TAP handoff including new payout; invalid path and replay; Byzantine reply filtering; independent branch ordering even with malicious key reuse; 100 logical bootstrap responses with 90 malicious relays; intentional five-key-child freeze on lost key. Unit tests for local controller amount parsing and private test-file permissions.

The 90-malicious-relay bootstrap test: 30 forged alternate genesis responses and 30 tampered receipts rejected; 30 valid stale prefixes correctly accepted ONLY as valid prefixes; ten current proofs verified. Old mint root fails the fresh quorum challenge. This does not solve a complete eclipse or assert that the client knows global latest state.

## Finite model and signed-identity experiment

`python tools/model_check.py --output research/model-results.json`:

| Check | Executed |
|---|---:|
| All 5-of-7 quorum pairs against all 0–2 fault sets | 12,789 |
| Erased historical signer sets | 609 |
| Honest network partition allocations | 1,248 |
| Total finite set checks | 14,646 |
| Unauthorized outsider signature comparisons | 616 |
| Uniform random committee rotation samples | 100,000 |
| Samples with <=2 malicious positions | 10 |

100 generated distinct Ed25519 keypairs: seven witness positions (five honest, two Byzantine); 93 transport-only identities (five honest, 88 Byzantine). This is a signed-key/model experiment, not 100 physical network processes. All 616 outsider comparisons fail verification under the targeted roster keys. The 100k rotation result is seed-dependent Monte Carlo evidence, not an exact probability. Three deliberate counterexamples are reproduced: three compromised slots, four-signature fallback, retained historical honest key. A passing counterexample assertion means the expected vulnerability was reproduced, not defeated.

## Topology stress with actual current TAP signatures

`python tools/graph_stress.py --output research/graph-stress-results.json`.

400 synthetic directed trust graphs, 100 identities each, 90 malicious, two malicious roots. 50 graphs per crossing-edge count. Max-flow computes theoretical vertex-disjoint upper bound ignoring length; the reference admission verifier checks actual signed paths with at most 12 keys. Long paths discarded by this experiment may cause conservative undercounting of possible bounded-length admission. Every graph checked the cut bound and verified/rejected an actual current-format signed proof.

| Honest-to-malicious grants | Malicious candidate admitted / 50 | Max paths |
|---:|---:|---:|
| 0 | 0 | 2 |
| 1 | 0 | 3 |
| 2 | 0 | 4 |
| 3 | 29 | 5 |
| 5 | 41 | 7 |
| 10 | 40 | 7 |
| 20 | 44 | 7 |
| 50 | 44 | 7 |

All 150 low-cut scenarios denied malicious admission. The higher-cut cases are deliberate evidence of limits, not successful attacks on the full finality protocol. No real network topology or independent operator identities are measured.

## Native key erasure and crash evidence

`research/doctor-results.json`: native guarded allocation succeeded, mandatory mlock succeeded, detached signature verified, target buffer zero check passed. Linux core dump limit set to 0; `/proc/swaps` reported zero swap devices in this environment. No hardware backend, no snapshot-protection verification, no attested erase. Four process crash tests verify the pre-stage loss case and post-stage idempotent public receipt recovery. Four additional in-process injected exceptions cover the same operation boundaries. The test target is an actual 64-byte libsodium key buffer, not proof that all physical copies are inaccessible. See `KEY_ERASURE.md`.

## TCP node integration

Two separate successful local executions, each starting seven witness and three relay processes over loopback TCP (one physical trust domain per run).

- `c3t demo`: 10 substantive checks; zero premine; fresh genesis; 20 C3T initial mint; old genesis status denied; two witnesses stopped BEFORE child enrollment; five-key commitments and payment; conflicting spend rejected; supply conserved; consistent relay digest; bootstrap verification. Run time 12.465 s for this scripted scenario, not payment throughput or benchmark.
- `python tools/lab_smoke.py`: 10 checks; invalid RPC token and duplicate JSON rejected; idempotent genesis; no premine; first mint; early second round denied; manual split payment; pending journal cleared; fresh status; relay publish. Run time 6.838 s. Includes startup and multiple operations, not a latency SLA.

Raw JSON and JUnit results are retained. The test scripts use ephemeral test directories, and no wallet/identity secret or token is included. CI configuration is supplied but has not been executed on the user's GitLab instance.

## Important engineering findings in this release

1. Requiring all seven child enrollments made availability claims misleading; v0.8 allows null entries and at least five valid enrollments. New five-key child loses availability on one additional key loss; a test preserves that counterexample.
2. A malformed Byzantine reply could poison a valid quorum if blindly counted; collector binds responses to configured slot, message and actual key and filters invalid replies.
3. Coordinator interruption after commit can now recover the stored commit QC and replay the exact original seal procedure. Missing body or lost live keys may still prevent progress.
4. A global first-seen seal-key rule could make independent branch validity depend on arrival order; local transition validation plus cross-branch warnings removes that order dependence for the tested cases.
5. Mint handoff no longer requires emission or founder authority; changes one seat and payout at same epoch without creating value.
6. The wall-clock check rejects early emissions with up to two fast clocks in the tested setup. It does not prove a global time source.

## Not tested or proven

Full asynchronous arbitrary-scheduler safety/liveness, real HSM behavior and physical erase, disk/VM rollback protection, large public P2P, sustained internet partitions, proof scaling, actual independent failure domains, permissionless Sybil resistance, real economic incentives, quantum resistance, zero-knowledge privacy, atomically merged inputs, dependencies CVE review, external audits, Windows/macOS operation. No production funds, no mainnet release. See `ROADMAP.md`.
