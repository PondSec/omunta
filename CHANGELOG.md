# Changelog

## 0.8.0a1 — Research alpha

- Integrated single-input asset ledger, serial emission object and exact 20 C3T / 420420 rounds / 300 second monetary defaults.
- Native volatile seal keys with guarded allocation, mandatory memory locking, explicit zeroization and native target-buffer verification; signature domain restriction and final-value binding.
- Durable commit/receipt staging, idempotent seal replay and recovery of an interrupted coordinator's commit proof; actual abrupt-exit regression tests.
- Five-of-seven child commitments (instead of requiring all seven live); no automatic threshold downgrade. Invalid Byzantine replies cannot poison an honest collected quorum.
- Signed TAP and certified coin/mint single-slot handoff; mint handoff retains epoch and zero issuance. Cross-branch malicious key reuse becomes evidence rather than order-dependent rejection.
- Local bounded TCP RPC, proof relays, native-memory diagnostic, manual lab CLI, pending proposal journal and automated smoke tests.
- Preserved earlier prototypes/results; explicit research gates, sources, tests and counterexamples. No mainnet support.
