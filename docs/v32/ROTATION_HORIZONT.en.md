# Diversity horizon of founder replacement (ROT-001a)

*English version of [ROTATION_HORIZONT.md](ROTATION_HORIZONT.md). If the two differ, the German file is the reference.*

State: 2026-12-17. Working state: [TODO.md](../../TODO.md), ROT-001. Tool
[tools/v32/rot_horizon.py](../../tools/v32/rot_horizon.py), data [research/v32/rot_horizon.json](../../research/v32/rot_horizon.json).

**Confirmed:** with FIFO and cohort cap 1, cohorts of 2,016 rounds of 300 s (7 days), full diversity at 308 seats
needs `⌈(308−1)/1⌉ = 307` new cohorts, i.e. **307 weeks (≈ 5.9 years)** of admission history. If only founders
belong to cohort 0, complete replacement needs 308 new cohorts. At 64 seats the same formula gives the 63 weeks
stated in v0.26. This is a **lower bound**: it assumes that at least one qualified applicant is admitted in every
cohort and that an election takes place in time.

**Trade-off (Theorem K1):** a group admitted within one week holds at most `cap·(⌈2016/W⌉+1)` seats at the same time.
Shorter cohorts or larger caps shorten the horizon, but raise exactly this bound:

| Seats | Cap | Cohort (rounds) | full diversity (weeks) | a group from one week holds at most |
|---:|---:|---:|---:|---:|
| 308 | 1 | 2,016 | 307 | 2 |
| 308 | 2 | 2,016 | 153 | 4 |
| 308 | 4 | 2,016 | 76 | 8 |
| 308 | 1 | 288 | 43.9 | 8 |
| 308 | 8 | 2,016 | 38 | 16 |
| 308 | 8 | 288 | 5.4 | 64 |
| 140 | 1 | 2,016 | 139 | 2 |
| 64 | 1 | 2,016 | 63 | 2 |

For 308 seats (7 × 44) the smallest AQ7 blocking set is 93 seats. For 28 seats it is 8. The tool computes these
limits with [`aq7.min_blocking`](../../src/omunta/core/aq7.py) for all table rows that can be split into seven
equal regions. At 64 seats this geometry is not defined. A K1 value below the blocking limit rules out, in this
model, a blockade by exactly one such admission week. The statement applies to fixed caps and ordinary admission
cohorts after the founder transition.

## Measured in the simulator (308 seats)

The comparison uses FIFO with a global cap, 320 weeks and the same synthetic application sequence (seed 11) for all
five cap/window pairs. All other parameters match the
[rule comparison](aq7/ROTATION.en.md#paired-comparison-rot-001b). Time values in weeks from genesis or from
application. The raw data also list waits still open at the cut-off date.

| Cap | Cohort (days) | First time all cohorts within the cap | First time without founders | Longest completed wait | Founders in week 320 |
|---:|---:|---:|---:|---:|---:|
| 1 | 7 | 307.34 | 307.35 | 309.08 | 1 |
| 2 | 7 | 153.25 | 153.27 | 155.26 | 2 |
| 4 | 7 | 76.52 | beyond the observation | 77.47 | 4 |
| 1 | 1 | 46.70 | 46.71 | 64.23 | 1 |
| 8 | 1 | 34.08 | beyond the observation | 34.07 | 8 |

With the base cap the theoretical 307-week lower bound is reached after a further 0.34 weeks. Applications from
cohort 0 make the first complete replacement possible before cohort 308 begins. Founders can be re-elected after
their mandate has expired. Individual applications had been open for about 320 weeks at the cut-off date. The
shorter lower bounds for daily cohorts require enough applications in the matching regions. With eight seats per
daily cohort, supply dominates in this run; the observed horizon is 34.08 weeks compared with 5.43 weeks in the
capacity calculation. In all five runs the cohort occupancy of every new cohort was at most the chosen cap.
