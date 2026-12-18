# Formal and mathematical verification of Adaptive Q7 (Q7-001, Q7-001a)

*English version of [FORMAL_VERIFICATION.md](FORMAL_VERIFICATION.md). If the two differ, the German file is the reference.*

This document strictly separates three kinds of statements:

* **Proven (by machine, all n):** shown by Z3 for n = 4 and for every n ≥ 8 with
  n ≡ 0 (mod 4) without an upper bound. The AQ7 parameters are linear in n with integer
  division by constants; all statements therefore lie in decidable linear integer
  arithmetic. Trust base: Z3 and the encoding in
  [tools/v32/aq7_smt.py](../../../tools/v32/aq7_smt.py), which
  [tests/v32/test_aq7_smt.py](../../../tests/v32/test_aq7_smt.py) checks against `aq7.accept`.
* **Checked for bounded model sizes:** model checking (TLA+ with Apalache or TLC) for
  specific geometries. The statement holds for these sizes and this model, not automatically
  for others.
* **Open:** not shown.

## 1. Combinatorics of the rule (Z3, all n)

Reproduction: `python3 tools/v32/aq7_smt.py` (≈ 2 s), result
[research/v32/formal/aq7_smt.json](../../../research/v32/formal/aq7_smt.json).

| Statement | Status |
|---|---|
| Parameter relations d ≤ n, r ≥ 1, 5d ≥ h + 1, h ≥ 2d, N − T ≥ 2n | proven, all n |
| h ≤ N − T, so tolerance τ = h (previously only recomputed up to n = 804) | proven, all n |
| h ≥ F for n ≥ 8; at n = 4 counterexample h = 7 < F = 8 | proven, all n |
| Monotonicity (Theorem 1) | proven, all n |
| Production form "five largest deficits" = 21 groups of five (Theorem 9) | proven, all n |
| Any two quorums overlap in ≥ 2T − N seats (Theorem 5) | proven, all n |
| Any two quorums overlap in ≥ 3 regions with ≥ r seats each (Theorem 6) | proven, all n |
| Every distribution of ≤ τ missing seats is a quorum (Theorem 3) | proven, all n |
| τ + 1 missing seats can block (sharpness of Theorem 3) | proven, all n |
| Two wholly missing regions are tolerated (Theorem 7) | proven, all n |
| Three wholly missing regions always block (3n > N − T) | proven, all n |
| ≤ 2T − N − 1 Byzantine seats, arbitrarily distributed: two quorums share an honest seat | proven, all n |
| Byzantine seats only in two regions, any number: two quorums share an honest seat | proven, all n |
| Sharpness: 2T − N + 1, "four regions", r + 1 and "Byzantine in three regions" are false; two quorums exist (no vacuous statement) | counterexample found for one n **and** individually for every planned geometry 28 … 840 |
| Sharpness of Theorems 5 and 6 for every n in general | **open** (shown for all 13 study sizes and all geometries 28 … 840) |
| Maximality for even d (a larger non-budget-shaped family?) | **open** ([MAXIMALITY.en.md](MAXIMALITY.en.md)) |

## 2. Fault budget of the planned geometries (Q7-001)

Reproduction: `python3 tools/v32/aq7_budget.py`, result
[research/v32/formal/aq7_budget.json](../../../research/v32/formal/aq7_budget.json),
test [tests/v32/test_aq7_budget.py](../../../tests/v32/test_aq7_budget.py).

* **Combined budget.** b Byzantine and c failed or unreachable seats are safe for every
  distribution and (under partial synchrony) live if b ≤ 2T − N − 1 and b + c ≤ τ
  (corollary of the Z3 theorems above).
* **Remaining budget after region failures.** If k whole regions are missing,
  g_k = min(N − T − k·n, h − k·d) further arbitrarily distributed failures remain bearable.
  Exactly: Z3 shows per geometry that every distribution of g_k failures leaves a quorum and
  one distribution of g_k + 1 blocks; for n = 4 and 8 additionally by enumeration.
* **Byzantine whole regions.** If an attacker controls k whole regions, they still need
  B_k = 2T − N − k·n seats outside them to enable two conflicting certificates (exact minimum
  with Z3). Regional bundling therefore only protects beyond the global bound if **no**
  Byzantine seat lies outside the two regions.

| Seats | T | 2T − N | b_max | τ | τ / N | g₁ | g₂ | B₁ | B₂ |
|---|---|---|---|---|---|---|---|---|---|
| 28 | 19 | 10 | 9 | 7 | 25.0 % | 4 | 1 | 6 | 2 |
| 56 | 38 | 20 | 19 | 17 | 30.4 % | 10 | 2 | 12 | 4 |
| 84 | 57 | 30 | 29 | 27 | 32.1 % | 15 | 3 | 18 | 6 |
| 140 | 94 | 48 | 47 | 42 | 30.0 % | 25 | 6 | 28 | 8 |
| 196 | 131 | 66 | 65 | 59 | 30.1 % | 35 | 9 | 38 | 10 |
| 308 | 206 | 104 | 103 | 92 | 29.9 % | 55 | 14 | 60 | 16 |
| 420 | 281 | 142 | 141 | 127 | 30.2 % | 76 | 19 | 82 | 22 |
| 560 | 374 | 188 | 187 | 169 | 30.2 % | 101 | 26 | 108 | 28 |
| 840 | 561 | 282 | 281 | 252 | 30.0 % | 151 | 39 | 162 | 42 |

Reading for 840 seats: up to 281 Byzantine seats anywhere do not endanger safety; up to 252
failures anywhere keep the network running; if two regions are already gone, 40 more
failures are enough for a standstill.

## 3. Protocol (TLA+)

Specifications under [research/v32/formal/tla](../../../research/v32/formal/tla).
Tools (not checked in): Apalache 0.63.0 and the TLA+ tools (tla2tools.jar) from the GitHub
releases. Runner: [tools/v32/aq7_tla.py](../../../tools/v32/aq7_tla.py).

### 3.1 Finalization and reconfiguration (AQ7Protocol.tla, Apalache)

Abstraction of `src/omunta/v32/epochs.py`: epoch 0 finalizes height 1 (value A or B); six
reconfiguration proposals (height 0, or height 1 with A/B) for **two competing successor
configurations X and Y** (simultaneous guardian changes, e.g. growth and a different seat
lottery, each with its own Byzantine seats); COMMIT by an old quorum, READY by a new one,
after which the successor finalizes height 1 again. Honest seats follow the journal rules
from `Guardian.sign_finality`, `sign_commit`, `sign_ready` (one value per height, no
finality after COMMIT, no COMMIT below a signed height, READY only after a COMMIT
certificate). Byzantine seats sign everything. Regions are on side 1, side 2 or failed; any
reassignment is allowed (partition, region failure, reunification). A certificate arises on
one side from the honest signatures of that side and all Byzantine ones.

Honest seats of one region are interchangeable for the rule; the state counts them per
journal state (counting abstraction, exact under this symmetry). The Byzantine distribution
is chosen symbolically in `ConstInit`: **one run covers every distribution** that the bound
allows.

What is checked is an **inductive invariant** `IndInv` (conservation of seats, certificates
had a quorum, step guards held, and the safety statements): `Init ⇒ IndInv` and
`IndInv ∧ Next ⇒ IndInv'`. From this, safety follows for **all** reachable states without a
depth bound, for the respective geometry.

Safety statements: no two values final at height 1 across both epochs (`Agreement`), no
finality of the old epoch after a COMMIT at height 0 (`NoFinalityAfterFreeze`), at most one
COMMIT certificate (`OneCommit`), at most one transition certificate (`OneTransition`).

Results: see the table in section 5 and
[research/v32/formal/aq7_tla.json](../../../research/v32/formal/aq7_tla.json).

### 3.2 Safe standstill and continuation after reunification (AQ7Liveness.tla, TLC)

28 seats (n = 4), one block value from a correct leader after reunification, permanent
failures per region as a constant, arbitrary region failures and partitions before
stabilization, after that all regions reachable. A side with at most four regions never
forms a quorum (three missing regions block, Z3), so "reachable or cut off" is sufficient.
Checked: the invariant (a certificate only with a quorum, no finality without a reachable
quorum) and `<>final` under weak fairness.

Results: section 5 and [research/v32/formal/aq7_tlc.json](../../../research/v32/formal/aq7_tlc.json).

## 4. What the model does not cover

* More than one height in a row, more than one epoch change in succession, view changes and
  leader election. Conflicts between values of the same height are covered, progress with
  changing leaders is not.
* Liveness was only checked for 28 seats and only with a correct leader.
* Protocol safety is checked by induction only for the pairs 28 → 56, 56 → 28 and
  560 → 840 (every Byzantine distribution within the bound, or in two regions); for the
  other pairs it is not model-checked. For "two regions" the init run is missing as a run of
  its own; Init has no certificates, so the invariant follows there from seat conservation.
* Cryptography, network timing and the implementation itself (omuntad) are not part of the
  model; the model is an abstraction of the lab engine `epochs.py`.
* The counting abstraction assumes that a seat belongs to exactly one region and that honest
  seats keep their journal permanently (SQLite `synchronous=FULL`).
* No result has been checked by a second person.

## 5. Model checking results

### TLC, AQ7Liveness.tla, 28 seats

Reproduction: `python3 tools/v32/aq7_tla.py tlc` (TLA2TOOLS points to tla2tools.jar).
The invariant (no certificate without a quorum, no finality without a reachable quorum) held
in all runs over the complete state space.

| Run | permanent failures per region | Expectation | Result | States |
|---|---|---|---|---|
| live_capped_3_3_1 | 3, 3, 1, 0, 0, 0, 0 (7 = τ, load 7 = h) | continue | `<>final` holds | 1,290.516 |
| live_two_regions | 4, 4, 0, 0, 0, 0, 0 (two regions) | continue | `<>final` holds | 403,899 |
| live_spread_1x7 | 1 in every region | continue | `<>final` holds | 2,118.180 |
| live_edge_9 | 1, 1, 1, 1, 1, 1, 3 (9 > τ, still a quorum) | continue | `<>final` holds | 1,056.897 |
| stall_regional_3_3_2 | 3, 3, 2, 0, 0, 0, 0 (load 8 > h) | halt safely | invariant holds, `<>final` violated | 967,500 |
| stall_global_10 | 2, 2, 1, 1, 1, 1, 2 (18 < T reachable) | halt safely | invariant holds, `<>final` violated | 891,648 |
| stall_three_regions | 4, 4, 4, 0, 0, 0, 0 | halt safely | invariant holds, `<>final` violated | 80,625 |

The standstill runs are the counter-check: without a quorum no certificate ever arises, and
the model reports the standstill as a liveness violation. In the runs with a quorum the block
always becomes final after stabilization, regardless of which failures and partitions
occurred before.

### Apalache, AQ7Protocol.tla

Reproduction: `python3 tools/v32/aq7_tla.py check` (APALACHE_HOME points to Apalache 0.63.0).
"init" checks `Init ⇒ IndInv`, "step" checks `IndInv ∧ Next ⇒ IndInv'` (one step from any
state that satisfies the invariant; together with "init", safety holds for all reachable
states without a depth bound), "bmc" searches from `Init` for a reachable conflict
(counter-check against a vacuous model). Byzantine seats: "bound" = every distribution with
at most 2T − N − 1 per configuration (old, X, Y); "two regions" = any number, but only in two
regions.

| Run | Kind | Seats old → new | Byzantine | Expectation | Result | Time |
|---|---|---|---|---|---|---|
| init_28_56 | init | 28 → 56 | bound | holds | holds | 0.5 min |
| init_560_840 | init | 560 → 840 | bound | holds | holds | 0.4 min |
| init_56_28 | init | 56 → 28 | bound | holds | holds | 0.2 min |
| step_bound_28_56 | step | 28 → 56 | bound | holds | holds | 40.5 min |
| step_two_regions_28_56 | step | 28 → 56 | two regions | holds | holds | 10.0 min |
| step_bound_56_28 | step | 56 → 28 | bound | holds | holds | 19.4 min |
| step_bound_560_840 | step | 560 → 840 | bound | holds | holds | 50.5 min |
| step_two_regions_560_840 | step | 560 → 840 | two regions | holds | holds | 14.3 min |
| bmc_over_old_28_56 | bmc | 28 → 56 | 2T − N in old | conflict | conflict found | 0.7 min |
| bmc_three_regions_28_56 | bmc | 28 → 56 | three regions, unbounded | conflict | conflict found | 0.6 min |

Not run: the counter-check with 2T − N Byzantine seats only in the successor configuration
(needs depth 8, aborted after 20 min at depth 6); the corresponding sharpness of the rule is
established by the Z3 mutations per geometry.

Run times are in [research/v32/formal/aq7_tla.json](../../../research/v32/formal/aq7_tla.json).
Further geometry pairs (56 → 84 … 420 → 560, 840 → 560) are prepared in the runner
(`--only 'step_.*'`), but because of the run time (10 … 60 min per run on one core) not all
were run; those not run are not listed in the table and count as **not checked**.
