# Preserved v11 PQ research branch

The v11 working tree available before v12 is preserved in the archive and source modules. Its earlier metadata still referred to v10; v12 updates the package metadata without claiming a previously released v11 artifact.

- `pq.py`: native OpenSSL 3.5+ ML-DSA-65 and ML-KEM-768, no downgrade. Exportable private key bytes on ordinary PCs.
- `v11_ledger.py`: signed single-input asset DAG, owner signature, deterministic mint and fee allocations, 4..61 equal seats in 3f+1 groups. The legacy `research-only` genesis retains original v11 behavior. v12 new genesis adds CAR.
- `v11_bft.py`: persistent prepare/precommit/commit and certified view changes, bounded local progress driver and lost-commit reconstruction. Not a complete formal proof of Basic HotStuff or an autonomous Internet pacemaker.
- `v11_admission.py`: local TAP path policy; proofs are not part of legacy v11 ledger validity. Superseded for v12 by direct signed consensus-validity evidence.
- `v11_mesh.py`: signed bounded pull-gossip of finalized receipts, arbitrary relay membership, controlled IPv4 network allowlist. Not Internet hardened.
- `v11_privacy.py`: ML-KEM encrypted/padded memos, not hidden amounts or ownership.
- `v11_accountability.py`: evidence of equivocation; no automatic unsafe roster mutation.
- `v11_rpc.py` and `v11_lab.py`: controlled signed driver RPC and reference lab. v12 adds paged RPC for long verified histories, without exposing public signing endpoints.

The prior v11 results in `research/v11/` include 82 new tests, a model report and a real loopback network smoke test. The regression results in v12 separately cover the preserved branches. Safety is conditional on historical quorum honesty, retained state, and network availability; unanchored fresh clients remain vulnerable to stolen historical quorums. No real money.
