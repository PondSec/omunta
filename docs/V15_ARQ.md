# C³T Cash v0.15 — Adaptive Regional Quorums (ARQ)

**Research-only proposal, not a monetary protocol upgrade.** The owner rejected mandatory reserved storage. RBGE/Proof-of-Space is therefore archived research, not a proposed requirement. No PoW, stake, storage reservation, hardware root, new identity issuer or network-wide relay vote is introduced here. Existing v12 currency and policy (20 C3T, 420420 rounds, 300 s) are unchanged.

## Objective and limits

Replace a fixed flat quorum with a hierarchy that adapts to *authenticated* membership and explicit correlated-failure domains. Adding raw relays or keys must never increase authority over a previously authenticated object. A local region has limited influence at the upper tier regardless of its size. The proposal does **not** solve identifying independent operators or selecting a universally accepted initial policy. Labels, IP prefixes, providers and keys alone cannot establish independence. No objective permissionless registration or economic allocation is implemented.

The attack model is cumulative per signed object/step, including copied historical keys and database rollbacks. Honest signers never sign two different decisions for that slot. Regions are sets of disjoint authorized public keys. Real-world correlation must be reflected in the fault assumptions, even if a common operator controls keys in multiple labeled regions. Relays may all be malicious and suppress availability. Capacity means a valid set of reachable honest keys exists; it is not a proof of consensus termination. No network synchrony is needed for the certificate intersection theorem; actually collecting a quorum requires communication and a suitable proposal/view-change protocol.

## Two-level policy

Let regions i = 1..m have n_i distinct public keys, local tolerated-failure count f_i, and q_i = n_i - f_i. Require n_i >= 3*f_i+1. At the regional level choose F <= floor((m-1)/3), and R = m-F. A decision needs at least R distinct regions, each supplying at least q_i distinct valid signatures. A physical key may occur in only one region of a policy. The signed implementation is bounded to 31 regions, 121 keys per region and 240 total keys, because the legacy bounded JSON codec and individual ML-DSA certificate frames are not designed for arbitrarily large messages. The arithmetic model supports larger counts (up to 1000 regions and 1 million keys per region). Growth is via authenticated membership changes, **never** automatic counting of discovered peers.

### Exact certificate theorem

Let b_i be the number of keys that can equivocate in region i. Two valid local quorum sets intersect in at least 2*q_i-n_i keys. A region can certify both conflicting proposals if and only if b_i >= 2*q_i-n_i. Necessity follows from set intersection. Sufficiency follows by taking min(q_i,b_i) common faulty keys, then two disjoint sets of q_i-min(q_i,b_i) honest keys. Two valid regional certificates must share at least 2*R-m regions. Consequently:

```
conflict_possible = count(i where b_i >= 2*q_i - n_i) >= 2*R - m
```

This is exact in the declared adversarial model: if enough regions are vulnerable, choose precisely 2*R-m of them as shared; split the remaining regions between the certificates (R-(2*R-m) each). This gives two complete certificates whose common keys are all faulty. `certificate_witness` constructs these sets. It is not a claim that every network attack schedule realizes them; it establishes the absence of an unconditional certificate guarantee.

For availability against silent faults and o_i extra offline honest keys, the exact capacity condition is:

```
count(i where n_i - b_i - o_i >= q_i) >= R
```

If at most F regions exceed their local f_i (byzantine or unavailable) and every other region is within its bound, both safety and honest certificate capacity follow: two regional quorums share at least m-2F > F regions; at least one such region satisfies its local fault bound, and n_i-2f_i > f_i. At least m-F regions can supply local quorums without attacker participation. No timeout lowers either threshold. Maximum bad/unavailable keys in this envelope is sum(f_i) plus the F largest values of (n_i-f_i).

### Why topology matters — and why this is not universally safer

- 100 authorized keys in regions of sizes 90,4,3,3. With all 90 bad keys in the first region, R=3 and local thresholds 61,3,3,3. The other three regions can produce a certificate with nine honest signatures. All 90 attacker keys can certify only one region. Redistributing 90 bad keys as 80,4,3,3 permits conflicting certificates. The 90-key region was *already authenticated*; a new malicious region cannot declare itself into the policy.
- Seven regions of 31 keys each: local 21, outer 5. Two entirely compromised regions plus ten compromised keys in each of the other five totals 112/217 (51.61%). Honest capacity is 105 signatures, and two conflicting certificates are impossible within the envelope. By contrast eleven bad keys in each of three regions (33 total, 15.21%) suffice to construct two valid conflicting 105-signature certificates. This is a genuine weaker worst-case than a flat 145-of-217 certificate, which requires at least 73 equivocating keys. ARQ is suited to *concentrated* failures, not arbitrary 51% capture.
- A single operator controlling several regions breaks the domain assumption. An attacker can simulate the exact same transcript as many independent operators. With all authorized keys, it can create two certificates. Arbitrary unauthenticated aliases cannot enlarge existing authority, but incumbents can authorize bad memberships. This is a central open gate, not solved by dynamic scaling.

## RIOC composition: globally conserved path capacity

RIOC previously checked a fixed roster with k globally vertex-disjoint support paths per seat in an observer-pinned graph. `rioc_envelope` checks each region using the existing native ML-DSA RIOC verifier, verifies that its roster equals the exact ARQ keys, pins the same snapshot/epoch and an independently supplied root set, and rejects *any* shared root or transit vertex across regions. It requires the caller to obtain an authenticated `rioc.Snapshot` by signature verification and pin the expected snapshot; an untrusted constructed Python object is not authentication. Existing RIOC limits (4–61 seats, 3f+1, 1–8 paths) still apply to this composition; the 90-key region example uses ARQ alone.

Let B=b+g be the observer's upper bound on compromised root keys b plus honest-to-malicious signed ingress edges g in the full pinned graph. Every route to a bad candidate starts at a bad root or crosses such an edge. Because capacity is globally disjoint, every route consumes a different unit of this budget. Region i needs at least c_i=(f_i+1)*k_i such units to exceed its local Byzantine budget. Sort c_i; the maximum count of over-budget regions is bounded by the largest j for which the sum of the j cheapest c_i is <= B. Therefore if B < sum of the F+1 cheapest c_i, the regional Byzantine fault envelope holds. Extra offline honest keys require their own availability budget. For 7 x 31 seats with k=3 and F=2, c_i=33 and B<99 is sufficient under these assumptions. The positive signed experiment builds 651 simultaneously disjoint direct paths to 217 keys. At B=98 the bound certifies the envelope; at B=99 it does not. This does **not** establish that the 651 roots have 651 owners, that B is true, or that different observers pin compatible views. Roots are not an automatic admission authority; the audit yields no seats or rewards.

## Signed reference format and dynamic scaling

`Region` binds a sorted unique list of ML-DSA-65 public keys and an explicit fault budget. `Policy` is canonical, epoch-bound, and hashed using SHA3-256; unique region labels and keys are mandatory. `State` identifies chain, object, step, prior head and the authenticated policy. An initial state is derived from an externally authenticated anchor digest. A commitment signs domain + role + chain + object + step + head + current policy digest + proposal (operation, payload digest, successor policy digest). Signatures are native OpenSSL 3.5+ ML-DSA-65; no silent classical fallback. The commitment does not include signature randomness, so identical decisions have identical IDs. All evidence is verified against the policy of the *parent* state, not an advertised peer count.

Ordinary advance keeps the policy. Rotation/expansion requires a complete current regional commit certificate AND a successor readiness certificate, both on the same exact transition; the successor epoch must be exactly +1. Roles cannot be replayed as one another. Successor keys need not overlap old keys. The tests execute a full 4-to-7-region handoff and a subsequent decision using the successor only; old keys are rejected for that new state. No one key permanently governs the object. However, the old quorum still authorizes expansion and readiness does not prove real independence or data availability. This is a certified handoff primitive, not a fair open election. It must not be used to replace monetary registry rules until independently specified and audited.

Each policy and each signature certificate is a separately bounded artifact. The prototype does not implement a public ARQ wire protocol, fragmentation, DoS controls for graph synchronization, monetary ledger integration, safe BFT view changes, authenticated state installation or distributed pacemaker. `PersistentVoter` is a local sign-once journal; it assumes the caller has independently verified the state and validated the proposal, and must not be exposed as a raw remote signing service. SQLite FULL/WAL commits before returning a vote, rejects conflicting values after ordinary restart and serializes concurrent writers. A complete database snapshot rollback still allows equivocation; a copied private key still signs. The included counterexamples are intentional. No HSM or special hardware is required, and no claim of uncopyability is made.

`History` keeps a local in-memory authenticated history: it refuses unknown parents, accepts identical replays, and raises a conflict on two valid competing transitions from a previously known parent, retaining its original tip. It is not persistent or an objective fork choice. A fresh client with only an old anchor can be fooled after enough old keys are compromised. A recent authenticated checkpoint protects the known prefix only; currentness is not proven. There is no unsafe automatic unlock after split votes. Recovery and historical security remain mainnet blockers.

## Reproduction

```
python -m pip install -e '.[research]'
make arq
c3t-arq --sizes 90,4,3,3 --compromised 90,0,0,0
c3t-arq --sizes 31,31,31,31,31,31,31 --compromised 31,31,10,10,10,10,10 --path-costs 3,3,3,3,3,3,3 --bad-roots 20 --ingress-edges 78
```

All models and certificates use test-only objects without monetary value. The next step is a formalized regional BFT handoff and fault-aware compatibility of independently pinned trust views, not another untested admission credential.
