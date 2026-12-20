# Testnet observations · 20 December 2026

Companion to [draft 2.0](../../../../docs/whitepaper/omunta-whitepaper.md). These observations concern the Adaptive Q7 test chain, not a deployment of PoCC.

## Two read-only ledger samples

Both VPS nodes reported register step 466 before and after the query, round 211, 60 skipped slots, head `f8f346c04a0e94a955fa710d8d4dfa10c26b858d353457db98cf2a022f9be336`. Both reported local supply conservation. Each stored 210 registry claims, 106 coin decisions and 106 distinct transactions with all inputs decided for the same transaction. Each local pending queue was empty. Claims count separately from payments. This sample excludes submissions which left no stored decision.

For each record in coin_decisions, decode the transaction and take the lowercase SHA-256 hex of its S.store serialization. Map its input coin key to that digest. Group by digest, then check every input against the map. SHA-256 of the concatenation of sorted distinct ASCII hex digests, without delimiters, was `7ed87053b8aa7a0da34d122b8355bf610e1db6ada41aafdb02b2022fe28926ea` on both hosts. This is a comparison of stored payloads, not an independent certificate audit. [Serial timings](../wan-02/payments.csv) and [remote visibility](../wan-02/visibility.csv) were recorded earlier.

## Election 10

[election.csv](election.csv) counts responses and distinct observed register heads across 28 processes and the seed. Times are UTC. The processes share infrastructure. Polls are sequential observations, not simultaneous network snapshots. The active seat count in the registry was 20 at round 200. No replacement was observed. Incomplete polling does not prove a node outage.

## Isolated fault injection

[Simulation aggregates](faults.json) at a6c7d485 use 28 Guardians, three observers and simulated time. Seed 22 is the negative control. For relay suppression the single-entry observation lasted 13 seconds. The alternate path resubmitted the same signed payment at three seconds. No operator was banned for silence. These experiments were separate from the live election. See also the [PoCC replay](../../sybil/docker-rates.json) and [WAN incident report](../wan-03/README.md).
