# Current research addendum (v0.14)

See [v14 remaining gates](V14_ROADMAP.md). No monetary authorization changes. The independent-operator/Sybil problem remains open in the original resource-free model; the new resource election is a conditional isolated model. Earlier roadmap sections describe their respective versions.

# Engineering roadmap and issue backlog

**v0.10 DSCE update:** see [DSCE_ROADMAP.md](DSCE_ROADMAP.md) for the active ordinary-PC research branch. The following legacy backlog is preserved as the v0.9 comparison and shared long-term issues; its HSM-specific C3T-001 gate does not apply to the new wire protocol. The new lifetime guard-trust gate is not closed.

This backlog is deliberately measurable. Security gates are prerequisites, not dates. Version numbers are proposals. Implementing code does not establish a safety property; a failing counterexample must remain in regression tests. Every threat-model change requires a new written decision, adversarial test and review.

## P0 — before multi-host research testnet

| Issue | Work | Acceptance criterion |
|---|---|---|
| C3T-001 Durable non-exportable seal backend | **PARTIAL v0.9:** normal restart and conditional independent DB rollback solved in software reference; integrate real HSM / protected state continuity, see `HARDWARE_GATE.md`. | Power-cycle, crash between stage/destroy/release, disk rollback, clone/export tests on actual devices; two independent review reports. No remote attestation claim beyond verified hardware model. |
| C3T-002 Full consensus specification | Model all messages, persistent locks, view changes, pending seals, late QC, leader failure, conflicting requests, dynamic roster. | Machine-checked safety for bounded instances across arbitrary interleavings and proof or precise assumptions for liveness; negative models for third faulty seat and reduced quorum. Use TLA+/Apalache, Ivy, or equivalent; no unsupported verification claim. |
| C3T-003 Data availability and crash recovery | Store original proposal, QC, outbox, dependency proof across independent nodes; durable atomic retrieval. | Kill coordinator and witnesses before/after each phase, retry same transaction, recover through independent data source, no duplicate finalization. Missing proof => fail closed. |
| C3T-004 Safe enrollment lifecycle | Authorize child key allocation only for valid parent/proposal; prevent unauthenticated quota use, limit concurrent branches, safely garbage-collect children of losing proposals after certified parent decision. | Malicious clients cannot exhaust all keys via arbitrary enroll; no losing-branch key may become authoritative; no deletion of active valid keys; replay/fuzz tests. |
| C3T-005 Autonomous network consensus | Replace loopback lab coordinator with asynchronous gossip, authenticated protocol, peer discovery and paced view changes. | Run over real independent hosts with loss, delay, reorder, partition, restart, duplicate RPC, and non-cooperative peers. No single coordinator needed. No public admin RPC. |
| C3T-006 Admission operations | Authenticate initial independent operators, record grant scopes and revocations, evaluate overlapping trust domains, changes of operator and correlated exposure. | Every new roster authorized by old certified transition and valid TAP; explicit operator trust criteria; reproduce failure when cut assumption violated. Do not call it permissionless. |
| C3T-007 Strict public bootstrap | Signed release manifest with genesis pin, diverse independent peer paths, content-addressed histories and explicit unknown state. | Test 90 malicious relays out of 100; malicious prefix, alternate genesis, forged proof, hidden update, isolation. Valid stale state must never masquerade as fresh/final payment. |
| C3T-008 Time gate | Define deterministic emission scheduling, bounded skew assumptions, NTP failure alarms and downtime catch-up policy. | Fast malicious clocks (<=2 seats), honest drift, backward jumps, outages; no early authorized mint under stated bounds. |

## P1 — before a substantial public, valueless testnet

| Issue | Work | Acceptance criterion |
|---|---|---|
| C3T-009 Rust reference-compatible core | First publish byte-level test vectors; build safe-Rust ledger, signatures, parser, witness storage. Separate cryptographic provider interfaces. | Cross-language vectors, differential tests against Python, fuzz parsers, audit unsafe code; same validity on every supported architecture. Python remains simulator. |
| C3T-010 Compact proofs | Content-addressed DAG ancestry, finalized mint proof, pruning and independently retrievable witness history; remove 256-record and 2 MiB whole-prefix limitations through safe chunking/verification. | Millions of synthetic states, bounded resource verification, invalid/missing chunk and reorder tests; no trust added silently via a checkpoint. |
| C3T-011 Atomic multi-input transfer | Model merging and transaction-wide atomicity (reserve inputs, certify atomic decision, recovery), conflict with independent spends and migration. | All-or-none across inputs and rosters; no permanent innocent lock without defined availability assumptions, no double spend under crash/partition. Do not bolt on naive separate signatures. |
| C3T-012 Cryptographic agility/PQ | Design a new explicit domain with ML-DSA-65 and evaluate SLH-DSA / reviewed hybrid identity+seal modes, ML-KEM transport. No in-place signature reinterpretation. | Known-answer vectors, cryptographic audit, size/latency/memory benchmarks, HSM key erasure and upgrade tests. Current Ed25519 is not PQ. |
| C3T-013 Wallets | Encrypted non-exportable/OS-backed wallet, backup and recovery isolated from ephemeral witness keys, deterministic address format/checksum and transaction preview. | No plaintext production keys, reproducible restore, wrong-network rejection, signing isolation; no loss from ambiguous confirmation status. |
| C3T-014 Observer tooling | Proof explorer, equivocation evidence, privacy-preserving metrics, resource limits, logging without secret keys. | Independent verification, no central trusted explorer, bounded storage/log growth; warnings not misrepresented as proof of fraud. |

## P2 — research blockers for any economic mainnet

- **C3T-015 Trustless membership:** investigate whether an additional explicit scarcity/identity or trust assumption is acceptable. Compare asymmetric quorum systems, federated Byzantine agreement, Sybil-resistant social graphs, permissionless consensus results. A graph with signed edges cannot by itself prove independent operators. If no credible new assumption is found, keep C³T Cash honestly federated rather than claiming unrestricted decentralization. Proactive rotation must account for mobile/adaptive adversaries, cumulative exposure, and the 3-seat takeover counterexample.
- **C3T-016 Economic security:** choose fair initial distribution and rewards without permissionless Sybil payout or permanent rent-seeking seats; quantify operator costs, incentives, bribery, long-term fees and participation. Current payout model is for testing only. No premine, special allocation or price promise.
- **C3T-017 Privacy:** research transparent post-quantum-oriented proof systems, publicly auditable conservation, note commitments, nullifiers, metadata threat model. Build no secret-inflation path; audit proof system separately. Private payments are not currently implemented.
- **C3T-018 Governance / protocol changes:** independently authenticated upgrade proposal, versioned domain separation, user opt-in, no founder master key, split handling and long-lived history validation. Test malicious release and downgrade.
- **C3T-019 Independent security evidence:** external cryptographic and distributed-systems audits, formal proofs, reproducible builds, supply-chain scanning, responsible disclosure, sustained testnet with independent organizations and transparent incidents. Determine legal/regulatory issues before economic use with qualified counsel.

## Release gates

**Current v0.9**: controlled single-host research, local coordinator, no value; opt-in persistent software seal backend and conditional independent DB rollback protection. Actual hardware, independent operators and other P0 gates remain open. No automatic migration of published identities.

**Multi-host research**: P0 complete for the declared model; independent hardware/operator domains; no automatic mainnet migration; network threat model accepted; restart handling; test coins clearly worthless.

**Public valueless testnet**: P1 plus adversarial operations, explicit admission policy and safe protocol versions. A public relay does not make voting permissionless.

**Mainnet**: P2 resolved or explicitly constrained with a new security model that meets the project's objectives; independent audits and sufficient operational/financial resources. This repository does not authorize or certify a mainnet. No arbitrary schedule can replace evidence.
