# v0.20 research profiles

| Genesis profile | Certified ledger | Audit credits | Membership |
| --- | --- | --- | --- |
| `testnet`, `accelerated-test` | v0.19 reference format and monetary rule | None | v0.19 reference rules |
| `v20-conservative` | 300 s slots, skips missed slots, original Guardian accounting | Zero payable atoms and zero qualification credit | Existing seats, certified retirement, inactivity removal and convictions |
| `v20-experiment` | Accelerated test slots, original Guardian accounting, 51,840-round reserve and 105,120-round recycling vesting | Zero payable atoms and zero qualification credit | Same restrictions as conservative |
| `v20-weighted-experiment` | Configured split for certified Guardian service and quorum-attested Full Node deliveries | Zero payable atoms and zero qualification credit | Fixed economic roster and Guardian geometry at genesis |

Genesis includes the profile and, for the weighted experiment, the allocation policy and approved public keys. A modified profile or roster changes the fingerprint and therefore the signing domain. Start each v0.20 chain in a fresh data directory. No migration of balances or automatic cross-profile claims is provided. The `C3T/v0.19` signature envelope remains in use for unchanged consensus objects. New application signatures have their own v0.20 domains.

A Full Node validates and serves history. An active Guardian Node also votes under the configured flat and regional thresholds and the persistent signer journal. The wallet verifies as a client. Independent coin histories, historical configuration certificates and the conflict halt remain in use. Research profiles use test units only.
