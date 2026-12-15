# Research history

The project originated in a discussion about building a more secure alternative to Bitcoin without relying on proof of work or stake. Joshua's drawing of clustered malicious nodes and local neighbors proposed that adversarial influence depends on topology rather than raw node count. The aim was to borrow the spirit of one-way functions: make a decision difficult to reverse even after compromise. Those are research motivations, not established theorems.

## Evolution

- **v0.1 / C³:** authenticated signed-message chains inspired by Dolev–Strong; synchrony-dependent 100-node model. Late messages/partitions reproduced inconsistent states. Archives contain original code and data.
- **v0.2–v0.4 / C³T Cash:** local and recursive neighborhood certificates, topology simulations and single-input payments with SQLite locks. Dense honest cores can provide intersecting certificates despite a large malicious relay population. Local agreement alone failed. Three corrupted trust positions reproduced a double spend. No global total ordering for independent transfers, motivated by asset-transfer research.
- **v0.5:** rotating finite trust positions with certified handoff; disjoint old/new key lists; recovery still limited; trust at admission remains an assumption.
- **v0.6:** one-time sealing key model; historical key exposure counterexample when backups exist. Idealized key erasure, not real software wiping.
- **v0.7:** signed vertex-disjoint TAP paths, conditional graph-cut bound, serial emission/halving prototype, view changes, bootstrap challenges and historical seal proof. Separate prototypes. The 400 historical graphs are reproduced in the v0.8 stress script with current proof format.
- **v0.8:** executable integrated reference, real guarded native-memory key erasure and durable public receipt staging, certified single-position handoffs for mint and coin, exact 20/420420/300 monetary parameters, local RPC and wallet controller, repeatable real-process crash and integration tests. No production trustless membership or HSM backend.

## Artifacts

`research/archive/` includes the earlier v0.1 source/result, v0.4, v0.6 and v0.7 ZIPs unchanged. The v0.6 archive includes v0.2 graph source and raw results. `research/v07/` contains the separate v0.7 code, data and documentation for convenient inspection. Do not mix signature domains across prototypes. The archived reports are historical evidence, not proof that all old experiments were re-run in v0.8. The current report distinguishes new executions from previous results. No names, tokens, private keys or live wallet data are necessary in the repo.

## Naming

C³T Cash (ASCII C3T Cash), Cryptographic Consistency Consensus — Topological Cash, is the working project name. No trademark availability or legal review has been performed. The research architecture builds on known graph trust and Byzantine protocols. Independent novelty review is open.

## v0.9 — Secure State Engine

Added opt-in durable guarded-key capsules, per-object wrapping keys, independently retained logical state anchor, crash-reconciled pending/commit protocol, and explicit negative tests for joint rollback and forbidden secret copies. Ordinary restart issue addressed in software reference; the original HSM acceptance gate remains open. Public v0.8 wire domain and monetary policy unchanged. Previous supplied ZIP archived in `research/archive`.
