# Security policy

C³T Cash v0.8 is a **research-only prototype**. Do not put real funds on it or expose the loopback RPC to the public internet. The full threat model and limitations are in `docs/SECURITY_MODEL.md` and `docs/KEY_ERASURE.md`.

Please report reproducible security issues privately to the repository maintainer through an agreed private channel (the owner has not yet designated an address or disclosure service). Include version, affected component, assumptions, minimal proof, expected/observed behavior and suggested test. Do not attack systems without authorization. Never attach private keys, live credentials or memory dumps. Tests demonstrating expected counterexamples outside the security model are useful too; label them as such.

There is no production support policy or bounty promise. Known blockers: admission independence, key durability/anti-rollback, no full formal proof, no autonomous public network, no PQ signatures, economic incentives, limited proof history and resource quotas. The absence of a known exploit is not certification.
