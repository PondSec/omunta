# v0.14 next research gates

These are blocking gates, not a claim that the independence problem has been solved. They supersede any implied mainnet readiness from earlier experiments. Monetary code remains v12 research-only; RIOC and RBGE are optional isolated auditors/models.

| Gate | State | Acceptance evidence |
|---|---|---|
| RBGE-001: aliases cannot amplify fixed authenticated capacity | Model theorem and real-signature tests | Unique immutable resource IDs; rank independent of owner key; 1500 wrong-owner signed claims rejected; separate model adversarial concentration case |
| RBGE-002: genuine scarce resource proof | OPEN | Select reviewed proof-of-space protocol, native verifier, published test vectors, actual plots on ordinary PC/HDD/SSD; measure recomputation, parallelism and compression, proof verification DoS and quantum assumptions; no fake Merkle-only substitute |
| RBGE-003: common permissionless registry | OPEN | Native resource consensus with formally specified fork choice, dynamic admission, withholding, partition and availability tests; no incumbent veto or external issuer; attacker cannot submit arbitrary resource IDs |
| RBGE-004: unbiased election seed | OPEN | Define unpredictable, bounded-grinding epoch entropy with commitment ordering, liveness, timing and attacker-withholding proof; adversarial reruns; no untested signature hash beacon |
| RBGE-005: dynamic and historical safety | OPEN | Certified, independently verifiable state transfer without historic-key authority; actual long-range attack tests and canonical settlement anchor, explicit reorg/finality semantics; stale/new clients under partitions |
| RBGE-006: economic and operational security | OPEN | Real resources, startup attacker budgets, rental, pooling, centralized providers, adaptive corruptions, committee bandwidth, reward/availability model; no hidden PoS or mandatory security hardware |
| RBGE-007: integrated monetary research testnet | BLOCKED | Only after owner chooses resource tradeoff and RBGE-002..006 pass; no changes to 20/420420/300s without explicit approval; independently audited implementation, test-only genesis and no real funds |

Alternative if resource weighting is rejected: keep RIOC as a conditional, explicit-trust model or change the agreement target. There is no transcript-only proof of independent ownership in our threat model. Do not promise to close CAR-001 by increasing test counts or replacing Guardians with another opaque gatekeeper.
