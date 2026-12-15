> **Legacy v0.8/v0.9 security model.** The v0.10 branch has a separate model in [DSCE_PROTOCOL.md](DSCE_PROTOCOL.md).

# Threat model and security boundary

## v0.9 continuity assumptions

The optional SSE file-backed model keeps an independently retained anchor and wrapping-key vault per witness. It detects a stale/tampered DB when the trusted anchor remains current and permits live seal keys to survive ordinary restarts. It assumes no secret exfiltration, no rollback or clone of the anchor itself, and correct OS/process/durability. These are additional explicit assumptions, not proofs of independence. A copied wrapping key plus old ciphertext can generate signatures outside the software API; three jointly rolled-back seats can create two conflicting receipts. Both counterexamples are tested. See `SECURE_STATE_ENGINE.md` and `HARDWARE_GATE.md`.

## Claim discipline

C³T Cash aims to reduce the influence of arbitrary transport identities. It does NOT tolerate arbitrary compromise of 90% of all relevant voting authority. The architecture is a federated per-object quorum design with a conditional topological admission filter. No proof of new fundamental consensus primitive, unconditional trustlessness or superiority over Bitcoin. A malicious majority of transport peers and a malicious majority of authorizing witnesses are different adversary models. Under unlimited Sybils without a scarce resource, trusted external identity, or a graph trust assumption, public keys do not identify independent actors. Rotating random public keys cannot solve this.

## Assumptions

- Authentic pinned genesis and valid protocol implementation. Classical unforgeability of Ed25519, collision and preimage resistance for the chosen hash/domain. No large-scale cryptographically capable quantum adversary yet.
- Per relevant object: 7 distinct positions, threshold 5, at most 2 adversarial positions in the relevant exposure interval. Count cumulative key exposures before retirement, correlated hardware/admin compromise and malicious signers; not just simultaneous broken hosts. Different keys do not prove independent failure domains.
- Honest witnesses check all transition rules, persist locks, do not roll back and do not equivocate. At least three honest seal signers irrecoverably destroy the corresponding key after seal under the backend's explicit assumptions.
- Liveness requires 5 usable committed keys, valid data, enough responsive honest witnesses, appropriate clock assumptions for emission and eventual timely communication. A quorum can be prevented by partition, DDoS, lack of data, loss of keys or compromised seats. A bundle with exactly five entries is less fault-tolerant than seven entries.
- Admission graph: edges are signed explicit trust grants and roots authenticated. The set of malicious keys is unknown. The number of crossing trust grants is an assumed structural property, not observable as a reliable security score. A large graph or geographic diversity alone is not proof of honesty.
- Relays and requester/controller may lie, withhold, duplicate and reorder messages. Lab bearer credentials protect only local access; a malicious credential holder can abuse quota or view changes. Real public transport is outside implemented scope.

## Lemmas under assumptions

**Quorum intersection.** For any A and B of size 5 in a 7-element roster, |A intersect B| >= 3. If at most two can equivocate, at least one intersection signer is correct. This is necessary for conflict safety; it is not by itself a complete proof of multi-view protocol behavior. A later prepared value must be selected by the valid view-change rule. Earliest conflicting prepared-certificate argument is inherited from PBFT-style reasoning, subject to all conditions in the executable protocol and further formal analysis.

**Historical seal.** At least 3 of 5 seal signers are honest. If all three destroy the seal key, no more than 4 old keys can ever be recovered, insufficient for an alternative 5-key seal. Assumes no pre-existing alternative signature and no stored copies. Count all exposure of relevant keys, not only simultaneous compromised servers. Retaining a single honest copy may invalidate this bound.

**Admission cut.** If b roots lie inside adversarial region B and g directed edges from outside B to B exist in the candidate-specific trust graph, at most b+g vertex-disjoint rooted paths can reach that candidate (also <=7). Each path from outside B uses a distinct cut edge. With b=2 and g<=2, no five-path proof exists, even if region B has arbitrarily many internal identities. At g=3 a counterexample exists. The proof does not identify which edges cross the cut, measure real control or force g to stay small over time. Old quorum finality is an additional gate, not evidence that the new operator is honest. TAP is not the first graph-based Sybil defense; research novelty requires literature comparison and independent review.

**Local money invariants.** If the single mint lineage has at most one final successor per step and all validators enforce the reward function, no more than the cap can be created. If every Coin has at most one valid successor and spends/handoffs conserve input amount, conservation holds across its DAG. The bounded replay implementation checks conservation. This is conditional on finality and correct lineage, not proof against >2 compromised seats.

## Attack matrix

| Threat | Current mitigation | Residual risk |
|---|---|---|
| Million Sybil relays | No automatic quorum slots; pinned proof verifier | Eclipse, flooding, trusted-edge acquisition |
| 90 of 100 identities malicious | Only 2 of 7 seats malicious in model | 3 seats breaks conflict guarantee |
| Forged replies, wrong slot | Verify expected signer and domain before counting | Invalid data, resource cost, malicious valid vote |
| Unauthorized owner transfer | Wallet signature, input binding | Wallet theft/recovery not solved |
| Monetary inflation | Serialized mint state, exact arithmetic | Compromised mint quorum can fork valid-looking histories |
| Replay or alternate chain | Genesis hash, domain/object/phase | Authentic bootstrap and upgrade policy external |
| Double spend | Old quorum, lock, seal | Failure outside quorum/key assumptions |
| Split votes | Explicit signed view change | No autonomous pacemaker or complete liveness proof |
| Coordinator failure | Persistent proposal + witness commit outbox, optional durable seal capsules | Missing original body, lost vault or anchor, view conflict |
| Historic key theft | Separate per-object seal, native wipe | Snapshots, prior copy, hardware compromise |
| VM/database rollback | Optional SSE anchors logical DB and votes; stale independent DB restore rejected | Joint rollback/clone, privileged exfiltration, no physical monotonic guarantee |
| Failed/retired witnesses | Certified one-slot handoff | No old quorum => freeze rather than unsafe override |
| Stale bootstrap | Pinned genesis, nonce challenge | Genuine stale prefix or isolated honest client cannot learn hidden data |
| Invalid graph path | Domain-bound signatures, disjointness | Signed trust grants can be issued to an attacker |
| Early emission | Local-clock gate, five signatures | Clock skew, correlated time failure, offline cannot verify real time |
| Byzantine key reuse across branches | Local parent/sibling rules, cross-branch warning | Availability loss if reused keys erased; attribution and rotation needed |
| Resource exhaustion | Bounded messages, key quota, threads, relay quota | Authenticated quota exhaustion and slow-loris remain lab limitations |
| Quantum attacker | None for current Ed25519 | PQ migration is mandatory before claims |

## Explicit counterexamples

1. Three controlled slots {0,1,2}: cert A={0,1,2,3,4}, cert B={0,1,2,5,6}; the honest intersection is empty. Both five-signature certificates are cryptographically constructible.
2. Reducing the threshold to 4 after a timeout: certs {0,1,2,3} and {0,1,4,5} with two equivocators can coexist. Timeouts cannot safely identify crashed vs partitioned peers.
3. Historical seal: if one of the three supposedly erased honest keys survives, five old keys may be available; demonstrate with actual signature verification in model.
4. Admission: two bad roots and three independent crossing edges can generate five disjoint paths. An honest root can mistakenly authorize a malicious candidate.
5. A new node isolated by malicious peers cannot prove that a newer valid transition was not withheld. A fresh nonce does not prove absolute global recency.
6. In the legacy volatile backend a coordinated reboot can freeze a coin. In SSE, ordinary restarts preserve live keys, but losing enough vault/anchor domains can still freeze a coin. The reference refuses unsafe regeneration.
7. Restoring database, vault and anchor snapshots for three intersection seats can yield two complete conflicting receipts, even with no key forgery. Copying ciphertext and the corresponding secret wrapping key also bypasses the software policy; a current file anchor cannot stop offline signing.

## What the public claim can be

"Research prototype for federated object-level digital cash with topology-conditioned Sybil admission and independently verifiable seals. Tested under a specified fault model; no real value." Not "unhackable", "trustless", "90% Byzantine consensus", "provably quantum safe" or "Bitcoin replacement". Do not equate cryptographic integrity with distributed agreement. Independent review, formal protocol verification, actual independent failure domains, mature key backend and real networking are mandatory for a stronger claim.
