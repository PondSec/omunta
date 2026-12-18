# Selection and rotation – comparison A–F

*English version of [ROTATION.md](ROTATION.md). If the two differ, the German file is the reference.*

Simulation: `tools/v32/selection.py`, seed 3207, 1,500 elections, 7 regions, start with
4 founders per region, probation of 30 elections, cohort length of 10 elections, cap of 1 per
cohort and region, rotation of 1 seat per region and election. Label: SIMULATED.

| Method | Description |
|---|---|
| A | FIFO by entry |
| B | FIFO with cohort cap |
| C | uniform lottery |
| D | capacity-weighted lottery |
| E | PoCC qualification + cohort cap |
| F | E + adaptive AQ7 (growth by controller) |

## Households only

| | Mean wait | Gini | Founders replaced after election | Guardians at the end |
|---|---|---|---|---|
| A | 168 | 0.54 | 105 | 28 |
| B | 171 | 0.54 | 51 | 28 |
| C | 309 | 0.74 | 364 | 28 |
| D | 290 | 0.76 | 196 | 28 |
| E | 145 | 0.60 | 100 | 28 |
| F | 149 | 0.57 | 100 | 308 |

## With professional operators

| | Max. seat share of one entity | Gini | Elections with blocking size |
|---|---|---|---|
| A | 0.143 | 0.65 | 0 |
| B | 0.036 | 0.65 | 0 |
| C | 0.107 | 0.80 | 0 |
| D | 0.143 | 0.90 | 0 |
| E | 0.036 | 0.78 | 0 |
| F | 0.054 | 0.63 | 0 |

## Findings

* The cohort cap (B, E) limits large operators most effectively (max. 3.6 %).
  Capacity weighting (D) rewards size and has the highest inequality.
* Uniform lotteries (C, D) lead to long waits and high inequality over time, because terms
  are not limited (mean 28 elections).
* With B the founders are fully replaced after 51 elections, with A, E, F after about 100.
* F grows to 308 seats, lowers the Gini value compared with E and keeps the largest share
  at 5.4 %.
* In no run did an entity reach blocking size. This is a simulation result under the
  assumed operator sizes and not a proof.

The overall-assignment thread compares the rotation rules with identical criteria under
ROT-001b. This simulation is preliminary work for that.

## Paired comparison (ROT-001b)

The [tool](../../../tools/v32/rot_compare.py) and the
[raw data](../../../research/v32/rotation_comparison.json) are reproducible with
`python tools/v32/rot_compare.py`.

The comparison covers 52 weeks with 28 seats (7 × 4), 20 rounds per election, and at most
one admission and one regular change per region and election. For each seed (11 and 29) all
eight rules receive the same sequence of one daily application and two additional
applications per week. The synthetic capacity weights are 1, 2 or 4 units. The study
simplifies qualification to immediate eligibility after admission and simulates no
departures. The order of the regions stays fixed. Each application stands for its own
credential.

Waiting time starts with the application, including the wait before admission. The table
gives the range between the two seeds. Running waits are measured at the cut-off date. The
tenure Gini counts all newly admitted credentials, including those never elected. The mean
tenure counts completed mandates, including founding mandates. Maxima for completed mandates
and mandates still running at the cut-off date are in the raw data. "Generations" counts one
notional generation per 28 distinct credentials elected for the first time. Individual
founders can be elected again later after a change.

| Rule | Tenure Gini | Mean tenure (elections) | Longest completed wait (elections) | Never elected at the end | Longest running wait (elections) | Founders at the end | Generations |
|---|---:|---:|---:|---:|---:|---:|---:|
| FIFO (A) | 0.458–0.459 | 4.05–4.06 | 70–71 | 5 | 61–65 | 0–2 | 16 |
| Interleaved FIFO (B) | 0.460–0.461 | 4.05–4.06 | 212–254 | 6–7 | 100–200 | 2 | 16 |
| Uniform lottery (C) | 0.456–0.458 | 4.05–4.06 | 234–271 | 3–6 | 85–262 | 0–4 | 16 |
| Adaptive cap with FIFO (D) | 0.472–0.473 | 4.75–4.76 | 135–176 | 5 | 61–65 | 0–1 | 16 |
| Fixed cap with FIFO (F) | 0.470–0.477 | 8.15–8.23 | 2,886–2,903 | 4–5 | 46–61 | 0–1 | 16 |
| Capacity-weighted lottery | 0.517–0.527 | 4.05–4.06 | 431–596 | 7–8 | 200–624 | 0–2 | 16 |
| Fixed cap with uniform lottery | 0.477–0.485 | 8.07–8.27 | 3,079–3,122 | 1–7 | 83–136 | 1 | 16 |
| Fixed cap with weighted lottery | 0.508–0.526 | 8.15–8.16 | 3,182–3,491 | 7–9 | 314–369 | 0–1 | 16 |

All initial founders were replaced at least once. The fixed caps kept every new cohort at
one seat at most. The other rules reached eight to nine seats in a single new cohort. With
28 seats the theoretical AQ7 blocking limit is eight. In both seeds capacity weighting went
along with a higher tenure Gini than the corresponding unweighted lottery. For the chosen
cadence FIFO has the shortest longest completed wait. The fixed cap lengthens the wait and
limits simultaneous cohort occupancy. The results apply to these synthetic application
sequences.
