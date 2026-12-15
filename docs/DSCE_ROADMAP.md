# DSCE v0.10 — active research backlog

## P0: before independent multi-host testnet

| ID | Task | Acceptance criteria |
|---|---|---|
| DSCE-001 | Ordinary-PC key lifecycle | **Reference achieved:** no per-object seals or hardware prerequisite. Power-off/restart, durable vote release, replay and corruption tests. Keep 3-guard rollback counterexample. Optional local TPM/HSM is defense in depth only. Never describe software as non-exportable. |
| DSCE-002 | Guard view-change and liveness | Replace permanent first-write with rigorously specified locked-certificate BFT, not timeout unlock. Model late QCs, 4:3 split, hidden commit, replay, restart, duplicated messages, two faults. Prove no conflicting finality and characterize liveness under eventual delivery. Preserve a safe single-input scope. |
| DSCE-003 | Guard rotation and long-range security | Fixed guard groups are NOT a final design. Study joint reconfiguration, checkpoint trust, adversary mobility and key-evolution assumptions. Explicitly demonstrate whether a new verifier can distinguish histories after sequential theft of three historical keys. Do not pretend rotation or new software keys erase retained copies. Define acceptable trust if impossible. |
| DSCE-004 | Restore and data availability | Authenticated complete evidence transfer; recover known final receipts without original coordinator. Quarantine restored guards with unknown lock state; no automatic reset. Extend from current bounded prefix, protect partial locks, test independent failure domains and corrupt/missing storage. |
| DSCE-005 | Peer-to-peer network | Authenticated discovery and gossip, resource limits, independent transport paths; multi-host tests with delay, loss, reordering, partition and eclipse. The local coordinator is not a validity authority, but initiates current operations. |
| DSCE-006 | Formal verification | Model all messages, storage transitions, recovery, status, handoffs, membership and adversarial interleavings. Include exact current lock-register theorem and expected negative models. Full code safety not established by enumerating abstract states. |
| DSCE-007 | Genesis and trust operations | Independent operator review and admission, publish authentic manifest, no founder master key, prevent correlation across roles, enforce documented trust-cut model. Guard sets currently pinned, not permissionless. |
| DSCE-008 | Timing and monetary invariants | Bounds on clock drift, rollback, catch-up and epoch pacing. Verify mint-handoff vs mint races, no early issuance under explicit time assumptions, deterministic vector tests. Preserve 20 C3T/420420/300s. |

## P1: valueless public testnet

- Compact content-addressed DAG ancestry and proof retention across independent operators; current prefix max 256 records/2 MiB. Verify merged histories, no hidden checkpoint trust.
- Safe atomic multi-input transfer across groups (all-or-none reservation, decision and recovery), fees and wallet backup, safe observer/read API. Single-input only now.
- Resource, parser, storage and transport hardening; safe Rust implementation with published byte-level vectors and differential tests. Test on independent Linux/macOS/Windows hosts. No public admin RPC.
- Post-quantum signatures, key migration, reviewed cryptographic provider; no claim of current quantum resistance. Privacy and inflation audit as separate work.

## P2: economic mainnet gates

- Sybil-resistant membership and incentive design without mandatory PoW, PoS, expensive hardware or hidden centralized authority. Prove or explicitly delimit the assumptions. Merely moving trust to static guardians is not the final answer.
- Robust historical safety against cumulative/mobile corruption and safe dynamic group change, including new clients with incomplete information; identify unavoidable external trust or checkpoints.
- Independent security audits, full formal protocol review, reproducible releases, diverse operators, adversarial public testnet, legal/regulatory review, long-term incentives, governance, and transparent incident response.

No economic mainnet is authorized. The largest **remaining** technical issue in DSCE is safe guard reconfiguration and nonblocking recovery under competing proposals; they must not be hidden behind the success of the normal restart tests. See legacy `ROADMAP.md` for earlier C3T-002–019 issues, many of which carry forward. C3T-001's old HSM-specific requirement is bypassed by DSCE's design, not satisfied for the legacy seal branch.
