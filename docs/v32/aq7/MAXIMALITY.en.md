# Maximality of Q7 and AQ7

*English version of [MAXIMALITY.md](MAXIMALITY.md). If the two differ, the German file is the reference.*

## Question

Is there a larger symmetric quorum family with the same guarantees, i.e. with the same global
threshold T, the same guaranteed tolerance τ and regional overlap ≥ r in ≥ 3 regions?

## Compatibility

A signature profile s (|s| ≥ T) is *compatible* if it intersects every set B of N − τ seats
(every set that is still alive after τ failures) in at least three regions in ≥ r seats. Any
family that wants to deliver liveness under τ failures **and** the regional guarantee against
these sets may contain only compatible profiles.

Compatibility can be computed exactly. The adversary chooses B fully in the two regions with
the most signatures and min(n, n − s_i + r − 1) seats in each of the other five regions. s is
compatible if and only if this largest B is smaller than N − τ. This yields a budget for the
capped deficits of the five heaviest regions of **5d − τ − 1**.

## Result

* **Q7 (n = 4) is maximal.** By brute force without the derived formula: all 5,950 count
  vectors with 19 or 20 votes were checked against all 21-vote sets. There are 0 compatible
  non-Q7 vectors and 0 incompatible Q7 vectors. All pairs of the 840 minimal Q7 vectors satisfy
  the regional guarantee.
* **AQ7 in general.** For n ≥ 8, τ = h, so the compatible budget is 5d − h − 1. It equals h if
  and only if 5d − 1 is even, i.e. **if d is odd**.
  * d odd (e.g. n = 4, 8, 12, 20, 44, 60, 120): AQ7 is the unique maximal compatible family
    (confirmed exhaustively for n = 4, 8, 12, 20).
  * d even (e.g. n = 16, 28, 80, 116, 764, 804): the compatible budget is h + 1. There are more
    compatible profiles than AQ7 (n = 16: 1,537). This larger family is, however, **not
    pairwise admissible**, because two quorums with load h + 1 can overlap weakly in five
    regions since 2(h + 1) > 5d − 1 (Theorem 6 breaks). Among families with a common budget,
    AQ7 therefore remains the largest that satisfies Theorem 6.

## Open question

Whether, for even d, there is a *non*-budget-shaped, symmetric and pairwise admissible family
that is strictly larger than AQ7 is **undecided**. The result above covers only families with
a load budget. The question is recorded as a research question in TODO.md (Q7-001a).

Raw data: `research/v32/math/aq7_math.json`, keys `maximality_q7_bruteforce` and
`maximality_general`.
