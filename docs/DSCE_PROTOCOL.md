# C³T Cash v0.10 — Distributed State Continuity Engine (DSCE)

**Executable research branch, new Genesis and domain `C3T-CASH/DSCE/v1/ed25519`. No production use.** This replaces the seal-erasure dependency of the v0.9 path with a replicated write-once register. The prior branch is retained for comparison, not silently upgraded. No existing balance is migrated. The proposal is based on Byzantine quorum intersection, not new cryptographic primitives; novelty is unestablished.

## 1. Design / decision record

User requirement: every participant can use a normal computer/server, with no mandatory HSM or TPM. A software process cannot prove that a private key was never copied, or that its entire system was not rolled back. Do not design safety around that assertion. Ordinary SQLite durability is for crash recovery, not hardware anti-rollback.

DSCE has two logically and operationally separate roles:

1. Transaction witnesses (7 per input): attest deterministic validity, including TAP handoff and local earliest mint time. An authorization is **not finality**, and these stateless witnesses may sign more than one valid competing proposal. Old copied witness keys cannot, by themselves, create a final receipt. No per-object secret or enrollment bundle.
2. Continuity guards (groups of 7): independently validate the same full input history and proposal, verify 5 witness endorsements, and lock the input to one decision in durable storage before releasing a guard signature. A final receipt requires 5 distinct guard signatures from that input's group. All guards remain ordinary software identities.

A local controller collects proofs but has no decision right. Any verifier with an authenticated genesis fingerprint can validate a receipt. A local cluster contains 7 witnesses + 7 guards by default. **Two distinct keys do not prove two independent operators.** All nodes on one physical host share failure domains.

## 2. Genesis and object assignment

`g={base,guard_groups}`. Base has the same exact fields as legacy except `version=DSCE DOMAIN`, fixed values `initial_units=0`, `initial_reward=2000000000` atoms, `halving=420420`, `round_seconds=300`, `network=research-only`, unique seven initial witness keys and seven disjoint payout keys, nonce, start Unix time. Genesis fingerprint `pin=H(g)`. `mint_root=H(dm('mint-root',H(g)))`. There are no initial coins, no admin key or founder override. The initial authenticated manifest and independently operated guards are explicit trust assumptions.

`guard_groups`: 1–8 lists of 7 Ed25519 public keys. Every key is distinct across groups and disjoint from initial witness/payout keys. TAP successors cannot introduce guard keys into witness/payout roles. Assignment for object `o` is `int(H(dm('guard-group',pin,o)),16) mod group_count`. It is fixed for that object. An adversary can grind an input ID toward a group; security therefore requires **every eligible group** to satisfy the declared bound. Hash assignment is load distribution, not identity resistance or random-committee security.

The guardian roster is pinned and **not dynamically reconfigurable in v0.10**. TAP remains active for transaction witness handoffs only. A fixed genesis guardian group is a new federation and potential bottleneck. A truly open system and secure guardian turnover remain research blockers, not solved by adding IPs or rotating randomly.

## 3. Wire and validity

Legacy strict canonical codec (ASCII JSON, sorted keys, bounded ints, no floats/duplicates; max 2 MiB and 256 records) and SHA3-256 `H` remain. `dm(tag,*args)=[DSCE_DOMAIN,tag,*args]`. All proof signatures are Ed25519. No PQ claim. `core={chain,input,kind,nonce,outputs,replacement}` and child IDs reuse legacy deterministic child derivation with `chain=H(g)` bound in core; `body={core,owner_sig}`; no `bundles`, seals, per-coin private keys or enroll RPC. Spend signature `dm('owner-spend',H(core))`. Decision `H(dm('decision',body))`.

The legacy deterministic `children()` validator implements value conservation, output bounds (max 8), TAP validation, reward calculation, mint successor and coin/mint handoff. DSCE adds role-disjointness and deterministic mint nonce `H(dm('deterministic-mint',pin,input))`. Handoff consumes the parent and preserves owner/amount or mint epoch, replacing one witness with a valid TAP proof. Ownerless handoff remains a governance/availability risk because it can race an owner spend. Mint handoff never creates coins. No merge, fee or burn in this branch.

`authorize` signatures: `dm('authorize',pin,input,decision)`; require >=5 distinct mapped witness slots. `accept` signatures: `dm('lock',pin,input,decision)`; require >=5 distinct mapped guard slots. A final record is `{body,authorization,continuity}` with two signature maps. Every signature, role, input, chain and decision is validated, regardless of peer count. Existing legacy certificates cannot be interpreted as DSCE certificates. TAP edges and child ID derivation are legacy-domain functions bound to the new chain fingerprint; distinct genesis prevents replay.

`Ledger` verifies the prefix from the pinned genesis. Reject missing/consumed inputs, invalid ownership, inflated spend, wrong reward, incorrect handoff, invalid quorum, extra fields and nonconservation. Independent outputs can be processed in either dependency-valid order. No global total ordering is imposed; canonical proof serialization is a local choice. Offline proof verification validates issuance arithmetic, not real wall clock; both signer roles reject early mint at their respective local clocks. Bounded honest-clock error is assumed for timing; epoch 0 is due at start, epoch e at start+300e. Catch-up policy and robust time source remain open.

## 4. Durable guard register

`dsce_store.Node`: one process lock and SQLite state DB per pinned identity; no automatic DB recreation; fresh provisioning only. `votes` table primary key input, stores decision hash, complete bounded prefix, body, valid authorization map, exact guard signature. `finals` separately stores a complete verified receipt/prefix; it cannot overwrite a competing final value. A vote cannot change or be erased by the API, even after a timeout or losing a race. A guard who sees a valid different final receipt may retain both its losing vote and that receipt; it cannot emit a conflicting new signature.

```
validate supplied prefix against pinned Genesis
validate proposal and five transaction endorsements
check local time for mint
BEGIN IMMEDIATE
  reject if known final differs
  reject if existing vote differs
  if existing same vote, retrieve exact signature
  else sign and INSERT immutable vote + full evidence
COMMIT (WAL, synchronous=FULL)
release signature only after successful commit
```

No network-wide key service, secure hardware, key-destruction assumption, deterministic regeneration or magic filesystem protection. Standard software identity key is copyable and therefore counted as Byzantine upon compromise. Missing DB is fail-closed; restoring a valid older entire DB may not be locally detectable. The group-level proof, not local impossibility of rollback, is the safety boundary. Do not restore guard disks blindly; recover and publish verifiable known receipts where possible. If stale/unknown guard history cannot be reconciled, quarantine it and treat it as faulty. The implementation cannot cryptographically certify a full rollback-free restore.

`publish`: verify full receipt independently and durably retain it; receiving a valid receipt does not require trusting the sender. `fetch`: returns locally stored vote and/or final proof for a specified object. The caller must verify all returned data. No confirmation count from arbitrary relays. Database/identity loss may remove a seat; no emergency recreation or quorum reduction. Filesystem-level disaster resilience, authenticated multi-host transport, resource hardening and independently operated replicas are not certified.

## 5. Conditional safety argument

For a fixed input o, its guard group G contains 7 identities. Any two valid final receipt signer sets A,B have >=5 distinct keys, hence `|A ∩ B| >= 5+5-7 = 3`. Assume at most **two distinct guardian identities over the lifetime of o** can ever produce conflicting signatures (arbitrary process compromise, copied keys, rollback, malicious operator, etc.). At least one signer in the intersection is honest across both decisions and never signs two different values for o. Contradiction. Thus at most one different value can receive a final certificate for o under the stated assumptions.

This argument is independent of the number of untrusted relays or invalid witness endorsements. Even if all original transaction-witness private keys are later available, they cannot forge a valid guardian certificate. Independent deterministic validation still rejects forged owner authorization/amount. Inductively from an authentic genesis, each minted/spent object has one accepted successor transition, assuming cryptographic primitives and safe groups for all relevant ancestors. This is a conditional register proof, not formal verification of the full distributed protocol.

A valid final proof cannot be overturned by a majority of peers merely stating otherwise. Two valid conflicting final certificates are proof that assumptions were violated; there is no legitimate winner selection rule in this prototype. A client with an earlier retained proof can detect that conflict, but a fresh client shown only one valid forged alternative after 3 guard keys were compromised cannot distinguish it. Three distinct guard keys compromised sequentially over years suffice, even if never concurrently compromised. The static lifetime bound is strong. This is exactly the long-range research gap, not an unconditional solution.

## 6. Recovery, freshness and split cases

- `recover(g,pin,obj,peers)` verifies returned full final receipts or aggregates independently stored signed votes for the same body. It creates no new vote. It requires a complete certificate (>=5 votes or one self-verifying complete proof), detects competing valid full certificates, refuses if insufficient.
- `resume_from_votes(...,expected,peers)` requires an explicit expected decision hash and authenticated archived proposal. It can re-submit exactly that proposal to available guards and complete missing votes, never choose an alternative, clear locks or lower quorum. A conflicting existing final decision is rejected. Partial authorization alone is not finality.
- Controller journals the exact body/prefix before sending and authorization before accepting. A different local payment cannot silently replace it. The controller is replaceable: archived votes/proofs support reconstruction after coordinator death.
- `merge_histories` independently validates each supplied prefix, merges compatible records by input and topologically sorts; same decision with different valid quorum subsets is compatible. Different decisions consuming the same input are a fatal conflict. `History` stores known verified proofs by atomic replace/fsync and does not replace them with a stale prefix; its own retained-storage assumption is explicit. `bootstrap` ignores invalid prefixes, merges valid compatible ones, never claims latest history from their count. Losing all peers or client storage defeats knowledge of omitted updates.
- `status`: caller sends fresh random 256-bit nonce; guards sign `dm('read',pin,input,nonce,status,value)`, where status is `UNLOCKED` with null value or `LOCKED` with a decision hash. `QUORUM_OBSERVED_UNLOCKED` means 5 valid unlocked responses to this challenge; if an input had already finalized before the challenge and <=2 distinct guards can equivocate, such a quorum is impossible by intersection. Responses may be concurrent with a new spend; do not treat as future availability or a payment confirmation. No quorum => `VERIFIED_PREFIX`, freshness unknown. A hidden finalized history may remain unavailable during eclipse.

Availability is conditional on five responsive honest witnesses, five responsive honest assigned guards, a unique proposal that they can all validate, and accessible input history. The guard register never unlocks. Conflicting proposals can split guards into 4:3 or 3:2:2 with no quorum; **even a partition of otherwise honest guards may cause a permanent stall when there are competing proposals**. Other independent objects may still progress. The legacy view-change logic does not automatically transfer to this new protocol. A rigorously modeled safe view-change mechanism on the guard layer is a P0 issue. Simply expiring a lock is unsafe. Network partitions with fewer than five accessible guards fail closed. There is no global liveness proof.

## 7. Local transport and remaining gates

`dsce_rpc` and `dsce_lab` use loopback-only bounded token-authenticated HTTP RPC, not internet P2P, discovery, TLS, or autonomous consensus. Host key files are unencrypted lab secrets. There are no production deployment guarantees. Legacy `c3t` / `c3t-lab` commands stay on v0.9; DSCE uses explicit `c3t-dsce` / `c3t-dsce-lab`. Ordinary PCs suffice; the provided POSIX reference is tested on Linux only. See roadmap for guardian membership, adaptive safety, view-change, time, data availability, parser limits, real network and audits.

## 8. Background literature (not a novelty claim)

- Malkhi & Reiter, *Byzantine quorum systems*, Distributed Computing 11 (1998), pp. 203–213, DOI [10.1007/s004460050050](https://doi.org/10.1007/s004460050050). Quorum safety/availability and Byzantine intersections.
- Guerraoui et al., *The consensus number of a cryptocurrency*, Distributed Computing 35 (2022), DOI [10.1007/s00446-021-00399-2](https://doi.org/10.1007/s00446-021-00399-2). Asset transfer can avoid a global total order under its own assumptions. It does not prove DSCE safety or permissionless membership.
- Existing TAP, PBFT and historical key-erasure background remains in `SOURCES.md` and prior archives. The new prototype intentionally does not import proof guarantees from these papers without showing model compatibility.
