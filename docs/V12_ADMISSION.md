# v0.12 — Capacity-Constrained Admission Registry (CAR)

Research protocol, fresh authenticated genesis only. This is a conservative strengthening of the previous TAP admission experiment. The main change is that an honest full node independently verifies admission, instead of assuming that old Guardians checked a separate local policy.

## Scope and trust boundary

The previous `v11_admission.TAPPolicy` accepted candidate-specific disjoint trust paths as a local Guardian policy. A final receipt did not carry that policy's evidence. It also allowed an entirely different next roster for each coin. CAR makes the global *emission* roster the source of new authorized groups. Individual coin histories remain independent, except for explicit registry dependencies on migration.

Direct endorsements are length-one trust paths. We deliberately avoid delegating admission power to unauthenticated intermediate keys. The topology is the graph of meaningful, signed trust attestations, NOT observed TCP neighbors. A signature is evidence of an assertion, not evidence that the signer knows an independent human operator. No claim of scientific novelty is made.

## State and invariants

The v12 genesis uses `network=research-v12-admission` within the PQ wire domain. Its hash is independently authenticated by participants. Initial roster/payout keys are configured in genesis; there is no separate founder/master signing key. Initial supply is zero. It must be stressed that genesis operator independence is an external assumption.

Mint state extends v11 with:

- `last_rotation_epoch`: number of finalized mint rounds at last roster replacement (initial 0).
- `seat_since`: epoch of the last replacement per ordered seat (0 denotes genesis incumbent).
- `used_key_tags`: sorted domain-separated SHA3-512 tags of every authorized mint signing/payout key, including retired ones.
- `registry_ref`, `registry_version`: monotonically advancing authorized roster reference and version. Genesis version 0 is pinned; each mint rotation creates the next reference.

At every valid mint state:

1. Number of active mint seats is genesis N, where N=3f+1, 4<=N<=61.
2. The quorum Q=2f+1 counts distinct ordered seats, not public keys chosen by a candidate.
3. Each roster key and each payout key is distinct within the current configuration; the two sets do not overlap.
4. Rotation replaces precisely one seat and its payout; all other seat/payout pairs stay unchanged. Both replacement keys must be fresh with respect to the entire mint registry history.
5. Rotation does not increment emission epoch, mint any funds, or change the currency rules. Every successful mint round uses exactly the deterministic allocation for the active roster.
6. Consecutive mint rotations require at least C=288 finalized emission rounds. With initial last_rotation_epoch=0, no rotation before epoch 288. This is a sequence bound, not a trusted wall clock.
7. Candidate and payout ownership are verified with ML-DSA-65. At least Q current seats directly endorse the exact application; at least f+1 endorsing seats must be mature. Genesis seats are mature; a replaced seat becomes mature after 2f*C additional finalized rounds. It can vote and earn from its admitted configuration before maturity; maturity is only a sponsorship condition.
8. The successor roster supplies a readiness quorum Q. The previous roster finalizes the exact transition using persistent v11 prepare/precommit/commit. A rotation competes with a mint transition for the same mint input; there is no independent admission chain that can race it.
9. All admission evidence is included in the certified transition. Full nodes, relays, BFT Guardians, readiness checks, recovery and replay independently enforce it.

### Application message binding

`unsigned(core)` excludes only the `admission` proof. The core includes chain pin, current mint input, nonce, kind, output list, fee, and exact successor config. Candidate/payout proofs sign a role-specific domain and digest of that unsigned core. Each sponsor signs a separate domain with unsigned-core digest, application-proof digest and canonical seat index. Full consensus binds the complete core including the proofs.

There is no self-authorization by a newly generated key, no inferred independence from IP address, no payment or stake required, and no lottery over arbitrarily generated candidates. An applicant is free to generate a signed proposal, but admission is federated. Multiple encodings of independently signed proofs can give distinct core hashes; they are competing proposals for the same input, not a random beacon or additional seats. Do not use proof IDs as unbiased randomness.

## Conditional safety argument

Let b<=f old seats be adversarial for this decision. A valid sponsor quorum contains at least Q-b>=f+1 honest seats; the mature-sponsor rule guarantees at least one mature honest seat when the fault bound holds. An outsider with 1,500 or a million keys cannot sign an honest current seat's message without its key or approval. The candidate cannot choose the roster used for verification.

In a directed trust graph with b corrupt roots and g distinct honest direct endorsements to the adversarial candidates, no candidate can get Q signatures if g<Q-b. Arbitrary internal Sybil edges add zero direct root endorsements. This is a cut-capacity statement about actual trust attestations, not a measured real-world trust graph. At g>=Q-b, a targeted candidate may receive enough endorsements; the model cannot determine the person's honesty.

For one valid history, two Q-sized old commit quorums intersect in at least 2Q-N=f+1 seats. Under the historical fault bound and durable non-equivocating state, the usual intersection argument prevents conflicting same-input decisions (the complete multiview implementation still requires formal verification). Serial rotation plus one-seat rule yields at most floor(E/C) replacements by mint epoch E. If all admitted replacements are bad, starting with b bad seats, crossing f can take only f-b+1 accepted replacements. Rate limits slow that attack; they do not prevent it. The model also cannot prevent direct compromise of an existing seat.

Probation adds time diversity to the sponsorship set, not human independence. It can temporarily block admissions when many mature seats are unavailable; it never lowers the payment quorum. A blocking group of f+1 incumbents can censor admissions or stall consensus. Existing authorizers can act as a cartel, so admission is NOT permissionless. Current rewards also create a potential incumbent incentive to deny entrants.

## Coin migration

Each coin carries the registry reference/version of its authorized group. A normal spend preserves that group for its outputs. To move an old coin to a newer group, its owner proposes a rotate core containing an already-certified mint registry reference and exact corresponding config. The reference must exist in the verifier's registry and have a strictly greater version. The transition requires owner signature, old group commit and new group readiness. It preserves value and owner exactly. No separate applicant-created group can be installed on a coin. Migration creates a dependency on the mint rotation receipt; replay/merge checks both ancestry and registry dependencies.

This is not automatic migration of all outstanding coins. An owner must participate and the old group must remain available. Historical groups can still receive fees for their existing coins until migration. A retired mint key may still be authorized for an old coin; historical key compromise is unresolved. A fresh client needs an authenticated genesis and, against stolen historical quorums, an independently authenticated checkpoint. Registry references cannot prove global freshness during isolation.

## Bounded transport

The legacy full-history RPC could not carry 288 signed mint receipts within its 2 MiB frame. `PagedRemoteGuardian` obtains a signed inventory, sends missing records in bounded batches (<=16, conservative byte budget), and calls the existing BFT methods with an empty incoming prefix after synchronization. `Guardian.ingest` independently validates each receipt, rejects missing ancestry, is idempotent on identical known decisions, and persists the batch transactionally. Known decisions cannot be overwritten by inventory claims. Retrieval of history and recovery evidence is paged. All methods use the existing signed driver RPC and explicit allowlist. It is not safe for public Internet exposure.

The full ledger still has a 4096-record limit, performs expensive replay and lacks pruning, compact proofs, and independently replicated durable availability. Bounded sync solves a specific frame issue, not scalability. Very large phase/evidence combinations may still hit wire limits. Only small-group long-history TCP was tested; 31/61-seat admission proof validation is tested separately.

## Operator workflow

This workflow assumes a fresh **v12** genesis and a trusted pin distributed independently; a JSONL file contains one verified, ordered receipt per line. It needs a currently eligible mint parent. Files are proposals and public signatures, not finalized decisions. Do not distribute any `.key` files.

1. Candidate (ordinary PC): `c3t-admission candidate-init --dir candidate`
2. View current registry: `c3t-admission status --genesis genesis.json --pin "$PIN" --history receipts.jsonl`
3. Candidate builds proposal: `c3t-admission application --genesis genesis.json --pin "$PIN" --history receipts.jsonl --slot 0 --candidate-dir candidate --out application.json`
4. Each independent old operator verifies the same application, does its independent human/operator trust review, and explicitly endorses it on its own host: `c3t-admission endorse --genesis genesis.json --pin "$PIN" --history receipts.jsonl --application application.json --guardian-key /path/to/own/identity.key --confirm-independent-review --out endorsement.json`. The flag is an operator assertion, not automated identity verification.
5. Anyone can assemble sufficient public endorsements: `c3t-admission assemble --genesis genesis.json --pin "$PIN" --history receipts.jsonl --application application.json --endorsement e1.json --endorsement e2.json --endorsement e3.json --out rotation-core.json` (three only suffices for N=4; 21 for N=31, plus maturity condition).
6. An authorized research driver passes the assembled core to `v11_bft.readiness(ledger, core, successor_peers)`, then `v11_ledger.body(core, ready=readiness)`, then `v11_bft.progress(ledger, body, previous_peers)`. `ledger.apply(receipt)` independently verifies it. Use `v11_rpc.PagedRemoteGuardian` for long histories. New successor Guardian storage must be provisioned by its own operator using `v11_bft.provision(path, pin, candidate_secret)`; never copy candidate secrets between operators. All driver RPC remains controlled-LAN only. See executable tests for full setup.
7. A stale proposal is rejected if the mint parent changes. Rebuild and obtain new endorsements; there is no automatic persistent candidate queue. The offline tool does not finalize any proposal or configure remote peers for you.

To construct a v12 genesis in Python:

```python
from c3t_cash import v12_admission as A, v11_ledger as L
# Public keys supplied by independently verified operators, never generate a
# production roster from one machine. For local research synthetic keys are OK.
g = A.genesis(guardian_public_keys, payout_public_keys)
pin = L.digest(g)
ledger = L.Ledger(g, pin)
```

To generate a migration proposal use `c3t-admission migration --genesis ... --pin ... --history ... --coin ... --registry-ref ... --out migration.json`; the owner must sign it and both rosters must participate as above.

## Design decisions left deliberately unresolved

The system has no proof of personhood, permissionless economic resource or hardware attestation requirement. We cannot honestly establish operator uniqueness from software-generated keys. Replacing the authorization model requires an explicit new external assumption (for example independently administered credentials or a scarce resource) and its own security/liveness proof. The current model is an auditable federation, not a finished replacement for Bitcoin's permissionless admission.
