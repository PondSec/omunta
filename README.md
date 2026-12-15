# C³T Cash

**Cryptographic Consistency Consensus — Topological Cash**  
**Research Alpha v0.18.0a1 — conserved earned accountability**

Independent experimental digital cash: per-coin histories, a serial emission/guardian registry, no global ordering of unrelated payments, no Proof of Work, no Proof of Stake, no mandatory HSM/TPM. Ordinary PCs and servers.

> **RESEARCH ONLY. Test units have no intended monetary value.** The newest branch is NOT a fully permissionless consensus or a production currency. Independent operator identity, historical key compromise, admission fairness and complete formal verification remain open. Never use these tools for real funds or expose signing RPC to the Internet.

## New in v0.18: Security Recycling Pool, guardian lineage and maturity

**No penalty burns in the new branch.** The v18 certificate-gated reward/discipline credit ledger uses exact atom accounting, 46% rolling withholding, permanent known-key lineage revocation, per-seat recycling over 103,680 certified ticks, and candidate probation with earned-reserve activation. Each confiscation preserves issued supply; missed recycling quotas stay assigned to their seat, not the accuser or a censoring incumbent. A vacancy can be filled after a 51,840-round probation, signed receipts and sufficient earned reserve; replacement needs old/new dual-floor certificates. Retiring operators retain a 51,840-round liability tail. The local signer requires its verified evidence pool and refuses known omitted proof batches. Corrupt-quorum censorship and a genuinely unlinked alias remain reproducible counterexamples. No proof of independent operators, no guaranteed financial deterrence, no special hardware, no actual spendable reward outputs. The historical v17 burn branch is preserved only as its own incompatible experiment.

- [v18 protocol and parameters](docs/V18_POEA_RECYCLING.md), [test report](docs/V18_TEST_REPORT.md), [release gates](docs/V18_ROADMAP.md)
- `pip install -e '.[research]'`, `make poea-v18`, `c3t-poea-v18 demo`
- 71 new tests and 348 targeted regressions passed; independent 2,187 exhaustive and 500 seeded histories; 155,521 accounting ticks at default horizons; seven localhost TCP replicas with 15 certified records. No full historical rerun or mainnet claim.

## Historical v0.17: earned accountability + proof-carrying gossip

A separate executable certificate-gated reward/discipline ledger uses the v16 dual-floor verifier and ML-DSA-65. The default 46% of every earned reward is held for 51,840 certified emission rounds (nominally 180 days). Same-parent conflicting irrevocable COMMIT signatures can be gossiped and independently verified, then certified to burn the entire remaining reserve and permanently revoke that key for future decisions. No seizure of unlocked credits, no reward for accusations, no thresholds reduced after exclusion, no trust in rumors. Missing/revoked shares remain unissued. Fixed authenticated roster of 4–100 keys. Ordinary computers only, no balance-weighted voting or upfront stake. Local TCP peer polling replicates evidence and certified actions; different valid histories freeze instead of being overwritten. Open admission, secure dynamic replacement, autonomous consensus, Internet hardening, evidence censorship, late detection and historical compromise remain unsolved. **The new credits are not spendable and this branch does not modify the existing v12 currency or fee rules.**

- [Protocol](docs/V17_POEA.md), [test report](docs/V17_TEST_REPORT.md), [remaining gates](docs/V17_ROADMAP.md)
- `pip install -e '.[research]'`, `make poea`, `c3t-poea demo`
- 49 new tests, 299 targeted old tests, 3,888 exhaustive accounting histories and 500 random histories. Seven localhost TCP servers demonstrated six-hop gossip and common certified revocation. No proof of profitability or mainnet readiness.

## Historical v0.16: practical capture resistance

Do not confuse key count with independent attack targets. The isolated dual-floor experiment requires both regional quorums and a flat supermajority; on the 217-key fixture the modeled minimum for conflicting certificates rises from 33 to 73 keys, at the price of worse availability compared with flat-only BFT. A single common controller can still defeat the model. The new local cost auditor computes minimum splitting and blocking action sets under explicit overlapping operator/infrastructure assumptions, verifies concrete witnesses, compares prospective growth budgets, and exposes the impact of common dependencies. The admission pacing helper counts membership/region churn; reward exposure and certificate byte models quantify incentive and scalability tradeoffs. All cost inputs are hypothetical. Neither these tools nor signed certificates prove operator independence or fair permissionless admission. No real funds, no auto-threshold downgrade, no new monetary authority.

- [v0.16 protocol and cost model](docs/V16_RESILIENCE.md), [executed evidence](docs/V16_TEST_REPORT.md), [remaining gates](docs/V16_ROADMAP.md)
- `pip install -e '.[research]'`, `make resilience`, `c3t-resilience demo`
- `c3t-resilience audit research/v16/example-scenario.json` (hypothetical inputs only)
- 61 new tests and 238 targeted regressions passed; independent 114 small shapes and 500 correlated scenarios, 26,773 exhaustive action-subset evaluations. No full older regression rerun.

The previous monetary branch, emission parameters and v15 ARQ are unchanged. Signed dual-floor branch is experimental and not integrated with the currency ledger. No current production use.

## Historical v0.15: adaptive regional quorums + RIOC

Mandatory reserved storage is **rejected**. Resource-bound election is archived and is not part of the currency. A separate ARQ reference implements two-tier regional certificates, explicitly bounded correlated failures, certified expansion with old-quorum commit and new-quorum readiness, persistent sign-once journals, and an audit of globally disjoint RIOC capacity across regions. It never uses raw peer counts as voting power. Under a pinned four-region policy, 90 of 100 authorized keys can be bad if all are in one region. With seven 31-key regions, 112/217 bad keys can be tolerated in a defined concentrated-fault envelope, while 33 strategically distributed bad keys can create a fork. Both positive and negative cases use real ML-DSA signatures. 67 new tests, 115 targeted regressions, 228,170 exhaustive signer fault masks, 50,000 randomized fault cases and 30,000 cut-budget models. Longer v12 regression timed out; no full rerun claimed.

This is **not** a proof of operator independence, complete BFT protocol, objective permissionless enrollment or mainnet readiness. Region membership must be authenticated and its fault assumptions grounded independently. ARQ grants no new monetary authority. Existing money, reward and registry rules are unchanged.

- [ARQ protocol, proofs and limitations](docs/V15_ARQ.md)
- [Executed tests and counterexamples](docs/V15_TEST_REPORT.md), [remaining gates](docs/V15_ROADMAP.md)
- `make arq`, `c3t-arq --sizes 90,4,3,3 --compromised 90,0,0,0`

## Historical v0.14: objective resource election, conditional model (not selected)


The new isolated RBGE experiment replaces the *goal* of proving human independence with a conditional proof of alias-split invariance over fixed authenticated equal-resource tickets. It tests deterministic election, native ML-DSA seat claims and exact committee risk budgets. A genuine resource proof, canonical open registry and unbiased seed are still missing; the model assumes these inputs. It does not enroll Guardians, replace v12 money or introduce a mandatory resource rule. Storage over time is a candidate research direction, not an accepted monetary mechanism. The Merkle recomputation attack and seed-grinding/withholding counterexamples are intentional. No permanent external identity issuer is introduced.

- [v14 protocol, proof assumptions and proposed native admission anchor](docs/V14_RESOURCE_ELECTION.md)
- [Executed tests and counterexamples](docs/V14_TEST_REPORT.md), [remaining gates](docs/V14_ROADMAP.md)
- `make resource` or `c3t-resource-risk --total 10000 --bad 2000 --seats 301`
- 55 new tests and 101 targeted old tests rerun; 150,000 committee draws, 192,000 grinding draws, 32,032 enumerated cases, 1,500 real PQ alias claims. Full old suite not rerun; earlier evidence preserved separately.

## New in v0.13: relative, conserved operator support

An isolated ML-DSA signed-graph auditor allocates globally disjoint unit paths across a *fixed roster* in one observer-selected snapshot. If every seat demands K paths, an adversarial region with b compromised roots and g ingress attestations can justify at most floor((b+g)/K) seats in that allocation. No permanent external issuer or Guardian signing permission is required for the audit. Independently chosen local root pins and explicit fault assumptions **are** required. They do not prove independent operators. Competing local rosters may be incompatible. RIOC is not an election, does not alter v12 consensus, and grants no seats or rewards.

- [RIOC protocol and theorem](docs/V13_RIOC.md)
- [Independence impossibility boundary, counterexamples and alternatives](docs/V13_SECURITY_MODEL.md)
- [Executed v13 tests](docs/V13_TEST_REPORT.md), [open gates](docs/V13_ROADMAP.md)
- `make rioc`, `c3t-rioc demo`, `c3t-rioc audit --help`

The actual currency registry remains the v12 permissioned research branch described below. Money policy and consensus are unchanged; no mainnet release. All previous specs and test evidence are preserved.

## Why this project exists

An attacker should not gain decision power merely by creating arbitrary public keys, virtual machines or network connections. C³T separates open relays from authenticated Guardian seats. The original topological insight is preserved as explicit, signed trust relations, not IP-address counts. A finite, publicly auditable capacity controls admission rather than a global vote of every relay.

```mermaid
flowchart TD
  U[Anyone: candidate or relay] --> A[Signed application + key possession]
  A --> S[Current Guardian seats: explicit endorsements]
  S --> R[Public admission registry: fixed capacity + cooldown]
  R --> H[Old quorum commit + new quorum readiness]
  H --> M[Next authorized emission roster]
  M --> C[Independent per-coin histories]
  C --> T[Owner-authorized migration to certified roster]
  U --> P[Open receipt relay mesh]
  P --> V[Full-node independent verification]
  R --> V
```

### v0.12 in one table

| Property | Research rule |
|---|---|
| Reference mint roster | 31 Guardians; genesis-selectable `3f+1`, 4–61 |
| Decision/admission quorum | `2f+1` (21 of 31; 41 of 61) |
| New seat | Exactly one replacement; no increase in mint seat count |
| Rotation interval | At least 288 **finalized emission rounds** since the last replacement |
| Mature sponsorship | At least `f+1` endorsements from seats held for `2f × 288` rounds, or genesis incumbents |
| Application | Candidate + payout key possession; bound to exact chain, mint parent and replacement slot |
| Authorization | Public, verified in ledger rules; old roster commit and successor readiness |
| Historical key reuse | Previously authorized signing/payout key fingerprints cannot be admitted again |
| Old coins | Owner + old quorum + new readiness can migrate only to a newer certified registry roster |
| Relays | No automatic decision power or emission reward |
| Guardian rewards | Fixed per-seat share; all authorized seats paid, even if offline until replaced; no proof of work performed |
| Cryptography | Real ML-DSA-65 signatures via OpenSSL 3.5+; ML-KEM-768 encrypted memos in v11/v12 |

**Important distinction:** a seat is not a proven human identity. A colluding or deceived authorizing quorum can still admit an attacker's keys. The fixed number limits the simultaneously authorized *mint seats*, not the number of historic committees still responsible for unmigrated coins. The progress-based cooldown is nominally one day at regular emission, not a guaranteed wall-clock limit; catch-up rounds can compress wall-clock time.

## Monetary policy (unchanged)

| Parameter | Value |
|---|---:|
| Initial emission | 20 C3T |
| Halving | 420,420 emission rounds |
| Target round interval | 300 seconds |
| Nominal first halving | about 4 years |
| Atomic units | 100,000,000 per coin |
| Premine | 0 |
| Maximum cumulative emission | 16,816,799.94534540 C3T |

Rewards and fees are deterministically distributed to the authorized roster. Rotation never mints additional units. Coins remain publicly traceable; encrypted memos are not private balances or anonymous transactions.

## Start developing

Requirements: Python 3.11+, OpenSSL/libcrypto 3.5+ (native ML-DSA/ML-KEM, no silent fallback), libsodium for older branches. The reference environment is Linux. No special hardware.

```bash
python3 -m venv .venv
source .venv/bin/activate
openssl version
pip install -e '.[research]' -c constraints-dev.txt
make admission
make check
```

- `make admission`: latest signed admission, registry migration, paging tests and deterministic admission model.
- `make pq`: v11 PQ BFT, model and controlled-loopback integration.
- `c3t-admission --help`: separate offline candidate, sponsor, assembly and migration tools. No automatic endorsements; operator secrets stay local.
- `c3t-pq-lab --help`: previous controlled v11 lab (NOT the rotating v12 registry CLI).
- `c3t-pq-relay --help`: signed receipt relay mesh. Loopback/controlled LAN only.
- `c3t`, `c3t-lab`, `c3t-dsce-lab`: preserved historical reference branches.

See [v12 operator workflow](docs/V12_ADMISSION.md#operator-workflow) for a complete application sequence, and `tests/test_v12_admission.py` for actual old/new quorum handoffs and paged TCP integration. Use the `v12_admission.genesis()` API for a fresh v12 research network. A different authenticated genesis pin distinguishes this network from v11; this is **not** an in-place migration of existing coins.

## Specification and evidence

| File | Purpose |
|---|---|
| [V12_ADMISSION.md](docs/V12_ADMISSION.md) | Rules, safety argument, protocol state and operator workflow |
| [V12_SECURITY_MODEL.md](docs/V12_SECURITY_MODEL.md) | Explicit assumptions, attacks and counterexamples |
| [V12_TEST_REPORT.md](docs/V12_TEST_REPORT.md) | Executed tests and limits |
| [V12_ROADMAP.md](docs/V12_ROADMAP.md) | Open issues and acceptance gates |
| [V11_PQ_PROTOCOL.md](docs/V11_PQ_PROTOCOL.md) | Earlier PQ BFT and relay architecture |
| [research/v12/](research/v12/) | Reproducible model/test outputs |
| [research/v11/](research/v11/) | Preserved earlier evidence |
| [research/archive/](research/archive/) | Available previous archives and v11 working snapshot |
| [SECURITY.md](SECURITY.md) | Research-use warning and disclosure process |

Core code: `src/c3t_cash/v12_admission.py`, `v12_admission_cli.py`, `v11_ledger.py`, `v11_bft.py`, `v11_rpc.py`; tests and models under `tests/` and `tools/`. Old protocol branches remain available and their previous specs are retained. The Python reference is not a hardened Rust implementation.

## Release gate

The next research milestone is not another large committee. It is an independently defensible admission assumption that prevents gradual control and cartel censorship, plus a safe historical/bootstrap model and scalable availability. No new mainnet is authorized. See `docs/V12_ROADMAP.md`.

License selection is still pending the maintainer's explicit decision; see `LICENSE-DECISION.md`. GitLab CI configuration is included but has not run on the maintainer's GitLab installation.

## Operator independence experiment

See [OPERATOR_INDEPENDENCE](docs/OPERATOR_INDEPENDENCE.md). An isolated ML-DSA threshold credential verifier tests eligibility without incumbent Guardian signatures. This does not grant seats, prove human uniqueness, or replace CAR. The explicit external trust and snapshot assumptions remain unresolved. Run `PYTHONPATH=src python -m pytest -q tests/test_operator_credentials.py` (15 tests including two expected counterexamples).
