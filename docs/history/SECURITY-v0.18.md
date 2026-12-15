# Security policy — v0.18 research addendum

V18 replaces burn with conserved, per-seat recycling only in a new incompatible credit ledger. No wallet/fee integration, real funds or production deployment. Never trust rumors, shrink quorum thresholds, infer real identity from keys, or treat READY as a COMMIT. Old-key proofs must be checked against actual historical eligibility; all linked keys share liability. An unlinked new alias, corrupt-quorum censorship, full snapshot rollback and historical key compromise are unresolved; local evidence gating is not a globally deterministic fork-choice rule. The pool has no administrator key. Missing seat quotas remain locked in the pool; no guarantee of drain or price effects. See `docs/V18_POEA_RECYCLING.md`, `docs/V18_TEST_REPORT.md` and `docs/V18_ROADMAP.md`.

# Security policy — v0.17 research addendum

PoEA is an isolated accounting experiment; no spendable money or fee integration. Only verified conflicting irreversible COMMIT signatures for the same authenticated parent may revoke a key. Never punish rumor, missed messages or timeouts; never invalidate earlier legitimate history or lower quorum thresholds due to conviction. Local quarantine does not change consensus rules. Signed inclusion is not guaranteed: proof censorship, differing pending pools, a frozen roster, snapshot rollback and historical key compromise remain serious limitations. Revoked keys cannot vote on future transitions, but real operator identity is not established. Only loopback TCP, no production deployment or real funds. See `docs/V17_POEA.md`, `docs/V17_ROADMAP.md` and `docs/V17_TEST_REPORT.md`.

# Security policy — v0.16 research addendum

The dual-floor branch is isolated and uses a separate domain. Never permit a fallback to ARQ based on timeout. A compromised common controller may defeat both quorum rules. The cost optimizer takes independently supplied local assumptions, not facts, and is not a proof-producing solver or authorization service. Unknown/incomplete models do not establish security. Do not expose the solver or raw lab signing function on untrusted RPC. Pacing counters require separately authenticated emission history, and prospective exclusion is not implemented. See `docs/V16_RESILIENCE.md` and `docs/V16_ROADMAP.md`. No real money, public deployment or guaranteed economic deterrence.

# Security policy — v0.15 research addendum

ARQ is an isolated authenticated-policy research primitive, not monetary authority. Region labels are not evidence of independence. The caller must pin the correct state/policy and explicitly bound cumulative equivocation across correlated domains. Never permit untrusted RPC callers to supply arbitrary states to `PersistentVoter`; it does not validate ledger operations or prevent full snapshot rollback. No complete consensus, safe view change, new-client fork choice or real-funds support. Concentrated-fault tolerance is not arbitrary 51% tolerance: 33 targeted keys of 217 can construct conflicting certificates. RIOC composition requires externally pinned roots/snapshot and a valid bound on their compromise and attack edges. No mandatory reserved storage; archived resource models are not eligible for admission. See `docs/V15_ARQ.md` and `docs/V15_ROADMAP.md`.

# Security policy — v0.14 research addendum

RBGE is a model, not admission authority. Its resource inventory and epoch seed MUST be independently authenticated; no actual resource verifier, consensus registry or beacon is implemented. No claim of human independence, storage soundness, historical safety or production fitness. The Merkle counterexample is deliberately insecure and must never grant resources. Resource weighting is not yet a monetary decision. See `docs/V14_RESOURCE_ELECTION.md`, `docs/V14_ROADMAP.md`, and `docs/V14_TEST_REPORT.md`. Prior sections apply to their preserved versions.

# Security policy — v0.13 research addendum

RIOC is an isolated graph audit, not admission authority. Use independently authenticated root pins and snapshot/context/policy inputs; never accept an applicant's fault assumptions. A positive result is conditional, not objective independence, and must not grant seats or rewards. The new verifier intentionally exposes the indistinguishability and competing-view counterexamples. The actual currency registry remains v12. See `docs/V13_SECURITY_MODEL.md` and `docs/V13_ROADMAP.md`. No production use, public signing RPC, or real funds. The previous threat-model sections below describe their respective preserved versions.

# Security policy

C³T Cash v0.10 is a **research-only prototype**. Do not put real funds on it or expose the loopback RPC to the public internet. The current DSCE threat model is in `docs/DSCE_PROTOCOL.md`. The old seal-based branch is preserved and documented in `docs/SECURITY_MODEL.md` and `docs/KEY_ERASURE.md`.

Please report reproducible security issues privately to the repository maintainer through an agreed private channel (the owner has not yet designated an address or disclosure service). Include version, affected component, assumptions, minimal proof, expected/observed behavior and suggested test. Do not attack systems without authorization. Never attach private keys, live credentials or memory dumps. Tests demonstrating expected counterexamples outside the security model are useful too; label them as such.

There is no production support policy or bounty promise. Known blockers: admission independence, key durability/anti-rollback, no full formal proof, no autonomous public network, no PQ signatures, economic incentives, limited proof history and resource quotas. The absence of a known exploit is not certification.

The optional SSE software backend does not provide hardware non-exportability or unconditional rollback resistance. Never back up, clone or restore its security anchor/vault. See `docs/SECURE_STATE_ENGINE.md` and `docs/HARDWARE_GATE.md`.

## DSCE v0.10

No HSM, TPM, special hardware, secret destruction, or master-key service is required for DSCE. Ordinary software identity keys are copyable. Safety requires no more than two **distinct** guard keys/identities in each relevant fixed group to ever equivocate for an input (including historical compromise or rollback). Three cumulative compromises can produce conflicting proofs, as tested. A client with a retained known history detects conflicts but cannot decide a winner. Guard memberships are genesis-pinned, not permissionless. Split votes can stall an object forever; no timeout unlock. Test wallet and guard keys are unencrypted local lab secrets. See `docs/DSCE_ROADMAP.md` before any expansion beyond the local lab.

### v12 admission and PQ branch

See `docs/V12_SECURITY_MODEL.md` and `docs/V12_ROADMAP.md`. The latest branch uses a fresh authenticated genesis, not a live migration. Current mint seats are bounded; operator uniqueness, incumbent censorship, historical key compromise, and complete BFT safety remain open. ML-DSA/ML-KEM are real native primitives but do not imply end-to-end quantum resistance. Paged RPC remains signed controlled-LAN research only. Never expose Guardian signing RPC publicly. A test reproducing a counterexample is not evidence that the attack was prevented.
