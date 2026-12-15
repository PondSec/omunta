# v0.17 release gates

| Gate | State / acceptance criterion |
|---|---|
| PoEA reserve accounting | Reference implemented; integrate with the spendable monetary ledger, make locked outputs unspendable, define fee accounting without double issuance, certify and test state root/claim conservation. |
| Proof-carrying gossip | Loopback TCP verified; add public peer discovery, authenticated/limited endpoints, resource budgets, adversarial WAN tests and independent processes/hosts. |
| Revocation | Logical removal for fixed roster after a certified proof; do not lower denominator. Prove safe old/new committee handoff including liability transfer, and handle insufficient eligible quorum without reopening spent states. |
| Proof inclusion | Local signer veto only. Prove a safe view-change mechanism, bound proof/certificate size, prevent denial of service from divergent pools, prove inclusion liveness under explicit assumptions. |
| Reward fairness | Receipt proves signature on state/round, not actual continuous work. Design and test inclusion fairness and service verification; no redistribution of missing shares in this experiment. |
| Attacker economics | Nominal exposure only. Test censorship, pre-funded bribes, external short positions, post-vesting historical compromise, new key aliases, and owner vs attacker loss. No guaranteed loss to a thief of a signing key. |
| Genesis/time | Initially empty reserve; no deterrence from unearned credits. Prove time pacing, safe catch-up, post-halving/terminal fees and release liveness. |
| Sybil/region independence | OPEN. RIOC and v16 audits are conditional. No balance-weighted seats, no hardware or reserve-space requirement. A new key is not proof of an independent operator. |
| Historical security | OPEN. Cumulative historical quorum compromise and full host rollback are not solved. Keep authenticated checkpoints as explicit research assumptions. |
| Full integration | OPEN. Multi-input atomicity, public network, complete consensus/formal verification, privacy, PQ end-to-end review, external audits. Mainnet is blocked. |
