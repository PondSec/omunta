# Roadmap – gates before any wider testnet

> Current status of every gate and task: **[TODO.md](TODO.md)** (authoritative). The table below is the historical v0.19 gate list; each gate is tracked there (G1 → PERF-001c, G2 → RELEASE-001d, G3/G4 → SYBIL-001/ROT-001, G5 → ROT-001d, G6 → PERF-001, G7 → HEAL-001b, G8 → RELEASE-001b, G9 → BASE-001b/BASE-001e, G10 → RELEASE-001f).

v0.19 is a private research testnet. Each gate below must be met, with
evidence in the repository, before inviting outside operators.

| Gate | Needed | Status in v0.19 |
|---|---|---|
| G1 Independent operators | ≥ 7 people on separate machines and networks run a multi-host testnet for ≥ 30 days | not started (ceremony tested locally only) |
| G2 External review | independent review of consensus, registry and crypto integration | not started |
| G3 Admission | a documented, tested process for adding operators that a corrupt minority cannot block or capture | membership changes exist; policy open |
| G4 Censorship | evidence/claim inclusion guarantees or an escalation path against a censoring quorum | open |
| G5 Historical keys | key-erasure or forward-secure scheme for retired keys | open |
| G6 Performance | signature aggregation or batching; ≥ 64 guardians at 300 s rounds on ordinary hardware | 16 guardians at 8 s measured on 4 cores |
| G7 Pruning | registry snapshots with certificate chains for fast sync | open |
| G8 Reproducible builds | pinned hashes, reproducible images, signed releases | SBOM and checksums only |
| G9 CI on the hosting platform | GitHub/GitLab pipelines green on every merge | GitHub Actions green; GitLab not run |
| G10 License | owner decision | done: Apache-2.0 (`LICENSE`, `NOTICE`) |

Explicitly not planned: PoW, PoS, stake, mandatory HSM/TPM or storage,
smart contracts, tokens, NFTs, admin keys, founder privileges, premine.
