# RIOC v1 — Relative Independent Operator Credentials

Status: isolated research module, **not an authorization or consensus protocol**.
The design is inspired by the project's original topological insight and the analogy of indistinguishable observations in a closed system. It does not claim a new physical theory or an absolute proof of independence. The graph mathematics is conventional; the particular C3T integration is an experimental proposal, not a verified world-first.

## Problem and design change

CAR (v12) counts signed endorsements per application. The same endorsers can endorse many applications over time. The external-issuer experiment separates eligibility from Guardians but relies on an externally established uniqueness scheme and issuer keys. Neither proves independent control.

RIOC asks a different question: for a given observer's authenticated view, how many simultaneously active seats can a bounded adversarial trust region support? Do not infer independence from a signature, an IP, a latency, a key count, a data center or a claimed physical location. Do not equate transport links with attestations. No existing Guardian or external issuer has a privileged role in the RIOC verifier. Any observer may define a different set of root keys. That freedom is not a solution to objective bootstrap or global agreement.

## Authenticated statements and local policy

- `context = (chain_id, epoch, checkpoint_digest)`; both hashes are 32-byte lowercase hex. An epoch is a nonnegative bounded integer, not a proof of wall-clock time.
- Identity ID = SHA3-256 of canonical domain-separated encoding of the ML-DSA-65 public key. Identity is not a person. Assume collision resistance and signature unforgeability.
- Directed edge `u -> v` is a unit endorsement of support for `v` by `u`, signed by `u`. It is bound to chain, epoch and checkpoint. The signature proves the statement was made, not that v is honest. No automatic endorsements on P2P connection. Candidates sign proof of key possession in the same context.
- A snapshot is a set of keys, signed edges and signed candidate claims. Duplicate/self/unknown edges and duplicate claims are rejected. The canonical commitment binds sorted identity IDs, directed edge pairs and candidates, not randomized signature bytes. A pinned digest detects changes to that view; it does not prove completeness, freshness, or a legitimate choice of snapshot.
- Local policy (chosen and authenticated separately from the proposal): explicit root keys by identity ID; N seats, K paths per seat; maximum b compromised root keys and g honest-to-adversarial signed edges; expected snapshot digest and context. There is NO default assumption that b or g is zero. Roots cannot be candidates in this policy. Each root supplies one unit. An intermediate identity transports at most one unit for this roster. A candidate is a terminal only. An observer must supply root pins and a credible fault model independently; the program cannot authenticate that choice. A candidate must never supply the policy file.
- Bounds: 4096 identities, 8192 signed edges, 1024 roots, K=1..8, N=3f+1 in 4..61; whole offline JSON file <=96 MiB. These are research limits, not a hardened public network parser or a scalable graph publication scheme.

## Certificate

For a FIXED roster of N different candidate keys, allocate exactly K directed simple paths to each candidate. Across the entire roster, no root or intermediate identity may occur in two paths. Roots may only start paths and candidates may only end paths. Every path uses the signed snapshot edges. No capacity is created by a relay or by another candidate. A certificate binds the local policy digest and the sorted roster, plus the paths. The verifier checks the paths independently of the optimizer. Multiple valid allocations are possible; they are not consensus decisions.

Construction uses a standard integral maximum-flow algorithm: split each eligible vertex into input/output with capacity one (K at a selected terminal); super-source to each root with capacity one; terminal to super-sink with capacity K; authenticated edges capacity one; no transit through any candidate and no incoming edge to a root. Demand N*K. Decompose a full integral flow into routes; validate the result. If it does not reach N*K, reject the fixed roster. The construction is NOT a global candidate selection/election algorithm, and a failure may reflect missing endorsements, censorship or overly conservative capacity restrictions rather than malice.

A 31-seat, K=3 policy needs at least 93 noncandidate root keys, plus the 31 candidates. This is a material availability and adoption cost, not a free improvement. A network of exactly 100 identities, of which only 10 are honest, cannot provide 21 honest distinct Guardians for a 31-seat group. The 100-node/90-bad experiment therefore uses four seats and K=1. The 1500-alias experiment is a different larger graph, not 1500 independent physical machines.

## The conditional cut theorem

Let B be the actual set of adversarial identities within a verified graph (including every key the adversary controls that can equivocate for the decision). Let b = |roots intersect B| and g = number of directed signed edges from outside B into B. In any valid simultaneous allocation, every path ending at a malicious terminal either starts at a bad root or first crosses an edge into B. Charge that path to the root or first crossing, respectively. All paths are disjoint except at terminals; therefore no charged root or first-crossing edge can be charged twice. Every malicious seat consumes K charges. Hence

    K * number_of_malicious_seats <= b + g
    number_of_malicious_seats <= min(N, floor((b + g)/K)).

This does not need an honest global identity majority, a fast-mixing graph, or random routing. It needs the stated authenticated graph and actual cut assumptions. A malicious node can create arbitrary new internal edges and aliases inside B, but those do not increase b or g. If an honest root endorses multiple different attack edges, their capacity can still be limited by root/relay capacity; the theorem is an upper bound, not necessarily tight for a particular topology.

For N=3f+1 and q=2f+1, minimum intersection of two quorums in the same roster is f+1. If the bound is at most f and honest signers durably refuse conflicting votes, conflicting certificates for the same object cannot be formed. At least q nonmalicious seats exist under the same bound; network liveness is NOT established. For 31 seats, K=3, a combined assumed budget b+g <=32 is sufficient for this static quorum condition. At 33 it is not guaranteed. That is a bound on keys and attestation edges, not on independent people, money or physical attack cost. It is not a proof of the BFT implementation.

The `actual_cut` audit checks this theorem against a supplied synthetic or hypothetical region. It does not discover B. `minimum_target_cut` computes the exact minimum b+g over hypothetical regions containing a specified set of target seats, using a directed minimum cut. It needs no labeling of the true malicious region. It reports an example region and a structural lower bound of K times the target count. This is a sensitivity tool, not a measure of economic/physical independence. Finding the globally weakest target subset of size f+1 for arbitrary large rosters is a separate optimization problem; do not present one chosen target set as a global minimum.

## Relative views

An observer may change roots without a central issuer's consent, but changing roots changes the assumptions. A newly selected root set must not automatically inherit trust. For two accepted rosters A and B in the SAME chain/epoch/checkpoint, minimum possible common signers of quorums is max(0, qA+qB-|A union B|). If both fault bounds actually hold, the number of malicious identities in their intersection is bounded by min(badA,badB,|A intersect B|). If the former exceeds the latter, and common honest signers enforce the same object lock across both views, conflicts are excluded by this intersection argument. `compare_views` reports this conditional test. No cross-epoch handoff or historical key safety is implied. Two locally acceptable rosters can fail the cross-view check. RIOC does not choose which snapshot is authoritative.

## Workflow

```sh
python -m pip install -e '.[research]' -c constraints-dev.txt
c3t-rioc demo --write-demo-dir ./rioc-demo
c3t-rioc audit ./rioc-demo/proposal.json --policy ./rioc-demo/LOCAL-DEMO-POLICY.json --write-certificate ./rioc-demo/cert.json
c3t-rioc audit ./rioc-demo/proposal.json --policy ./rioc-demo/LOCAL-DEMO-POLICY.json --certificate ./rioc-demo/cert.json
make rioc
```

The demo generates all keys in one process. Its fault assumptions are synthetic and not true of the process's actual controller. For a real audit, choose/authenticate the policy and snapshot via a separate trusted process; never copy them from a candidate. The CLI has separate trusted-policy and untrusted-proposal inputs and rejects extra policy fields in a proposal. It cannot itself prove the policy is trusted. The API expects `verify_snapshot` output, not untrusted manually constructed `Snapshot` instances. All reports explicitly deny objective independence and admission authorization. There is no automatic transition from audit to vote, reward, seat, or coin.

## What the proof does not solve

- The physical/operational controller of a key is unobservable from signatures alone. A fully colluding region can sign dense valid graphs and fabricate an independence story. If roots or cut assumptions are wrong, the positive conditional report can be misleading. A known genuine owner can also delegate or sell key control later.
- Different observers may choose incompatible roots and snapshots. No permissionless publication, canonical snapshot agreement, fair election, anti-censorship, or globally valid handoff is established. Incumbents remain responsible for v12's actual mint registry. RIOC must not grant authority or alter reward eligibility until the unresolved design constraints are addressed.
- Capacity is conserved within one jointly audited roster, not automatically across competing rosters, wallets, epochs or old coins. Reuse across epochs permits unbounded historic keys, and compromised historic quorums remain dangerous. Mobile corruption over time must be counted cumulatively for the decision, not just at an instant.
- No HSM, PoW or PoS is used here. That does not make the entire cash protocol secure, globally permissionless or fully quantum resistant. Privacy, network metadata, snapshot distribution and availability, historical bootstrap and full formal BFT safety remain open.

See `V13_SECURITY_MODEL.md`, `V13_ROADMAP.md` and `V13_TEST_REPORT.md` for the counterexamples, actual executed tests and next research gates.
