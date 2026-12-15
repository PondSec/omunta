# v0.15 — decision record and research gates

Storage reservation/Proof of Space is **rejected as a required mechanism** by the project owner. Previous RBGE experiments are retained, not used. Ordinary PC/server and no mandatory hardware, PoW or PoS remain design requirements. Existing monetary parameters and v12 research ledger stay unchanged.

| Gate | State | Acceptance criterion |
|---|---|---|
| ARQ-001: regional certificate safety/capacity | Conditional theorem and executed models | Independent exhaustive signer-mask oracle; constructive conflict witnesses; native signed 90/100 and 112/217 cases; disclose 33-key distributed counterexample |
| ARQ-002: global RIOC capacity | Isolated implemented audit | Verify exact signed roster and same snapshot, unique capacity across regional proofs; explicit B bound and >F counterexample; never equate root keys with people |
| ARQ-003: authenticated adaptive handoff | Primitive implemented | Old commit + new readiness, exact parent/policy/role/epoch, full-key migration; integrate authorization and deterministic state install before monetary use |
| ARQ-004: regional BFT liveness | OPEN | Prove safe view-change and lock transfer under regional quorums, durable evidence, lost coordinator/partial quorum and partition tests; no timeout threshold lowering |
| ARQ-005: historical security | OPEN | Define a security model for mobile compromise across epochs; retained checkpoint or another explicit anchor, rollback/recovery and cold-client tests; do not claim long-range resistance from key rotation alone |
| ARQ-006: objective independence / permissionless admission | OPEN, fundamental | Identify a defensible Sybil-resistance assumption that is not mere key count or incumbent/issuer renaming; otherwise specify relative trust and incompatibility explicitly. The same-transcript counterexample must be addressed, not hidden. |
| ARQ-007: trust view compatibility | OPEN | Independently authenticated policies, conflict-free handoff, asymmetric quorum-intersection analysis under correlated domains; no automatic convergence by voting raw relays |
| ARQ-008: network and economic integration | BLOCKED | No real funds; public authenticated transport, bounded proof sync, multi-input atomicity, fees/rewards tied to authorized service, fair admission, no double reward from alias labels, sustained real multi-host test and external audit |
| ARQ-009: full PQ and privacy | OPEN | Existing ML-DSA and ML-KEM are primitives, not end-to-end proofs; explicit hybrid/quantum model, independent review, private transfers and inflation tests |

## What the researcher cannot promise

Without an independently grounded membership/fault assumption (or a scarce resource), an operator can generate an arbitrary number of identical-looking identities and regional labels. A protocol transcript cannot establish physical ownership. Dynamic scaling alone does not solve this. Under the user's constraints, the scientifically honest target is conditional relative security, with a transparent record of any additional assumptions needed for global fungibility. A genuinely new idea would need to specify which observable distinguishes the otherwise identical worlds and how an attacker cannot simulate it. No mainnet gate is closed solely by passing tests.
