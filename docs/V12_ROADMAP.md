# v12 development gates

These are maintainer issues, not completed milestones.

| ID | Priority | Issue | Acceptance criteria |
|---|---|---|---|
| CAR-001 | P0 | Independent operator admission | Explicit adversary/identity model; prove or delimit how independent operator capacity is established. Compare social graph, multi-issuer credentials, external scarce resources. Do not claim a unique person per key. No mandatory special hardware. |
| CAR-002 | P0 | Cartel/censorship and open queue | Public authenticated candidate queue, transparent sponsorship policy, measurable admission fairness, stale application renewal, mechanism that cannot grant unauthorized votes. Demonstrate incumbent censorship counterexamples and any unavoidable assumptions. |
| CAR-003 | P0 | Mobile/historical adversary | Define acceptable external checkpoint/forward-security model; test complete historical quorum theft and new-client bootstrap. Old key deletion cannot be assumed on normal PCs. |
| CAR-004 | P0 | Old coin availability | Safely migrate old coins before committee retirement; address offline owner, lost old quorum, legacy fees. No admin transfer of owner funds; no timeout threshold reduction. |
| CAR-005 | P0 | Formal BFT/reconfiguration | Model all phases, view-change, lock persistence, hidden QC, mint-vs-rotation races, dependencies, batches, crash and arbitrary scheduling. Independent review, counterexamples retained. |
| CAR-006 | P0 | Scalable history | Replace 4096-record bound and O(history) replay with content-addressed proofs, state commitments, paged availability, bounded snapshots and independent audit. Test all committee sizes, not only N=4 long histories. |
| CAR-007 | P0 | Real multihost testnet | Independent operators, secure peer discovery, TLS/appropriate transport, NAT/IPv6, resource limits, adversarial partition/eclipse and WAN tests. No public admin signing RPC. |
| CAR-008 | P0 | Time and emission | Define drift, catch-up, clock rollback and progress/wall-time policy. Ensure 20/420420/300 monetary rules, no emission from rotation, no unintended burst. |
| CAR-009 | P1 | Incentives | Fixed seat payments currently include offline operators. Compare measured service proofs, anti-coordinator exclusion, late/withheld votes and fee market. No extra votes from wealth. |
| CAR-010 | P1 | True transaction privacy | Reviewed post-quantum suitable confidential value/ownership proofs, inflation audit, nullifier integrity and metadata threat model. Encrypted memos are not a substitute. |
| CAR-011 | P1 | Wallet/multi-input | Atomic multi-input transactions, safe backup, recovery UX, independent client implementations, PQ key lifecycle. |
| CAR-012 | P1 | Production engineering | Rust port, bounded parser, fuzzing, differential vectors, reproducible releases, complete dependency SBOM, audit and operating playbook. |
| CAR-013 | P2 | Economic mainnet | Independent security/crypto audit, governance, incentives, legal review, public adversarial testnet with independent operators and explicit release criteria. No real funds before gate. |

## Key tradeoff

The user requires ordinary computers, no mandatory PoW/PoS or special hardware. CAR respects these constraints, but does not establish a trust-free mechanism for human uniqueness. If the maintainer insists that every unauthenticated new operator must automatically be eligible with equal influence, these constraints conflict with Sybil resistance under the usual adversary model. The design must either introduce an explicit scarce/externally attested capability or retain an honest federation assumption. Do not silently convert a federation into a permissionless marketing claim.

CAR-001 follow-up: the isolated external eligibility verifier is implemented and tested; the actual external uniqueness mechanism and issuer governance are still open. See `OPERATOR_INDEPENDENCE.md`. Do not mark CAR-001 complete.
