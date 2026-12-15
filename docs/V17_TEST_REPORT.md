# v0.17 executed research evidence

All tests concern a research-only branch; a passing counterexample test means the documented unsafe condition was reproduced, not that it was prevented.

| Run | Result | Artifact |
|---|---:|---|
| `python -m pytest -q tests/test_poea.py` | 49 passed | `research/v17/pytest-poea.log`, `.xml` |
| Targeted v16, regional quorum, RIOC, operator credential, resource election, policy/codec regression | 299 passed | `research/v17/pytest-regression.log`, `.xml` |
| Independent accounting model | 3,888 exhaustive five-round histories / 19,440 steps | `research/v17/poea-model.json` |
| Seeded model | 500 histories / 29,719 steps, 4--31 seats | same |
| Economic exposure model | 64 hypothetical scenarios | same |
| Local TCP demo | seven independent database stores and seven loopback servers, six hops, all quarantine and certified revocation | `research/v17/gossip-demo.json` |

Unit/integration suite includes a full 51,840-round book exercise, exact rounding and conservation, partial participation, halving/zero rewards, burn before release at boundary, replay, late proofs with zero remaining reserve, malformed proofs/receipts, cross-context proof rejection, duplicate vote observation, persistent journal and concurrency, full journal clone counterexample, TCP conflict freeze, restart, partition healing and automatic polling. Real ML-DSA committee cases have 31, 28 and 100 keys; 1,500 repeated valid proofs are deduplicated and 1,500 deliberately mutated signatures rejected. The seven-node TCP scenarios are multiple localhost servers with independent SQLite databases, **not** seven independently hosted computers or physical fault domains. The certificate is assembled by a test harness; no autonomous consensus claim.

The 180-day initial constant-emission model with all 217 seats participating has a nominal reserve of 476,928 C3T; 73 equally earning keys correspond to about 160,441 C3T of reserve. This assumes all those keys' reserves can actually be burned on time. No market price, guaranteed attacker expense or independent-operator count follows. Full older suite was not rerun. No external security audit, production release, formal end-to-end proof, public-network load test, fee/UTXO integration or long-range solution is claimed.

Reproduce: `pip install -e '.[research]'` on Python >=3.11 and native OpenSSL 3.5+; `make poea`. GitLab CI configuration supplied, not executed on user's GitLab instance.
