# v0.18 release gates

| Area | State | Acceptance before production |
|---|---|---|
| Conservation, integer accounting, seat quotas | Isolated v18 credit ledger, tested | Integrate monetary UTXOs and claims, fees, state commitment and replay without double minting; prove all transitions |
| Permanent lineage | Known keys tracked, rotations certified | Authenticated independent admission; scalable history/pruning; secure recovery of compromised keys; never infer a human from a key |
| Maturity | Candidate-only service credits, time and earned reserve gates | Verify useful work/fair receipt inclusion; analyze low/zero subsidy, sustained active reserves, bootstrapping from genesis, safe dynamic growth |
| Retirement | Liability tail, fixed threshold | Safe recovery of lost/unavailable signers and removal while preserving old/new quorum safety and liveness |
| Evidence gossip | Verified persistent pool; independent relays, localhost TCP | Public authenticated/rate-limited transport, eclipse/DDoS tests, evidence retention/availability and safe deterministic inclusion |
| Censorship | Honest local signers veto omitted known proof batches | Prove inclusion under explicit fault/synchrony assumptions; robust safe view change; no guarantee against a fully corrupt quorum |
| Economics | Correct overlap-specific nominal exposure, no burning | Adversarial incentive model with opportunity costs, collusion, price volatility, stolen keys, repeated aliases, missed receipts and post-vesting attacks |
| Protocol integration | Separate research branch, fixed regional geometry | Integrate with v12 monetary engine, v13 RIOC, v15/v16 structural audits and v11 consensus with formally reviewed compatible transitions |
| Mainnet | BLOCKED | Full protocol proof, audits, independent real hosts, public testnet, stable secure software, no known critical gaps |
