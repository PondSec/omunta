# Adaptive Q7 (AQ7)

*English version of [ADAPTIVE_Q7.md](ADAPTIVE_Q7.md). If the two differ, the German file is the reference.*

## Rule

Seven regions with n seats each, n a multiple of 4 (4 ≤ n ≤ 804). With N = 7n:

| Quantity | Definition |
|---|---|
| T | ⌊2N/3⌋ + 1 (global threshold) |
| F | ⌊0.3 · N⌋ (target tolerance) |
| d | ⌊2F/5⌋ + 1, fixed d = 3 for n = 4 (cap per region) |
| h | ⌊(5d − 1)/2⌋ (budget for five regions) |
| r | n − d + 1 (minimum regional overlap) |

Let s_i be the number of signatures from region i and m_i = min(n − s_i, d) the capped
deficit. A signature set is a quorum if and only if

1. Σ s_i ≥ T and
2. for each of the 21 groups of five G ⊂ {1,…,7}: Σ_{i∈G} m_i ≤ h.

Condition 2 is equivalent to the sum of the five largest m_i being at most h, because the
heaviest group of five consists of the five largest m_i. The production version therefore
checks `sum(sorted(m)[2:]) ≤ h`.

## Parameters (excerpt, COMPUTED)

| n | N | T | F | d | h | r | tolerance | 2T − N |
|---|---|---|---|---|---|---|---|---|
| 4 | 28 | 19 | 8 | 3 | 7 | 2 | 7 | 10 |
| 8 | 56 | 38 | 16 | 7 | 17 | 2 | 17 | 20 |
| 12 | 84 | 57 | 25 | 11 | 27 | 2 | 27 | 30 |
| 20 | 140 | 94 | 42 | 17 | 42 | 4 | 42 | 48 |
| 44 | 308 | 206 | 92 | 37 | 92 | 8 | 92 | 104 |
| 120 | 840 | 561 | 252 | 101 | 252 | 20 | 252 | 282 |
| 804 | 5628 | 3753 | 1688 | 676 | 1689 | 129 | 1689 | 1878 |

Full table: `research/v32/math/aq7_math.json` (n = 4 … 804).

## Implementations

* **Production** `src/omunta/core/aq7.py`: integers only, `params(n)` with cache,
  `accept(counts, n)`, `worst_group_load`, `min_blocking`, `guaranteed_tolerance`,
  `max_non_quorum`, `min_quorum_size`, `global_overlap`, `analysis`.
* **Reference** `tests/v32/aq7_reference.py`: written independently, parameters with
  `fractions.Fraction`, checks all 21 groups of five explicitly.
* **Consensus** `core/quorum.py`: rule `AQ7 = "aq7"`. The seat limit `MAX_SEATS` is raised to
  7 × 804 for `aq7` only. The geometry digest uses the domain `OMUNTA/v0.32/geometry` and binds
  rule and seats per region, so no existing profile (dual: `OMUNTA/v0.19`, q7: `OMUNTA/v0.28`)
  can be confused with AQ7.
* **Profile** `v32-adaptive-q7` in `core/params.py` (`AQ7_PROFILES`). The old profiles are
  unchanged. For n = 4, AQ7 is identical to the v0.28 Q7 rule (78,125 vectors checked).

## Conflict check

`quorum.aq7_min_conflict` returns, for honest nodes, the minimum overlap 2T − N with a witness
checked by assertion. With a bound on Byzantine seats it uses the Q7 path for n = 4 and brute
force for n ≤ 8. For larger n, `conflict_possible` is conservative: the function reports
"possible" as soon as the global bound does not rule it out.

## What the rule guarantees and what it does not

The rule gives **combinatorial** guarantees: any two quorums overlap in at least 2T − N seats
and in at least three regions with ≥ r seats each. Up to h arbitrarily distributed failures do
not block, and neither do two whole regions. Full BFT safety additionally needs a correct
protocol (sign-once, certificate checks, synchronisation assumptions) and a bound on
Byzantine seats **below** 2T − N. That bound is an assumption about seat allocation and is
supported in the 30-year model only with a probability
(see [THIRTY_YEAR_MODEL](THIRTY_YEAR_MODEL.en.md)).
