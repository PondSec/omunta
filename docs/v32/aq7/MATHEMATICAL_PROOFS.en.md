# Mathematical proofs for AQ7

*English version of [MATHEMATICAL_PROOFS.md](MATHEMATICAL_PROOFS.md). If the two differ, the German file is the reference.*

Notation as in [ADAPTIVE_Q7](ADAPTIVE_Q7.en.md). For a signature set A let x_i = n − s_i be the
number of missing seats in region i, m_i = min(x_i, d) and L(A) = sum of the five largest m_i
("load"). A is a quorum ⇔ Σ x_i ≤ N − T and L(A) ≤ h.

Labels: **Proven** means the proof is given below and holds for every admissible n.
**Checked** means the statement was recomputed by machine for all admissible n (4 … 804) or
exhaustively up to n = 20 (`tools/v32/aq7_math.py`, `tests/v32/test_aq7_math.py`), without a
general proof. Since Q7-001a, Theorems 1, 3 (with sharpness), 5, 6, 7 and 9 as well as the
parameter relation of Theorem 4 are machine-proven with Z3 for n = 4 and all n ≥ 8, see
[FORMAL_VERIFICATION](FORMAL_VERIFICATION.en.md).

## Theorem 1 – Monotonicity (proven)

More signatures never turn a quorum into a non-quorum. If some s_i increases, x_i decreases.
Σ x_i and every m_i do not grow, hence neither does L. Both conditions remain satisfied.
Additionally checked exhaustively for n = 4 … 20: 0 violations.

## Theorem 2 – Symmetry (proven)

The rule depends only on the counts per region, not on the identity of seats within a region.
L is a symmetric function of the m_i and hence invariant under permutation of regions.
Checked: for n = 4 and 8 all ordered seat vectors were compared under all permutations, with
0 violations.

## Theorem 3 – Guaranteed tolerance and minimal blocking set (proven)

Tolerance τ = min(N − T, h), minimal blocking set = τ + 1.

*Lower bound.* If k ≤ τ arbitrary seats are missing, Σ x_i = k ≤ N − T and
L ≤ Σ m_i ≤ Σ x_i = k ≤ h.

*Sharpness.* If h < N − T, set x_i = d in regions 1, 2, … until h + 1 seats are missing in
total, using at most five regions. This works because 5d ≥ h + 1, and d ≤ n has been checked
for all admissible n. Then L = h + 1 > h. If N − T ≤ h, N − T + 1 missing seats violate the
first condition.

## Theorem 4 – Tolerance ≥ F for n ≥ 8 (proven), exception n = 4

For n ≥ 8, d = ⌊2F/5⌋ + 1 > 2F/5, hence 5d ≥ 2F + 1 and h = ⌊(5d − 1)/2⌋ ≥ F.
That h ≤ N − T also holds is checked for all n = 8 … 804 (equality at n = 12).
It follows that τ = h ≥ F.
For n = 4, d = 3 is fixed to match Q7: h = 7 < F = 8. **The target F is missed at 28 seats.**
This is a property of Q7 itself, not an implementation error.

## Theorem 5 – Global overlap exactly 2T − N (proven)

For two quorums A, B: |A ∩ B| ≥ |A| + |B| − N ≥ 2T − N.
Sharpness: for all 13 study sizes a pair with overlap exactly 2T − N was constructed and
checked to be valid (`global_overlap_witness`). The construction spreads the N − T missing
seats of each quorum as evenly as possible ("balanced deficit") and disjointly.

## Theorem 6 – Regional overlap ≥ r in at least three regions (proven)

Let A, B be quorums. In region i they overlap in at least n − x_i^A − x_i^B seats. Call region
i *weak* if this number is < r = n − d + 1, i.e. x_i^A + x_i^B ≥ d. For weak regions
min(x_i^A, d) + min(x_i^B, d) ≥ min(x_i^A + x_i^B, d) = d. If there were five weak regions G,
then L_G(A) + L_G(B) ≥ 5d. But since 2h ≤ 5d − 1, L_G(A) + L_G(B) ≤ 2h < 5d, a contradiction.
Hence at most four regions are weak, and in at least three, A and B overlap in ≥ r seats.
*Sharpness of "three":* for all study sizes there are quorum pairs with exactly four weak
regions (`regional_witness`).

## Theorem 7 – Two whole regions are tolerated (proven)

x = (n, n, 0, …, 0): Σ x = 2n ≤ N − T, because N − T ≥ 7n − 14n/3 − 1 = 7n/3 − 1 ≥ 2n for n ≥ 3.
L = 2d ≤ h, because h ≥ (5d − 2)/2 ≥ 2d for d ≥ 2.

## Theorem 8 – Minimal quorum and maximal non-quorum

* The smallest quorum has exactly T seats (checked for all n = 4 … 804). Spreading the N − T
  gaps evenly keeps L ≤ h.
* Largest non-quorum = N − minimal blocking set (proven). The complement of a non-quorum is a
  blocking set and vice versa. Values: 20 (n = 4), 38 (n = 8), 56 (n = 12), 587 (n = 120). For
  n = 8 the largest non-quorum has T seats: **a set of T seats is not automatically a
  quorum.** This is intended, because the regional condition applies.

## Theorem 9 – Equivalence of the implementations (checked)

Production (`sorted(m)[2:]`) and reference (21 groups, exact fractions): 0 deviations on all
count vectors for n = 4 … 20 and on all ordered vectors for n = 4 and 8 (78,125 and
4,782,969). The equivalence holds in general because the heaviest group of five consists of
the five largest m_i.

## Theorem 10 – Q7 compatibility (checked and proven)

For n = 4, d = 3, h = 7, T = 19, and min(4 − s, 3) = 3 − max(0, s − 1). The condition "five
largest deficits ≤ 7" is therefore equal to "five smallest max(0, s_i − 1) ≥ 8", which is the
v0.28 Q7 rule. Checked by machine: 0 deviations on 78,125 vectors.

## Vacant seats

An unoccupied seat counts as a missing one. It is part of x_i and thus consumes tolerance.
The lab engine fills all seats at every transition (`epochs.plan_seats`). The controller grows
only if every region has at least 2 · n qualified candidates, and shrinks if a level cannot be
filled permanently. A planned vacancy therefore does not arise. A check that explicitly
rejects configurations with vacancies is still missing (KNOWN_LIMITATIONS).

## Limits of the statements

* All theorems are combinatorial. They imply no security against an attacker controlling
  2T − N or more seats.
* Theorem 6 says nothing about the *identity* of the overlapping seats. The guarantee only
  helps if the regions are actually independent (assumption, see
  [TRUST_ASSUMPTIONS](TRUST_ASSUMPTIONS.en.md)).
* "Checked" is not a proof for n outside the checked range.

## Theorem P1 – Non-amplification of PoCC capacity (proven)

For C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋) and arbitrary splits S = Σ S_i, B = Σ B_i:
Σ C(S_i, B_i) ≤ C(S, B).
Proof: Σ min(a_i, b_i) ≤ min(Σ a_i, Σ b_i), and Σ ⌊S_i/S0⌋ ≤ ⌊Σ S_i/S0⌋ (likewise for B).
Splitting the same resource across several keys therefore never yields more units.
Additionally checked with Hypothesis (`test_non_amplification_by_splitting`).
The statement says **nothing** about whether two keys belong to two people. It only bounds how
many units a fixed physical resource can claim.
