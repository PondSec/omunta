# Economic security

*English version of [ECONOMIC_SECURITY.md](ECONOMIC_SECURITY.md). If the two differ, the German file is the reference.*

Every number is labelled: **PROVEN** (from protocol rules), **MEASURED**, **MODELLED**
(computed from assumptions), **ASSUMED**, **UNKNOWN**. No OMT price is assumed (UNKNOWN).

## Provable monetary lower bound: €0 (PROVEN)

The protocol fixes resource quantities (S0, B0, probation), but no prices. An operator can
use existing capacity and still have electricity or opportunity costs. Their amount does not
follow from the rules. All euro values below are MODELLED from ASSUMED prices.

## Assumptions (ASSUMED)

| Scenario | €/TiB·month | €/Mbit·month | €/kWh | W per unit |
|---|---|---|---|---|
| low | 1.5 | 0.2 | 0.10 | 3 |
| medium | 4.0 | 1.0 | 0.25 | 5 |
| high | 10.0 | 4.0 | 0.40 | 8 |

Professional cost factor 0.35 as a sensitivity for qualification. The participant count is
the honest starting population. With share `f` the additional capacity is
`honest units × f/(1−f)`. Fractions are computed values from the unit mix, available in the
raw data. The euro rates are scenario assumptions at 2026 price levels. Storage and upload
rates assume tariffs without included electricity. A cost month has 30.44 days. The load
stays constant over the period, energy is counted continuously, and the amounts are
undiscounted sums. Purchase, replacement, installation costs, working time, inflation and
revenue are not modelled separately. A committed upload of 5 Mbit/s per unit is a capacity
assumption and states no transferred data volume.

## By network size (MODELLED, medium prices, attacker share 25 %)

| Participants | n | Seats | tolerated f (ε = 1 %) | Qualification € | running €/month |
|---|---|---|---|---|---|
| 100 | 12 | 84 | 10 % | 2,490 | 421 |
| 500 | 60 | 420 | 20 % | 12,452 | 2,106 |
| 1,000 | 120 | 840 | 25 % | 24,904 | 4,212 |
| 10,000 | 120 | 840 | 25 % | 249,039 | 42,115 |
| 100,000 | 120 | 840 | 25 % | 2,490,386 | 421,152 |
| 1,000,000 | 120 | 840 | 25 % | 24,903,863 | 4,211,520 |

"Qualification" values the committed capacity over 180 days. The separately listed operation
covers 30 years of continuous capacity. Costs for the same period may only be counted once.
The share column gives the highest value checked in the binomial table whose stable seat
requirement for the intersection event at ε = 1 % is met. Uniform distribution over seven
regions is a model assumption. In particular, with the chosen 64 GiB per unit no k32 plots
fit according to the current PoCC compatibility check. The tables value resource scenarios.

## Operating costs over 30 years (MODELLED)

Medium prices, attacker share 25 %, annual price decline of 10 % for storage and upload,
constant electricity price. All values in euros, rounded to whole euros. The raw data also
contain the low and high prices and scenarios with 0 % and 20 % price decline.

| Participants | Storage | Upload | Energy |
|---|---:|---:|---:|
| 100 | 1,963 | 39,262 | 22,465 |
| 500 | 9,815 | 196,310 | 112,324 |
| 1,000 | 19,631 | 392,620 | 224,647 |
| 5,000 | 98,155 | 1,963,098 | 1,123,236 |
| 10,000 | 196,310 | 3,926,196 | 2,246,472 |
| 50,000 | 981,549 | 19,630,981 | 11,232,360 |
| 100,000 | 1,963,098 | 39,261,963 | 22,464,720 |
| 500,000 | 9,815,491 | 196,309,813 | 112,323,600 |
| 1,000,000 | 19,630,981 | 392,619,625 | 224,647,200 |

### Price decline for storage and upload at 10,000 participants

| annual price decline | Year 1 | Year 30 | Sum over 30 years |
|---|---|---|---|
| 0 % | €505,382 | €505,382 | €15.2 m |
| 10 % | €505,382 | €95,160 | €6.4 m |
| 20 % | €505,382 | €75,549 | €4.4 m |

## Scheduled emission and nominal reserve

The schedule sets 20 OMT per emission round of 300 seconds, with the first halving from slot
420,420 at the end of the fourth model year. The annual atom sums and the 30-year sum follow
exactly from this schedule (**PROVEN**). For the reserve projection (**MODELLED**) 60 % of
the scheduled emission is taken as the guardian budget, of which notionally 54 % is
immediate and 46 % delayed. The 60 % comes from the v24 profiles. The model calculation uses
annual amounts and assumes even allocation. The AQ7 lab engine uses a fixed block emission,
individual rounding down and a lock of twelve blocks. The reserve is **deferred
compensation**. It gives no voting weight, no seat and no selection weight. The nominal
reserve per seat is a **model value**. It assumes full emission, an equal share per seat and
the regular lock period. The enforceable loss is **UNKNOWN**. It depends on reserve that is
actually bound and recoverable under the profile rules, and on a proof certified in time.
Its euro value stays open. No coin is destroyed in the lab engine: fees are split, and
`supply_check` checks the money supply after every block.

### Halvings, end of emission and reserve rounding (ECON-001, 2026-12-18)

Checked in [tests/v32/test_econ_halving_reserve.py](../../../tests/v32/test_econ_halving_reserve.py)
(**PROVEN** for the scheduled values, **tested** for the certified register):

* All 31 halving boundaries: `reward(b) = reward(b−1) >> 1`, and `scheduled_between` matches
  the individual sum in a window around every boundary. After the last rewarded slot
  (31 × 420,420 − 1 = 13,033,019, after about 124 years) emission is 0. The total is exactly
  `MAX_SUPPLY_ATOMS`.
* An era lasts 1,459.8 days. After 30 years (365.25 days each) 7 eras are complete. By then
  1,671,867,187,500,000 atoms are scheduled, i.e. 99.42 % of the cap.
* The 46 % reserve with cumulative rounding (`reserve_part`) always locks exactly
  `⌊sum · 46/100⌋` over arbitrary credits from all eras, down to 1-atom rewards. No atom is
  lost or created (Hypothesis, 300 sequences). 100 credits of 1 atom lock exactly 46 atoms.
* The certified register crosses the second halving and the end of emission with skipped
  service seats. In every step `scheduled = issued + unissued`, the money-supply identity and
  `burned = 0` hold. After the last slot emission no longer grows, and a replay restores the
  same state.
* `ESI_GUARANTEED` only turns green with documented **and** verified assumptions
  ([tests/v25/test_esi.py](../../../tests/v25/test_esi.py),
  `test_guaranteed_status_requires_verified_assumptions`). No network meets this condition
  today.

## Conclusions

* As the number of participants grows, the modelled attack costs rise linearly, but only
  under the price assumptions.
* With falling storage and upload prices the energy share of the modelled running costs
  rises.
* Security therefore depends on the assumption that no attacker owns a large part of the
  qualified capacity. That is an assumption and not a proof.

Tool: `tools/v32/economics.py`, raw data `research/v32/economics/economics.json`.
