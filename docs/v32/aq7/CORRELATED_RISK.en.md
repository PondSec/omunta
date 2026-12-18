# Correlated failures: region, operator, infrastructure (Q7-002)

*English version of [CORRELATED_RISK.md](CORRELATED_RISK.md). If the two differ, the German file is the reference.*

Tool: [tools/v32/correlated_risk.py](../../../tools/v32/correlated_risk.py),
raw data: [research/v32/risk/correlated.json](../../../research/v32/risk/correlated.json),
test: [tests/v32/test_correlated_risk.py](../../../tests/v32/test_correlated_risk.py).
Reproduction: `python3 tools/v32/correlated_risk.py --samples 200000 --seed 3202`.

The existing 30-year model ([THIRTY_YEAR_MODEL.en.md](THIRTY_YEAR_MODEL.en.md)) treats
region failures and correlated seat faults separately. This model puts them into a hierarchy
and shows for every planned geometry how strongly availability and fault tolerance depend on
each assumption. All numbers apply **per observation** (e.g. one day). They are model results
under the stated assumptions and not measurements.

## Model

| Level | Assumption | Base value |
|---|---|---|
| Zone | 3 macro zones with 3, 2 and 2 regions (e.g. a shared submarine cable, one jurisdiction); a zone fails with q_zone | 10⁻⁴ |
| Region | every region fails independently with q_region | 10⁻³ |
| Infrastructure | 6 providers (cloud, AS, hosting), market shares falling geometrically from the largest share; a provider fails with q_provider and takes all operator blocks hosted with it in all regions down | share 35 % (35/24/17/11/8/5 %), q = 10⁻³ |
| Operator | blocks of k seats of one operator in one region, block on one provider; operator crash q_operator | k = 1, q = 0.5 % |
| Seat | independent failure q_seat | 1 % |
| Compromise | operator with p_operator (whole block Byzantine), provider with p_provider (all blocks on it Byzantine) | 10 %, 0 |

*Availability:* the reachable honest seats per region must satisfy the AQ7 rule (vectorised,
checked against `aq7.accept`). Monte Carlo with 200,000 samples per point. Check against
exact enumeration (n = 4, seat failures of 10 % only): exactly 3.14·10⁻³, within the 95 %
interval of the simulation. If no failure is observed, the table shows the one-sided 95 %
bound 3/S (< 2·10⁻⁵), never 0.

*Safety:* conflicting certificates need at least 2T − N Byzantine seats (Theorem 5, proven
for all n with Z3). P(Byzantine ≥ 2T − N) is therefore an upper bound of the risk per
observation. It is computed exactly (binomial mixture over all provider subsets).

## Two fixed limits that no seat count removes

1. **Three whole regions always block**, because 3n > N − T holds for every n. So
   P(at least three regions missing) is a lower bound of unavailability. With a three-region
   zone it is practically equal to q_zone: 1.0·10⁻⁴ (base), 1.0·10⁻³ and 1.0·10⁻² for
   q_zone = 10⁻³ and 10⁻². Without zones and with q_region = 10⁻³ it would be 3.5·10⁻⁸.
2. **Even loss in all regions.** AQ7 accepts at most the following loss if it hits all seven
   regions equally:

   | Seats | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
   |---|---|---|---|---|---|---|---|---|---|
   | Seats per region | 1 | 2 | 3 | 6 | 9 | 14 | 19 | 26 | 39 |
   | Share | 25 % | 25 % | 25 % | 30 % | 32.1 % | 31.8 % | 31.7 % | 32.5 % | 32.5 % |

   A provider with a larger market share is a single point of failure for the whole network,
   regardless of how many seats there are.

## Availability: sensitivity (unavailability per observation)

One parameter changed at a time, all others at the base value.

| Parameter | Value | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
|---|---|---|---|---|---|---|---|---|---|---|
| Base | – | 1.3e-3 | 8.8e-4 | 9.8e-4 | 9.4e-4 | 8.1e-4 | 8.6e-4 | 9.7e-4 | 1.0e-3 | 1.0e-3 |
| q_provider | 0 | 8.5e-5 | 7.0e-5 | 1.3e-4 | 1.4e-4 | 1.0e-4 | 1.2e-4 | 1.1e-4 | 1.0e-4 | 6.5e-5 |
| q_provider | 1e-2 | 1.3e-2 | 8.2e-3 | 8.4e-3 | 8.5e-3 | 8.4e-3 | 8.8e-3 | 9.2e-3 | 9.7e-3 | 9.8e-3 |
| q_provider | 5e-2 | 6.7e-2 | 4.8e-2 | 4.9e-2 | 4.8e-2 | 4.8e-2 | 5.0e-2 | 5.3e-2 | 5.4e-2 | 5.4e-2 |
| largest share | 20 % | 5.7e-4 | 1.5e-4 | 1.1e-4 | 1.3e-4 | 8.0e-5 | 8.5e-5 | 1.1e-4 | 1.1e-4 | 1.2e-4 |
| largest share | 50 % | 1.6e-3 | 1.4e-3 | 1.2e-3 | 1.1e-3 | 1.1e-3 | 1.1e-3 | 1.1e-3 | 1.1e-3 | 1.2e-3 |
| q_zone | 0 | 1.2e-3 | 6.9e-4 | 8.9e-4 | 8.5e-4 | 8.2e-4 | 8.9e-4 | 8.1e-4 | 9.0e-4 | 9.3e-4 |
| q_zone | 1e-3 | 2.2e-3 | 1.9e-3 | 1.7e-3 | 1.8e-3 | 1.8e-3 | 1.8e-3 | 1.8e-3 | 1.9e-3 | 2.0e-3 |
| q_zone | 1e-2 | 1.2e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 | 1.1e-2 |
| q_region | 1e-2 | 1.6e-3 | 1.0e-3 | 1.1e-3 | 1.0e-3 | 9.7e-4 | 1.0e-3 | 1.2e-3 | 1.0e-3 | 1.1e-3 |
| q_region | 5e-2 | 7.0e-3 | 6.0e-3 | 5.9e-3 | 5.3e-3 | 5.3e-3 | 5.1e-3 | 5.3e-3 | 5.2e-3 | 5.1e-3 |
| q_seat | 5e-2 | 1.8e-3 | 1.2e-3 | 1.3e-3 | 1.3e-3 | 1.1e-3 | 1.1e-3 | 1.2e-3 | 1.0e-3 | 1.2e-3 |
| q_seat | 1e-1 | 7.1e-3 | 1.9e-3 | 1.8e-3 | 1.7e-3 | 1.7e-3 | 1.6e-3 | 1.6e-3 | 1.6e-3 | 1.5e-3 |
| q_operator | 5e-2 | 2.0e-3 | 1.0e-3 | 1.3e-3 | 1.2e-3 | 1.2e-3 | 1.4e-3 | 1.3e-3 | 1.2e-3 | 1.2e-3 |
| block size k | 8 | – | 9.8e-4 | – | – | – | – | – | 9.4e-4 | 8.7e-4 |

Statistical uncertainty: at 10⁻³ about ±1.4·10⁻⁴ (95 %). Differences below this value are
noise. All values and intervals are in the JSON file.

**Reading.** The base is about 10⁻³, and that is almost entirely the failure of the largest
provider (35 % > limit from the table above). Without provider failures unavailability drops
by an order of magnitude to ≈ 10⁻⁴; then the three-region zone dominates. More seats help
against independent failures (q_seat = 10 %: 7.1·10⁻³ at 28 seats, 1.5·10⁻³ at 840), but
hardly against correlated ones. At 28 seats the tolerance is smallest at 25 %, so this
geometry reacts most strongly to seat failures.

## Safety: sensitivity (P(Byzantine ≥ 2T − N) per observation)

| Parameter | Value | 28 | 56 | 84 | 140 | 196 | 308 | 420 | 560 | 840 |
|---|---|---|---|---|---|---|---|---|---|---|
| p_operator | 5 % | 5.6e-7 | 1.3e-12 | 3.5e-18 | 3.1e-27 | 2.8e-36 | 2.6e-56 | 2.6e-76 | 8.3e-100 | 9.9e-149 |
| p_operator | 10 % (base) | 2.4e-4 | 2.2e-7 | 2.3e-10 | 6.8e-15 | 2.1e-19 | 9.8e-30 | 4.9e-40 | 6.9e-52 | 6.9e-77 |
| p_operator | 20 % | 3.9e-2 | 4.5e-3 | 5.9e-4 | 5.5e-5 | 5.1e-6 | 1.1e-8 | 2.5e-11 | 3.9e-14 | 2.4e-20 |
| p_operator | 25 % | 1.4e-1 | 4.9e-2 | 1.9e-2 | 8.8e-3 | 4.1e-3 | 3.6e-4 | 3.3e-5 | 3.5e-6 | 1.7e-8 |
| p_operator | 30 % | 3.2e-1 | 2.1e-1 | 1.5e-1 | 1.6e-1 | 1.5e-1 | 8.5e-2 | 5.1e-2 | 3.7e-2 | 1.4e-2 |
| block size k | 2 | 9.2e-3 | 2.4e-4 | 7.0e-6 | 3.5e-8 | 1.8e-10 | 1.1e-15 | 7.2e-21 | 7.9e-27 | 2.3e-39 |
| block size k | 4 | 2.6e-2 | 9.2e-3 | 6.1e-4 | 9.1e-5 | 2.8e-6 | 1.4e-8 | 1.5e-11 | 3.2e-14 | 7.2e-21 |
| block size k | 8 | – | 2.6e-2 | – | – | – | – | – | 3.5e-8 | 1.5e-11 |
| p_provider | 10⁻³ | 1.6e-3 | 1.2e-3 | 1.1e-3 | 1.3e-3 | 1.3e-3 | 1.2e-3 | 1.2e-3 | 1.2e-3 | 1.1e-3 |
| p_provider | 10⁻² | 1.4e-2 | 1.2e-2 | 1.2e-2 | 1.3e-2 | 1.3e-2 | 1.3e-2 | 1.2e-2 | 1.2e-2 | 1.2e-2 |
| largest share (p_provider = 10⁻³) | 20 % | 1.1e-3 | 3.6e-4 | 1.8e-4 | 1.2e-4 | 8.8e-5 | 3.4e-5 | 2.1e-5 | 1.7e-5 | 1.5e-5 |
| largest share (p_provider = 10⁻³) | 30 % | 1.5e-3 | 9.4e-4 | 8.4e-4 | 9.7e-4 | 1.0e-3 | 1.0e-3 | 1.0e-3 | 1.0e-3 | 1.0e-3 |

**Reading.** Against independently compromised operators size helps a great deal, as long
as p_operator stays well below the overlap share (2T − N)/N ≈ 33.6 %. Operator blocks of size
k act like a geometry smaller by the factor k (840 seats with k = 8 ≈ 105 independent units).
A compromised infrastructure that, together with the other compromised operators, exceeds
the overlap share makes the risk equal to p_provider, **independent of the seat count**: with
a 30 % share and 10 % compromised operators the expected share is 37 % > 33.6 %.

## Conclusions for sizing

1. Up to 840 seats the seat count is not the limiting factor for availability. The limiting
   factors are infrastructure concentration and zones with three or more regions.
2. An effective cap per provider is needed: below the limit from the table "Even loss"
   (≤ 25 % up to 84 seats, ≤ 30 % from 140 seats) with a safety margin for binomial
   fluctuation per region. With a 20 % maximum share unavailability drops to ≈ 10⁻⁴.
3. For safety the following must hold: largest infrastructure share + share of compromised
   operators < (2T − N)/N. This is an assumption about allocation that the protocol does not
   enforce today (providers are not recorded).
4. No zone may contain three regions, otherwise q_zone is the lower bound of unavailability.

## Limits

* All parameters are assumptions, not measured values. The tables show sensitivity, not a
  prediction.
* A provider is assumed to fail completely. Partial failures (single data centres) lie in
  between.
* The safety bound 2T − N is necessary but not sufficient for a conflict; the true risk can
  be smaller. Adaptive attackers who compromise after the election are not covered, as in
  the 30-year model.
* Per observation, not summed over 30 years. Summation over elections is in the 30-year
  model; availability failures are temporary and are not summed.
