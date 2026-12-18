# 30-year risk model and sizing

*English version of [THIRTY_YEAR_MODEL.md](THIRTY_YEAR_MODEL.md). If the two differ, the German file is the reference.*

**The factor 20 is rejected.** Here the size of the guardian set follows from an explicit
risk bound over 30 years.

## Events

For each election (reassignment of the set) the following are considered separately:

| Event | Meaning | Condition with X faulty seats |
|---|---|---|
| E_int | Loss of the intersection guarantee: two conflicting quorums would be possible | X ≥ 2T − N |
| E_blk | Blocking: faulty seats can prevent every quorum | X ≥ N − T + 1 or a group of five with capped load > h (upper bound over 21 groups) |
| E_ctl | Controlled quorum: faulty seats alone form a quorum | X ≥ T |

E_int is a *necessary* condition for conflicting finality. Whether it actually occurs also
depends on the behaviour of the faulty seats and on the network. The model therefore
deliberately overestimates the safety risk. Availability (honest but offline seats) and
recovery time are covered in their own sections.

## Bound over 30 years

30 years with one election per 6,000 s give 157,788 elections. The requirement is
P(any election bad) ≤ ε. With the union bound a budget per election of ε / 157,788 is
sufficient. At ε = 1 % that is 10^−7.198. The union bound holds **for any dependency between
the elections**, even for fully correlated elections. Independence of the elections is
therefore not assumed.

## Models for X within one election

* **Binomial**: every seat is faulty independently with probability f (large candidate
  pool). Exact with `scipy.stats.binom.logsf`.
* **Hypergeometric**: finite pool P with share f, drawing without replacement.
* **Beta-binomial**: correlated failures (shared operator, ISP, data centre) with
  correlation ρ.
* **Operator blocks**: one operator holds k seats together.
* **Weighted selection without replacement**: the binomial distribution with the largest
  single weight dominates. Checked by Monte Carlo (4,000 draws, the bound holds).

## Results (ε = 1 %, COMPUTED)

| f | smallest stable n (N) | Hypothesis | Assessment |
|---|---|---|---|
| 10 % | 12 (84) | 84 | exactly minimal |
| 15 % | 20 (140) | 140 | exactly minimal |
| 20 % | 44 (308) | 308 | exactly minimal |
| 25 % | 116 (812) | 840 | 840 suffices but is not minimal |
| 30 % | 764 (5,348) for E_int, 772 (5,404) for E_blk | 5,628 | 5,628 suffices, not minimal |
| 33 % | not reachable in the range n ≤ 804 | – | 556,000 … 824,000 seats estimated |

Stricter bounds: at f = 30 % and ε = 0.1 % about 6,216 seats would be needed, more than the
examined range. Full table for all f and ε: research/v32/TABLES.md §2.

## Sensitivity

An estimation error of ±2.5 percentage points in the faulty share changes the required size
strongly:

| f | −2.5 pp | Base | +2.5 pp |
|---|---|---|---|
| 10 % | 8 | 12 | 12 |
| 15 % | 12 | 20 | 28 |
| 20 % | 28 | 44 | 68 |
| 25 % | 68 | 116 | 240 |

## Correlation is the limiting factor

With beta-binomial correlation there is a **lower limit** that no size gets below:
P(share ≥ 1/3) converges to a fixed value. At f = 25 % and ρ = 0.01 it is 10^−1.48, at
f = 20 % and ρ = 0.05 it is 10^−1.08. There **no n is sufficient**. Operator blocks multiply
the required size roughly by the block size (f = 20 %: 44 → 84 → 168 → 336 at 1, 2, 4, 8
seats per operator). Conclusion: without an effective limit on shared operators (cohort cap,
regions, resource proofs) larger sets hardly help.

## Finite pool

With P = 1,000 candidates and f = 30 % one needs n = 120 out of a possible maximum of 140.
With P = 100 at most 12 seats per region are possible. Small networks therefore cannot carry
high faulty shares at all.

## Availability and region failure

Whole regions fail with probability q. Two regions are always tolerated. This gives
P(blocking) = 3.5·10^−8 at q = 0.1 %, 3.4·10^−5 at q = 1 % and 3.8·10^−3 at q = 5 %. Bounds
for independent failures of single seats are in `availability_correlated` (at n = 4 and
10 % failure P(blocking) lies between 3.9·10^−4 and 8.4·10^−3).

## Numerical stability

Exact fractions, scipy, log space and mpmath agree to within 6.3·10^−13 in log10
(N = 84, 308, 840, 5,628).

## Limits of the model

* f is an assumption. Where an attacker gets their share from is described in
  [ECONOMIC_SECURITY.en.md](ECONOMIC_SECURITY.en.md).
* Adaptive attackers who corrupt seats after the election are not modelled. Rotation only
  limits the duration.
* The values apply to one election under the respective model. A wrong model (e.g.
  underestimated correlation) makes the numbers worthless.

Tool: `tools/v32/sizing.py`, raw data: `research/v32/sizing/sizing.json`.
