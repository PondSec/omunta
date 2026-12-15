> **Legacy v0.8/v0.9 wire protocol.** The new, incompatible v0.10 DSCE branch is specified in [DSCE_PROTOCOL.md](DSCE_PROTOCOL.md). This document remains authoritative for legacy proofs only.

# C³T Cash v0.9 — executable reference specification (v0.8 wire domain)

Status: research alpha, incompatible with earlier sketches. This describes the current implementation, not a proven complete production protocol. `C3T-CASH/research/v08/ed25519` is the exact domain constant. Every implementation must preserve exact consensus bytes or explicitly use a new version. See security assumptions before interpreting a receipt as a guarantee.

## 1. Objects and identities

A chain starts at a pinned manifest hash. Transport relays have no voting rights. Each object has a roster of seven unique Ed25519 identity public keys and seven positional seal-key entries; at least five seal entries must be present. A present entry is a distinct 32-byte public key, identity-signed enrollment and proof of possession signed by the seal key. A missing entry is null and cannot contribute a seal. Current alpha: 7 positions, threshold 5, maximum two adversarial positions; availability requires five suitable live keys as well as suitable network communication. A five-entry child can be more fragile than a seven-entry child. Prefer all independently responsive keys; no unconditional liveness if only five chosen keys include unavailable or Byzantine positions. No key silently fills a null slot.

Identity keys are persistent in the lab; seal keys are random native keys with separate purpose. v0.9 optionally persists active seal keys as authenticated encrypted capsules and binds durable consensus state to a separately retained anchor; see `SECURE_STATE_ENGINE.md`. The public wire domain remains v0.8 for proof compatibility. Wallet authorization is a separate key. A transport identity is not a seat. This is a federated authorization model, not PoW, PoS or automatically permissionless consensus.

## 2. Wire encoding

`encode`: ASCII JSON, recursively sorted dictionary keys, separators comma and colon without whitespace, ASCII escaping, no floats or NaN, bounded integer magnitude at most 2^63-1, strings ASCII, nesting depth <=40, individual map/list <=8192 entries, total message <=2 MiB. Duplicate map keys rejected on decode. IDs/public keys/signatures are lowercase hex strings; 32-byte IDs and Ed25519 public keys; 64-byte signatures. `H(x) = SHA3-256(encode(x)).hex()`. `msg(tag,...) = [DOMAIN,tag,...]`. Domain separation is mandatory. This is a language-specific reference format; publish interoperability vectors and canonical encoder spec before a second client. Hash and signature primitives are library implementations, not novel cryptography.

## 3. Genesis

Manifest `g={base,seals}`. Base fields exactly `version,network,nonce,roster,payouts,initial_units,initial_reward,halving,round_seconds,start_unix`. Network is `research-only`, initial_units=0, nonce random 256-bit hex. Roster and seven payout addresses unique and mutually disjoint. Parameters validated; selected defaults specified in monetary policy. `mint_root=H(msg('mint-root',H(base)))`. Genesis seal commitments signed against scope H(base) and mint_root to avoid circular dependency. Chain ID = H(g), authenticated outside untrusted discovery. Genesis validation creates only a mint state (epoch 0), no Coin. No privileged founder key, no emergency admin key; the genesis roster is an explicit trust assumption. Authenticity of the initial fingerprint is external, not derived from peer majority.

## 4. State and transitions

Coin state: `{id,kind:'coin',owner,units,roster,seals}`. Mint state: `{id,kind:'mint',epoch,roster,payouts,seals}`. One parent consumed per transition; multiple outputs possible. There is no global sequence number for payments. All current validators replay a supplied, topologically ordered, bounded proof prefix (max 256 records, wire max 2 MiB); this is not a scalable ancestry-proof database.

Core exact fields: `{chain,input,kind,nonce,outputs,replacement}`. `input` must identify a currently unspent object of the pinned chain. `nonce` 256-bit hex; output list <=8; each output has `{owner,units}` with integer units >0. Child i ID = H(msg('child',H(core),i)). Body `{core,owner_sig,bundles}`. Each child has its own enrollment bundle, with attestation `msg('enroll-seal',chain,child_id,pk)` and PoP `msg('enroll-pop',chain,child_id,pk)`. Decision value = H(msg('transition',body)); binds all bundles in addition to the core. `owner_sig` for spends signs `msg('owner-spend',H(core))` with the parent's wallet key.

- `spend`: Coin only. One to eight positive outputs, sum exactly parent units, owner authorization required, replacement null, roster unchanged. Split/change supported; no fee or burn. No multi-input merge yet.
- `mint`: mint only, no owner signature, replacement null. Exact deterministic outputs for current epoch/payouts, one new mint successor at e+1 unless issuance exhausted. Witness local-time gate and requester epoch bound. This is the only transition that increases supply.
- `handoff`: Coin only; exactly one output, identical owner and value. No owner signature needed for administrative migration in this research design. Replacement `{slot,candidate,proof,payout:null}`, valid TAP for current object and roster, replaces exactly one identity. Old object consumed, new object ID changes. No change to monetary supply.
- `mint_handoff`: mint only; zero monetary outputs, no owner signature. Replacement binds new identity and new payout address, valid TAP; next mint has same epoch and new roster/payouts. Cannot bypass next emission timing or increase supply.

Parent and sibling seal reuse is rejected. Cross-branch key reuse is detected as warning/evidence, not a global first-seen validity rule: otherwise two independent transfers could be rejected depending on arrival order. Correct witnesses generate globally distinct random keys and persist unique enrollment public keys. Malicious reused keys count toward fault assumptions. A supplied prefix cannot prove it includes all history. Ledger verification rejects double spends within prefix and requires sum of unspent coin units equals cumulative mint supply. Updates are validated before replacing the local unspent map. Global history storage/ancestry availability and safe merging of proof DAGs remain open.

## 5. TAP admission

Candidate is not already in current roster. Proof is 5–7 path records `{keys,sigs}`. Each path length 2–12 public keys, root from current authenticated roster, final key the candidate, no repeated vertex, no other root as internal node. Paths vertex-disjoint except candidate. Each edge signed by source key over `msg('tap-edge',chain,parent_id,slot,candidate,u,v)`. Hence signatures are bound to object, candidate, slot, endpoints, chain. Root endorsements are explicit delegation, not TCP adjacency. The path proof is necessary but never sufficient to activate new keys: successor enrollment and old final receipt are required. Five new enrollments serve as key possession/readiness evidence, but do not prove durable uptime. See security model for cut-bound and Sybil limitation.

## 6. Per-object consensus

Each witness independently validates full proof prefix, genesis pin, object unspent in supplied prefix, own roster position and enrolled seal public key, owner authorization, monetary transition and admission. It persists one prepare vote per view. A phase vote signs `msg('vote',chain,obj,phase,view,value)` with identity key. QC is `{phase,view,value,sigs}`; sigs maps distinct string slot indices '0'..'6' to signatures, threshold five. Every signature must verify under the appropriate roster key. Invalid/mislabeled replies cannot overwrite honest votes in the coordinator collector.

For view 0, empty new-view proof. Prepare votes -> valid prepare QC. Commit requires that prepare QC in own current view, persists prepared lock before emitting identity commit signature. Commit QC authorizes the separate seal operation. The seal key signs `msg('seal',chain,obj,value)` exactly for the finalized value; the witness durably stages its receipt and commit QC, wipes key, then releases. Final record `{body,receipt:{commit,seals}}`. Receipt verifier must check both a valid commit QC on the exact decision and at least five valid signatures using committed seal keys (null keys cannot sign). Identity commit alone is not final. There is no global block leader or voting based on peer count.

View change: sign `msg('view-change',chain,obj,target_view,highest_prepared_qc_or_null)` under identity key; persist monotonically increasing view; old-view prepare/commit no longer accepted. New-view proof requires five valid changes for target view. Choose the value from highest included prepare QC if any, reject conflicting highest values. If no prepared QC, a valid proposed value may be selected. A witness with a staged/final seal must not reopen that state. Current `change_view` is explicitly driven by a local caller, not an autonomous pacemaker. This is PBFT-inspired, not a formal proof or full PBFT implementation. See recovery limits.

## 7. Recovery and historical integrity

Prepare/commit state is durable; seal stage stores the original valid commit QC and exact public signature before zeroization. Repeating seal for that value uses staged data, never creates a new key. `recover` obtains a valid commit QC from witness storage and `complete` collects missing seals using original body. The operator persists a pending body before requesting votes; it refuses to replace an unresolved proposal. An already finalized record may be re-exported. If original data unavailable or fewer than five live/retained valid signatures, recovery can fail. The state cannot be made spendable again by a timeout. In legacy volatile mode, restart loses live keys and assumes old memory inaccessible for staged recovery. In v0.9 durable software-reference mode, active keys survive restart and staged recovery requires verified anchor reconciliation and logical wrapping-key retirement before release. Both stores plus vault must not be rolled back together; no hardware guarantee. See `SECURE_STATE_ENGINE.md` and `KEY_ERASURE.md`.

## 8. Bootstrap and transport

A relay stores only bounded self-verifying proof prefixes under content digest, not a globally latest snapshot. Local pin must match. A client with a trusted genesis pin replays proofs; validity does not prove freshness. For an allegedly live object, generate random nonce and collect at least five fresh `msg('live-status',chain,obj,nonce)` signatures using committed still-active seal keys. On success: `QUORUM_RESPONDED`; otherwise valid prefix remains `VERIFIED_PREFIX`. Challenge freshness is relative to the request, not proof no concurrent spend occurred. `FINALIZED` means exact receipt verified, not proof all its outputs remain unspent. Invalid proof rejected; no quorum -> unknown availability, never automatically paid. Honest data must be reachable to know about newer transitions. Eclipse and partition can withhold all data.

The current network is loopback-only HTTP RPC, per-server random lab token, bounded message size, eight concurrent requests, connection limits and basic timeouts. Relays are not real peer discovery/gossip. The coordinator is replaceable but required to initiate this lab's phases. Never bind this RPC to the public internet. No claims of internet DDoS resistance, complete transport authentication, TLS or autonomous progress. Server role endpoints and local credentials are development-only.

## 9. Invariants and acceptance

1. No unapproved owner transfer.
2. One finalized successor per input assuming relevant f<=2, correct protocol, no historical key exposure beyond bound.
3. Spend/handoff conserve value; mint only specified deterministic reward; cap enforced.
4. Mint handoff never increments epoch or changes supply.
5. All sign domains bound to network/object/value; no replay across phases or chain.
6. Conflicting certs cannot rely on two disconnected honest groups under quorum assumptions; no quorum downgrade for availability.
7. Proof validation independent of order of unrelated transitions (bounded prefix model).
8. Stored old receipts remain verifiable; active key retirement never regenerates the same key.

Evidence consists of finite models, concrete test cases, and local processes. Formal full-protocol safety/liveness, real storage durability, authenticated time, economic membership, network independence, privacy, PQ security and real HSM behavior remain release blockers.
