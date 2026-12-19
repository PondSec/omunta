# Sybil resistance with PoCC in the protocol path (POCC-002, SYBIL-001)

*English version of [SYBIL_RESISTANCE.md](SYBIL_RESISTANCE.md). If the two differ, the German file is the reference.*

**As of:** 19 December 2026 · profile `v32-pocc` (research profile, selectable only via the genesis)
· rules: [PROTOCOL.en.md § POCC-002](../PROTOCOL.en.md#pocc-002--v32-pocc) · code:
[ocgp/pocc.py](../../../src/omunta/ocgp/pocc.py)

## Short answer

**How far does Sybil resistance go?** The registry requires ticket-bound space proofs and
signed bandwidth reports. The target per unit is one k32 plot and 5 Mbit/s over a shared window,
with a 180-epoch qualification history. A signature authenticates a report. It cannot establish
that traffic was divided equally or that storage remained continuously allocated.

* **Lottery:** at fixed credited weight, splitting is neutral for the first draw only.
  For several places it can help (§3.1). The simulated seat-to-capacity ratios of 0.98–1.02
  describe the sampled populations.
* **Concentration:** multiple keys may have the same owner. With 28 seats an operator holding 15 % of the capacity blocks liveness in
  about 3 % of seat configurations, with 25 % in about 30 %. Security therefore depends on honest
  participants providing a large majority of the capacity. Network size does not change the share, only the
  price.
* **Open points that matter:** the bandwidth measurement is an attestation by three beacon-assigned prober
  seats (majority value, POCC-002a), not a proof. Even honest reports can over-credit unequal
  streams (§3.5). One global window limits the network size to the probers' download capacity (28 × 1 Gbit/s:
  5,600 full-rate units). A fast GPU can recompute about seven k32 plots inside the response deadline. WAN,
  compressed plots are not measured. Since POCC-002d no proposer can steer the lottery seed; a committed
  seat that withholds its secret can still choose once between two values and is barred for it.

## 1. What is implemented

| Component | Rule in profile `v32-pocc` | Test |
|---|---|---|
| Plot binding to the ticket key | plot id = `plot_id(ticket, index)`, exclusive per member; guardian and ticket signature; ticket ≠ guardian key; re-registration restarts probation; plots count only from the next epoch | `test_ticket_binding_rules`, `test_ticket_replay_on_another_head_is_rejected`, `test_qualification_needs_the_full_probation_and_restarts_on_new_ticket` |
| Space proof in every replica | chiapos proofs for beacon challenges, ≥ 4 valid, one attempt per plot and epoch, response deadline 1 round | `test_response_deadline_and_beacon_binding`, `test_forged_and_truncated_proofs_do_not_count` |
| Bandwidth probe | 4 s lead-in, 20 s window, only bytes inside the window; reports from k = 3 beacon-assigned seats, the majority value counts (m-th largest, m = 2); complete group; 30 ‰ tolerance on the group total | `test_probe_needs_assigned_seat_and_complete_group`, `test_shared_uplink_is_split_never_multiplied`, multi-process run |
| Household cap | at most `pocc_unit_cap` = 10 units per member | `test_household_cap_limits_units_per_credential` |
| Continuous capacity | 98 % of 180 epochs, validity 2 epochs | `test_lapse_expires_qualification` |
| Guardian lottery | weighted draw without replacement by snapshot units (one key per candidate), seed = commit-reveal value, cohort cap afterwards | `test_lottery_order_is_deterministic_and_proportional`, `test_pocc_qualified_member_wins_seat_unqualified_never`, `test_lottery_keys_are_per_candidate` |
| Commit-reveal beacon (POCC-002d) | seats commit in e − 2, reveal in the first half of e − 1; R without block content; withholding visible and barred | [tests/v32/test_pocc_beacon.py](../../../tests/v32/test_pocc_beacon.py) |
| Founder cohort (ROT-001e) | genesis members form their own cohort | `test_genesis_cohort_is_separate`, `test_separate_genesis_cohort_ends_the_wait` |
| Determinism | replay from genesis gives the same state root | `test_replay_from_genesis_reproduces_pocc_state` |

All registry tests run with real ML-DSA-65 signatures and real chiapos plots (k = 18, lab parameters) in
[tests/v32/test_pocc_protocol.py](../../../tests/v32/test_pocc_protocol.py).

## 2. Classification of the statements

| Statement | Kind | Evidence |
|---|---|---|
| With additive resources before caps, splitting never yields more units (Theorem P1) | **proven** | [MATHEMATICAL_PROOFS.en.md](MATHEMATICAL_PROOFS.en.md), Hypothesis test |
| Fixed weight, first draw only | proportional by construction, counterexample for two places | §3.1 |
| Identity without plot and probe: 0 units | **tested** in the registry | `test_self_dealt_service_gives_no_units` |
| Foreign plots can neither be counted nor blocked | **tested** (plot id derived from the member's own ticket) | `test_ticket_binding_rules` |
| One uplink counts at most once plus 3.1 % in a window | **measured** (multi-process, loopback) and **tested** in the registry | sections 3.5, 4 |
| Switching groups across epochs does not qualify | **computed** with the consensus function | section 3.6 |
| Seat share ≈ unit share, blocking probabilities | **modelled** (Monte Carlo, assumed household mix) | section 3.2 |
| With two equal honest reports, the third seat cannot change the median | **tested** (registry and multi-process run) | sections 4, 5 |
| A majority of the assigned probers measures honestly and simultaneously | **assumed** | section 5 |
| Cost per unit, professional factor | **assumed** (economics.py) | section 3.7 |
| Recomputing a k32 plot in 80–90 s on a GPU | **external source** | [chia.net, 2023-01-21](https://www.chia.net/2023/01/21/gpu-plotting-is-real-and-very-fast/) |

## 3. Attacks and results

Data: [research/v32/sybil/sybil.json](../../../research/v32/sybil/sybil.json), tool
[tools/v32/sybil_attacks.py](../../../tools/v32/sybil_attacks.py). Household mix as in economics.py (1, 2, 4,
8 units at 55/25/15/5 %), regions evenly distributed.

### 3.1 Many identities per operator

One region with 100 households (211 units). The attacker has 40 units. 3,000 draws with the consensus
function `order()`:

| Split | counted units | expected first seat | measured first seat | share of 4 seats |
|---|---:|---:|---:|---:|
| 1 identity with 40 (cap 10) | 10 | 4.5 % | 5.2 % | 4.5 % |
| 4 × 10 | 40 | 15.9 % | 16.3 % | 15.7 % |
| 8 × 5 | 40 | 15.9 % | 17.2 % | 16.0 % |
| 40 × 1 | 40 | 15.9 % | 17.8 % | 16.3 % |

The standard error per cell is about 0.7 percentage points. Re-measuring 40 × 1 with 15,000 draws gave 15.6 %
first seat (expected 15.9 %). Since POCC-002d `order()` uses one key per candidate (exact
Efraimidis–Spirakis); the law of the draw is the same.

**Counterexample before cohort filtering.** Two places, one honest key of weight 2,
one operator of weight 2. With one key each, each gets exactly one place. With two keys
of weight 1 the operator still wins the first draw with probability 1/2, but wins both
with probability (2/4)(1/3) = 1/6. It therefore averages 7/6 places. At 6,000 fixed seeds
the two cases yielded 6,000 and 7,002 places. Reproduce with
`python -m pytest -q -s tests/v32/test_sybil_attacks.py -k split_changes`.
For a conservative raw ranking model, split the operator into unit weights. In the ideal
continuous draw the maximum of w independent uniform keys has CDF x^w, exactly that of
a single weighted key. Keeping the remaining keys can only add places for the operator.
This argument assumes fixed credited units, an unbiased seed and no downstream filters.
It does not cover cohort caps, regional assignment, cooling or beacon withholding.

### 3.2 Large operator against the seat distribution (Douceur bound)

Independent weighted draw of all seats, 2,000 repetitions, the attacker chooses the best distribution over
1 to 7 regions. The cohort cap is ignored, so the values hold for a patient attacker. Blocking = the remaining
seats do not satisfy the AQ7 rule (7 × 4: at least 8 seats needed). "≥ 10" = at least the number from which
conflicting certificates become possible.

| Attacker share of all units | 28 seats blocking | 28 seats ≥ 10 | 56 seats blocking | 112 seats blocking |
|---:|---:|---:|---:|---:|
| 5 % | 0.0 % | 0.0 % | – | – |
| 10 % | 0.5 % | 0.1 % | 0.0 % | 0.0 % |
| 15 % | 3.2 % | 0.6 % | 0.1 % | 0.0 % |
| 20 % | 13.1 % | 4.0 % | 0.9 % | 0.0 % |
| 25 % | 31.3 % | 13.0 % | 8.0 % | 2.1 % |
| 30 % | 53.5 % | 25.5 % | 30.0 % | 19.4 % |
| 33 % | 66.6 % | 38.0 % | – | – |

Values for 10,000 households. 1,000 and 100,000 households give the same shares within the Monte Carlo
spread, because only the share matters. The ratio of seat share to unit share lies between 0.98 and 1.02 in
all runs. Concentrating on a few regions gains the attacker little (at best +1 to +2 percentage points).

**Consequence:** PoCC makes seats expensive, but only proportionally. With 28 seats the network is
measurably at risk from 10–15 % attacker capacity. Larger committees reduce the variance markedly: 112 seats
show no blocking at 20 %. This supports the size choice in [SCALING.en.md](SCALING.en.md) and is no
substitute for an honest capacity majority.

### 3.3 Dynamic rotation: rush versus patience

Simulator `rotation26` with the profile's rule (weighted lottery under cohort cap 1, separate founder cohort,
k = 1, 104 weeks, mean over the second half):

| Attacker share | arrival | identities | mean seat share | max seats | elections with ≥ 8 seats |
|---:|---|---:|---:|---:|---:|
| 10 % | all in week 1 | 17 | 2.9 % | 1 | 0 % |
| 10 % | one per week | 17 | 9.9 % | 9 | 0.2 % |
| 25 % | all in week 1 | 50 | 3.3 % | 1 | 0 % |
| 25 % | one per week | 50 | 26.3 % | 17 | 46.1 % |
| 33 % | one per week | 73 | 34.3 % | 19 | 79.2 % |

The cohort cap stops a rush completely (Theorem K1: one cohort, one seat). A patient attacker reaches its
capacity share. Because of the temporal correlation of rotation it then spends long periods above the
blocking threshold.

### 3.4 Self-dealing

Vault and service receipts do not enter the PoCC history; the consensus state has no field for them.
10¹⁵ self-supplied vault bytes and 10⁶ service receipts give 0 units.

### 3.5 Shared uplink

Uplink 20 Mbit/s, B0 = 5 Mbit/s, 4 units would be honest:

| Identities | jointly declared group | separate groups in the same window |
|---:|---:|---:|
| 1–4 | 1–4 units | 1–4 units |
| 5–8 | 0 units | 0 units |

The table assumes equal shares. With unequal flows, even honest extrapolation can
over-credit. The registry test `test_asymmetric_streams_can_exceed_physical_capacity`
supplies synthetic rates of 1.65, 1.65 and 0 Mbit/s per group. Multiplying each by
three gives a median of 4.95 Mbit/s, above the 4.85 threshold. Three groups with
separate valid lab plots earn three units on 9.9 Mbit/s combined. This demonstrates
one epoch in the registry. It does not show WAN feasibility or sustained qualification.

### 3.6 Switching groups and plot recomputation

* **One uplink for several identity sets in turn across epochs:** with 2, 3 or 5 sets none qualifies
  (0 units), because each set needs 98 % of the 180 epochs. The slack of the availability rule gains at most
  180/177 = +1.7 %.
* **Several measurement windows per epoch** would count one uplink W times. The profile therefore requires
  one global window. The control run with separate windows let all four Sybil identities pass.
* **Plot recomputation:** measured (chiapos 2.0.12, one thread, machine under load) k = 18: 1.4 s,
  k = 19: 2.5 s, k = 20: 4.8 s per plot; answering 16 challenges: 0.07–0.12 s. Extrapolated, a k32 plot
  needs about 31,000 s on a CPU and cannot be recomputed inside the deadline (at most 2 rounds = 600 s).
  According to chia.net a GPU needs 80–90 s per k32 plot. One GPU thus replaces about **7 plots (≈ 683 GiB)
  of disk per epoch**. That costs more than the disk itself, but is not impossible. Compressed plots were not
  measured.

### 3.7 Advantage of large operators in money (assumptions)

Mid prices from economics.py: €6.29 per unit and month for a household, professional factor 0.35. For a 1 %
blocking probability per seat configuration (28 seats) a professional needs 15 % of the capacity:

| Households | honest units | attacker units | attacker cost per month | cost of all honest per month |
|---:|---:|---:|---:|---:|
| 1,000 | 1,954 | 345 | ≈ €760 | ≈ €12,300 |
| 10,000 | 20,551 | 3,627 | ≈ €7,990 | ≈ €129,400 |
| 100,000 | 205,986 | 36,350 | ≈ €80,100 | ≈ €1.3 million |

A professional gets about 2.9 times as many seats per euro as a household. That is the real lever of large
operators, not a protocol bug. Only a large honest base, whose disk and line already exist, counters it.

## 4. Multi-process run

[tools/v32/pocc_multiprocess.py](../../../tools/v32/pocc_multiprocess.py),
[research/v32/sybil/multiprocess.json](../../../research/v32/sybil/multiprocess.json),
[tests/v32/test_pocc_multiprocess.py](../../../tests/v32/test_pocc_multiprocess.py).
Three prober processes, one relay process with shared rate limiting per physical uplink and one prover process
per identity, 17 operating-system processes in total. Each prover splits its stream over the three probers;
each prober attests its own measurement, and the registry counts the majority value. Each prober sends its own nonce to all provers, every data stream is
SHAKE-256(domain | nonce | identity). The attestations go through the real registry together with chiapos
proofs.

| Uplink | identities and groups | measured per identity | units in the registry |
|---|---|---:|---:|
| honest, 1 · B0 | 1 | ≈ 1.00 · B0 | 1 |
| honest household, 2 · B0 | 2 in one group | ≈ 1.00 · B0 | 1 each |
| Sybil, 2 · B0 | 4 in 4 groups | ≈ 0.5 · B0 | 0 |
| Sybil, 2 · B0 | 3 in one group | ≈ 0.67 · B0 | 0 |
| Sybil, 2 · B0, **separate windows** | 4 in 4 groups | ≈ 0.99 · B0 | would be 4 |

In this balanced run the result is the same when one prober lies: if it inflates the Sybil groups twentyfold or reports 0 for
the honest groups, the units stay unchanged (`test_global_window_through_the_registry`, parametrized). Two
lying probers out of three prevail (`test_two_dishonest_probers_of_three_win`).

When the honest reports differ, the third seat can move the median between
them. In the [short-window replay](../../../research/v32/DEV_REGRESSION.en.md)
the two honest reports straddled the 3.88 Mbit/s threshold. Inflating the
third report changed C3 from zero to one unit in `v32-pocc`. The same
reports yielded zero in `v32-pocc-strict` (`test_replay_legacy_c3_rate_skew`).

Measured on loopback with emulated uplinks, not over a WAN.

## 5. Limits and open problems

1. **Douceur bound (fundamental):** without personal identity, proportionality is the best achievable.
   Keys, regions, IPs or tickets are never counted as independent people.
2. **Probers are a majority assumption (POCC-002a):** the registry checks signatures, assignment and
   completeness of the group and counts the majority value of three assigned seats. A single malicious seat
   can move the result within the honest range. Whether the measurement was simultaneous and correct is not
   checked. An attacker controlling two of a group's three seats can attest bandwidth to it. With a seat
   share q this happens per group with about 3q² − 2q³ (q = 15 %: 6.1 %; q = 25 %: 15.6 %). Since Sybil
   groups are separate groups, an attacker with many groups then draws many lots; such units only pay off
   if the plots are real, because the space proofs stay trustless. More probers (k = 5) lower the rate at
   q = 25 % to 10.4 %. The total load on the probers does not grow, because each prover splits
   its stream; but each prober measures only a third of the stream, which makes each measurement less precise.
3. **Prober capacity (POCC-002b, model).** Plan for one simultaneous 20 s window.
   For each prober j with usable payload rate D_j, require
   Σ over groups assigned to j of (units × B0 / 3) ≤ D_j. This assumes three equal streams
   and all three links operating at target rate. With B0 = 5 Mbit/s and 28 × 1 Gbit/s,
   each prober can serve 600 unit shares. Counting three shares per unit gives at most
   5,600 full-rate units (70 GB per window), or 56,000 at 10 Gbit/s. If all groups draw
   the same triple, only 600 fit. Reserve headroom for traffic overhead and uneven draws.
   This is a planning ceiling. The registry checks neither receiver load nor equal splitting.
   Two streams at 0.97 B0 / 3 and a third at zero can pass the median after scaling and
   tolerance. Thus credited units need not obey the full-rate bound.
   Staggering windows by 1 s lets a sender deliver 21 B0·s across their union instead of
   20, even with 19 s overlap. Keep one window. Extra full nodes count only with independently
   established capacity and trustworthy assignment. Open registration alone invites Sybils.
4. **Round-granular deadline:** with 300 s rounds the deadline is 300–600 s. A GPU then replaces about
   7 plots per epoch. Shorter deadlines need sub-round challenges, for example coupled to the probe.
   Compressed plots are not measured.
5. **Beacon (POCC-002d):** the lottery and prober assignment depend only on the commit-reveal value R_e,
   no longer on the parent head. Measured (`sybil.json`, section `beacon`; one region with 4 seats, attacker
   with 15 % of the units, fair 0.61 seats): whoever can pick the best of N seeds gets on average
   0.96/1.29/1.94/2.47 seats for N = 2/4/16/64. Before, the proposer of the snapshot step could try many
   variants of the parent head, so N was large. Now only withholding is left: t colluding committed seats
   choose among 2^t values. This is visible and the seat is barred for `pocc_probation_epochs` epochs, but it
   remains a real advantage (one withholder: 0.96 instead of 0.61 seats in that election). See §8 for the
   limits of delay and threshold schemes. The old
   sequential draw also had a second lever: an operator with 8 identities could choose which of them stand
   and reached 1.60 instead of 0.66 seats. With one key per candidate this has no effect (0.58 = 0.58). The
   challenges still mix in the parent head so that they stay secret until the epoch starts; the proposer can
   choose there to a limited extent, which does not help without a real plot.
6. **Admission:** membership still comes from guardian endorsement as in `v32-adaptive-q7`. PoCC decides
   qualification and lottery weight, not admission.
7. **Regions are self-declared.** The simulation shows only a small gain from concentration.
8. **S0:** provisionally one k32 plot. The owner's decision is pending.
9. **No WAN, hardware or field measurement.** Costs and household mix are assumptions.

## Reproduction

```
pip install -e '.[test,research,v31-lab]'
python -m pytest -q tests/v32/test_pocc_protocol.py tests/v32/test_pocc_multiprocess.py \
    tests/v32/test_sybil_attacks.py tests/v32/test_rot_genesis_cohort.py
python tools/v32/sybil_attacks.py          # about 3 minutes on 4 cores
python tools/v32/pocc_multiprocess.py      # about 1 minute
python tools/v32/rot_genesis_cohort.py     # about 15 minutes
```

## 6. POCC-002a – conservative lower bound in the lab

`omunta.v32.pocc_accounting.supported_bps` is used in §9. The original `v32-pocc` registry
still uses the majority value. Assume k distinct assigned receivers, unique
verified reports, disjoint unicast traffic in a common window and at least
m = ⌊k/2⌋ + 1 honest receivers. Each reports k times its own payload rate.
Missing reports count as zero. Fewer than m reports fail validation.

The sum of the m smallest values cannot exceed the sum of any honest subset
of size m. Dividing by k and rounding down therefore bounds actual throughput
from below before tolerance. No larger safe bound follows from those numbers
alone. Exactly the smallest m could be honest and all others invented.
Multicast or a dishonest majority invalidates the argument.

With three extrapolated reports of 4.95 / 4.95 / 0 Mbit/s the bound is
1.65 Mbit/s. Three equal streams need a combined 7.275 Mbit/s to reach the
4.85 Mbit/s threshold. A silent seat can halve the credit again. Cost and
selective denial risk require review before activation. Reproduce with
`python -m pytest -q tests/v32/test_pocc_accounting.py`.

## 7. POCC-002c – response time

**Measurement.** `python tools/v32/pocc_deadline.py` creates a temporary
ticket-bound k18 plot and runs 20 trials. Each trial answers 16 fresh challenges.
The registry verifier must count at least four valid proofs. Local timing starts
at release of the random value and ends after verification. Opening the plot,
plot creation and network time are excluded. [Samples](../../../research/v32/sybil/deadline-k18.json)
with chiapos 2.0.12, uncompressed, alongside regression tests: 20/20 within 20 s,
maximum 240.71 ms, at least six valid proofs. No extrapolation to k32.

**Pending.** For an existing compressed ticket-bound test plot with a supported
decompressor run
`python tools/v32/pocc_deadline.py --compressed-k32 --plot "$PLOT" --ticket "$PUBLIC_TICKET" --index 0`.
Only use the public ticket key. Wrong size or level zero fails validation.
This cloud instance has no such plot or visible GPU.

**Design only.** Release an unpredictable challenge after the 4 s lead.
Probers must attest receipt of the same response before the 20 s window ends.
Every replica must still verify proofs. The already known epoch value is
insufficient. Activation needs verifiable common release without advance
knowledge, authenticated timing evidence and latency, outage and compression
tests. Local stopwatch readings must never decide consensus. The round deadline still applies.

## 8. POCC-002e – beacon selection

**Decision:** None of the reviewed interfaces is ready for activation. A seat must
have no second usable value through subset choice or abort. The same value must
remain recoverable on time when a seat fails. Raising the reveal minimum can move
the choice to the known fallback (`test_withholding_still_selects_a_second_seed`).

* **Delay.** [chiavdf](https://github.com/Chia-Network/chiavdf) documents CPU and
  ASIC evaluation. A VDF applied to two possible inputs still permits two outputs.
  It could impede selection if even the fastest hardware cannot evaluate either
  variant before the irreversible reveal cutoff. A credible timing bound and
  reviewed post-quantum security evidence are missing. Do not deploy.
* **Threshold.** The [NIST call](https://csrc.nist.gov/Projects/threshold-cryptography/tcall-1)
  lists Mithril, Quorus and TALUS as threshold ML-DSA previews. Listing establishes
  neither a library audit nor unique output across subsets. OpenSSL 3.5.7 and the
  cryptography 50.0.0 ML-DSA API here expose single-key signing. Signing one message
  32 times with the same key produced 32 distinct valid signatures. Hashing the
  signature therefore does not guarantee a unique seed. This tests the local
  provider only. The preview schemes were not run.
* **Preferred direction:** An independently audited post-quantum scheme with
  unique output, distributed key generation, verifiable shares and documented
  rekeying. Test output equality across qualifying subsets, unpredictability,
  withheld shares, restart and seat rotation.

`python tools/v32/pocc_beacon_check.py` replays the first two rows of the beacon
model in `sybil.json` (500 trials, 15.15% of units). One seed yielded 0.608 places
out of four and best of two yielded 0.956. This is the model baseline. No replacement
has been benchmarked. The bar remains in effect and the advantage remains open.

## 9. SYBIL-001 – strict bandwidth accounting and rotation

Select `v32-pocc-strict` at genesis only. Existing `v32-pocc` chains retain the
median. The strict profile applies §6 with zero tolerance. For k assigned
probers and m = floor(k/2) + 1, require m signed reports, pad omissions with
zeros and divide the sum of the smallest m by k, rounding down. An honest
majority measuring disjoint simultaneous unicast payloads bounds this sum
after extrapolation. Proportional allocation rounds down again. A dishonest
majority, overlapping measurements or remote helpers invalidate an inference
about the owner's link. No claim is made about continuous availability.

Three balanced reports of 7,500,000 bit/s yield 5,000,000 bit/s. At one bit/s
less each, a unit fails. With one omission the credit halves. At 28 × 1 Gbit/s
this gives at most 3,733 balanced units before overhead. The 9.9 Mbit/s case
in §3.5 earns zero units instead of three. Run
`python -m pytest tests/v32/test_pocc_protocol.py -k 'strict or asymmetric'`.

Both profiles retain the same election rule. In a four-seat model with six
honest unit weights and two adversarial units, one replacement per election
and one election of cooldown, two different admission cohorts held two seats
in 430 of 2,000 elections. One credential or two in one cohort never did.
The model uses fixed eligibility, deterministic seeds and no churn. This is
a counterexample to split neutrality, not a WAN frequency estimate. Reproduce
with `python -m pytest tests/v32/test_sybil_attacks.py -k 'rotation or vacancies'`.

Strict genesis requires `pocc_validity_epochs = 1`. For each candidate the
lottery uses the smaller qualified weight at cutoff and election. At either
time the last closed epoch bounds qualification, even with probation slack.
Summing across candidates therefore cannot exceed the measured units in
either window. A missed report can cost eligibility until the next epoch.
This rule leaves existing mandates untouched. It does not measure activity
between windows or establish ownership.

## 10. Why filling all vacancies conflicts with split neutrality

Consider two vacant seats and two eligible credentials of weight 2 and 1 in
different cohorts. Filling both seats with distinct credentials awards exactly
one to each. Now split the first weight across two cohorts, leaving three
eligible unit weights in three cohorts. Under symmetry each has expected seat
count 2/3 because the total is two. The first owner now expects 4/3 seats.
Even without symmetry, some pair must expect at least 4/3 by averaging over
all three pairs. No choice of lottery seed fixes this for every possible
ownership partition. See `test_full_occupancy_and_one_seat_per_credential_preclude_split_neutrality`.

A solution must relax an assumption. Grouping by verified common control
requires an external trust assumption. Allowing repeated winners changes
the independent signing and fault model. Leaving seats vacant risks losing
quorum. None of these changes is authorized by measuring bandwidth alone.

## 11. Payload per qualified unit in the strict default profile

For 177 qualifying epochs of 180, the minimum observed payload is
177 × 20 s × 5 Mbit/s ÷ 8 = 2.2125 GB per unit, conditional on §9.
An honest balanced run including four seconds of lead-in each epoch uses
180 × 24 s × 7.5 Mbit/s ÷ 8 = 4.05 GB per unit before overhead. The
nominal epoch is one day. Reproduce with `test_strict_default_payload_budget`.
These are decimal traffic volumes. Neither a positive marginal cash cost nor
exclusive control of a physical connection follows. A flat-rate subscription
can make marginal traffic free. Independent WAN measurements must establish
how much headroom and retry traffic are needed.

### Cost of missing reports

With k assigned seats, majority m and s missing reports, only m − s
balanced streams contribute to the strict lower bound. If every seat
receives its stream before deciding whether to report, the sender needs
k × ⌈5,000,000 / (m − s)⌉ bit/s. Below a reporting majority no rate suffices.

| Seats | Missing reports | Sender Mbit/s | GB over 180 × 24 s |
|---:|---:|---:|---:|
| 3 | 0 | 7.5 | 4.05 |
| 3 | 1 | 15 | 8.1 |
| 15 | 0 | 9.375 | 5.0625 |
| 15 | 7 | 75 | 40.5 |

These figures assume the same number of missing reports each epoch,
equal unicast streams and no packet overhead. See
`test_strict_balanced_sender_cost` and `test_strict_window_with_silent_receivers`.

## 12. SYBIL-001a – fixed unit rotation (lab only)

The experiment relaxes §10 by assigning seats to distinct capacity units.
It permits multiple seats under common control. Freeze an ordered permutation
of at least 42 distinct units in rows of seven. A configuration consists of
four consecutive cyclic rows, one column per region. Advance by one row per
election. A departing unit stays out for at least the following election.
For any owner set U, its seats are exactly the positions occupied by U in
the four rows. Partitioning U among keys changes no position. This result
requires the same units, order and control throughout. Reissuing unit IDs,
moving capacity or choosing the order after learning the seed falls outside
the argument. The protocol does not provide such a frozen roster.

Run `PYTHONPATH=src python tools/v32/audit_unit_rotation.py roster.json --max-colluding 2`
on synthetic data. Supply a JSON array of string pairs in permutation order,
one pair per unit, e.g. `["unit-01","domain-A"]`. Group common control using
independent evidence. Unknown affiliations must include possible ties to known
operators in the threat model. Without that evidence the result is conditional.
Each election's largest possible coalition of up to two domains is obtained
by summing the two largest counts. The command checks a full cycle and prints
the first worst election (zero-based). Exit 0 means at most seven seats,
1 exceeds the budget, 2 means invalid input. Missing units relative to an
external inventory cannot be detected from this file alone.

With at most seven faulty seats out of 28, AQ7 accepts the remaining seats,
two quorums overlap by at least ten, and any 15 distinct assigned probers
include at least eight honest seats. These are static bounds. Include all
other failures in the budget. The default three probers do not provide this
guarantee. Even with 15, withholding can suppress qualification. No node
activates this model or infers ownership from credentials.

### Exact risk before drawing the roster

Fix A controlled units among M before one uniform permutation. Each window
samples 28 without replacement. For b controlled seats the probability is
C(A,b) C(M−A,28−b) / C(M,28). Conditional on b, every b-subset is equally
likely. The function `risk` in [unit_rotation.py](../../../src/omunta/v32/unit_rotation.py)
weights each regional vector by the product of its seven binomial counts
and tests the remaining signers with the registry AQ7 predicate. The event
b ≥ 8 covers every static block and every possible dishonest majority of
15. It need not cause either. Ten seats is a necessary overlap count for
conflicting certificates, not proof of a conflict.

| A of 700 | Static block per election | At least eight per election | Cycle upper bound for at least eight |
|---:|---:|---:|---:|
| 14 | 3.256e−9 | 5.811e−9 | 5.811e−7 |
| 35 | 1.525e−5 | 2.614e−5 | 0.002615 |
| 70 | 0.002543 | 0.004057 | 0.405745 |
| 105 | 0.030486 | 0.045083 | 1 |

The union bound counts min(elections, M/7) distinct windows, capped at one.
For illustrative budgets 1%, 0.1%, 0.01%, 0.001%, the largest A meeting
that bound is 41, 31, 23, 18 respectively. The tail increases monotonically
by relabelling one additional unit as controlled. Verify both sides with
`python -m pytest tests/v32/test_unit_rotation.py`. These budgets are examples.
At 35 units, redrawing each of 157,788 elections instead gives a vacuous
union bound of one. A predictable cycle also allows targeted disruption.
Adaptive corruption, membership changes and seed choice invalidate the
fixed-roster probability argument. No estimate here applies to live PoCC.

## 13. Conditional audit of a strict registry snapshot

Call `omunta.audit.sybil.audit_control(registry, config_digest, control_by_key, max_colluding)`
on a trusted registry. Supply the digest recorded when control was checked
and a mapping of every eligible public key to its externally verified control
domain. Reject incomplete evidence before calling. The function checks coverage
and configuration freshness. It cannot authenticate labels or detect a sale
of control. It returns separate sufficient conditions for static availability,
honest quorum intersection and an honest majority in every possible assigned
probe set. A false result means the bound is insufficient. Recheck after each
change. The function does not enforce admission or predict future elections.
See `tests/v32/test_sybil_audit.py`.

## 14. Docker TCP measurements and registry replay

Run from the checkout with Docker and the test and v31-lab extras installed.

```sh
python tools/v32/docker_probe.py > /tmp/omunta-rates.json &&
OMUNTA_DOCKER_RATES=/tmp/omunta-rates.json python -m pytest -q tests/v32/test_docker_probe.py
```

Without the variable the test uses [recorded rates](../../../research/v32/sybil/docker-rates.json).
One sender and three receivers share an internal Docker bridge and host
monotonic clock. Each receiver checks nonce-derived content and counts TCP
payload for 20 seconds after four seconds of lead-in. The sender schedules
writes with offsets of 10/60/150 ms and 0–8 ms jitter. These are application
delays. Four split identities have fixed shares totalling just under 10 Mbit/s.
No packet loss, kernel bottleneck or independent WAN paths are emulated.

The host replays rates as tripled per-receiver reports with lab signatures
and k18 proofs in two registries. The receivers do not sign for live seats.
At 8.4 Mbit/s both grant one epoch unit. At 3.3 Mbit/s on two streams, after
a six-second pause, or after one sender stops a stream early, only the original
profile grants one. Both grant zero to each split identity. The strict profile
can reject a legitimate degraded path. This tests one epoch before probation.

## 15. Strict window planning (POCC-002b)

`omunta.v32.pocc_accounting.strict_window_plan` accepts strict genesis
parameters, usable payload bit/s by eligible seat, and a mapping of group
to (requested units, assigned seats). For k actual seats, m = floor(k/2)+1,
u units and T seconds, each balanced stream must deliver at least
ceil(T × ceil(u × B0 / m) / 8) bytes. Each seat reports k times its own
floored bit rate. The smallest majority thus covers the claim. Sum the
bytes across groups at each receiver before checking its window budget.

With B0 = 5 Mbit/s, 20 s and 28 receivers at 1 Gbit/s, three probers
require 6,250,000 bytes per unit each. This gives 400 shares per receiver,
at most floor(28 × 400 / 3) = 3,733 units. With 15 probers, each needs
1,562,500 bytes, allowing 1,600 shares, at most 2,986 units. If every
group draws the same seats, only 400 or 1,600 respectively fit. This
assumes equal streams, complete reports and no overhead. It is a planning
bound, not an admission limit or measured WAN throughput. Reproduce with
`python -m pytest tests/v32/test_pocc_accounting.py`.

## 16. POCC-002e – recovery after a certified cutoff

**Research result only.** The current PoCC profiles still use commit and
reveal. The [experiment](../../../src/omunta/v32/beacon_lab.py) evaluates
a different way of storing contributions. It uses replication, so one
custodian knows an entire contribution. It does not implement a threshold
signature, distributed key generation or an independent cryptographic audit.

### Protocol and assumptions

Fix 28 distinct public keys in certified region-major order, a chain, target
epoch and previous output. Assume at most seven faulty seats in total from
distribution through recovery, authenticated confidential channels, durable
storage, honest independent randomness, one final cutoff and timely delivery
after it. Honest seats sign at most one cutoff per context, persist this
decision across restarts and release nothing before certification. These
are hypotheses. The experiment simulates storage and transport in memory.

1. Pair consecutive seats. Each of the 1,001 four-pair subsets has eight
   custodians. Its first seat privately distributes a fresh independent
   32-byte value to the group. Never reuse values between groups or epochs.
2. Each seat signs one ML-DSA-65 row of domain-separated commitments to
   the values it has checked and stored. The context binds the full roster.
   A group enters the sorted frozen list only with eight identical digests.
   Validate rows before inclusion. Withdrawals cannot change the final list.
3. Before releasing anything, call `certified_freeze`. It checks the rows,
   AQ7 signatures on the list digest, and whether seven seats could see
   every included contribution. Reject if so. The lower-level `freeze`
   constructs a candidate only. A matching quorum alone is insufficient.
4. Any holder can publish an opening. Use `recover` only with the certified
   list. Ignore invalid and duplicate openings. Hash the entire ordered
   list of group IDs and values with its context. No timeout, alternative
   seed, different subset, signature bytes or parent head enters this hash.
   A missing value yields no result. Never restart the lottery on failure.

### Conditional security arguments

* **Cutoff uniqueness.** AQ7 needs at least 19 signatures. Two accepted
  sets overlap in at least 19 + 19 − 28 = 10 seats. With seven faulty,
  at least three honest signers would have to sign twice. This contradicts
  the signing rule given unforgeability and collision resistance.
* **Binding after cutoff.** Two different complete input lists for the
  same certified commitments require different valid openings for at least
  one digest. Under SHA3-256 binding this is infeasible. Ordering and
  duplicate delivery have no influence. Withholding can yield no second
  value, even if an attacker learns the intended result.
* **Recovery.** Every included group has eight distinct storage receipts.
  At least one belongs to an honest holder, even when seven go silent.
  Delivery from those holders completes every group. Eight unavailable
  members of one group can halt recovery. This argument starts after cutoff.
* **Hidden contribution.** Seven compromised seats touch at most seven
  pairs. Even after losing all groups incident to three other pairs, four
  untouched pairs remain. Their group is honest. For arbitrary omissions,
  the public coverage check enumerates possible coalitions, taking one
  representative per pair because pair members have identical memberships.
  An accepted list therefore contains an honest-only group. Assuming a
  fresh secret, private delivery and the random-oracle model for the
  separate commitment and output domains, the hidden input must be guessed
  to evaluate the output early. This is a conditional argument, not a
  machine proof of post-quantum unpredictability or uniformity.
* **Before cutoff.** Four missing rows in distinct pairs leave ten pairs.
  Seven seats in seven surviving pairs hit every remaining four-pair
  group. The conservative gate then refuses release. Even fewer network
  faults can break timing assumptions. Do not equate seven post-cutoff
  failures with seven tolerated failures throughout the protocol.

The first 136-group experiment failed the public coverage check with just
seat 0 absent. Version 2 trades more payload for the stronger early bound.
The [tests](../../../tests/v32/test_beacon_lab.py) enumerate 1,184,040
seven-seat fault sets, check all 1,001 ten-pair exclusions, use Z3 for
coverage and quorum intersection, and exercise signed cutoffs, equivocation,
reordering, stale context, outages and refusal of partial results.

### Paired experiment

Run `python -m pytest -q tests/v32/test_beacon_lab.py tests/v32/test_pocc_beacon.py`
and `PYTHONPATH=src python tools/v32/pocc_recovery_check.py` with the research
and test extras. [Results](../../../research/v32/sybil/beacon-recovery.json)
use the sybil.json population (15.15% controlled units). With 500 trials,
the reference scores 0.608 seats out of four with one seed and 0.956 with
the best of two. Version 2 scores 0.576 with all holders and 0.576 after
seven go silent. All 500 paired outputs match exactly. The new seed stream
differs from the reference. Only the within-pair comparison isolates the
effect of withholding. The largest encoded receipt set was 769,287 bytes,
excluding private distribution, cutoff votes, openings and transport.

The benchmark uses public synthetic secrets, full signed rows and simulated
surviving stores. It tests recovery after a fixed cutoff. Separate tests
exercise the AQ7 release gate. It cannot measure secrecy. Before activation,
independently review the construction, implement confidential delivery,
durable signing and custody, reliable cutoff agreement, restart and
reconfiguration. Address early refusal and test under real network faults.
Never derive the final lottery seed from a leader-controlled parent.

## 17. POCC-002g – seven early omissions

Version 3 is a separate 28-seat model. Split the seats into two halves of
14. In each half schedule every pair exactly once in 13 simultaneous
round-robin matchings. In each matching take all 1,001 choices of four
pairs. Each group uses a fresh independent 32-byte secret shared privately
among its eight members, even when membership repeats. A single AQ7 vote
binds all 13 ordered lists with separate matching contexts.

**Coverage proof.** Remove up to seven faulty seats and any hypothetical
seven observers. Choose 14 of the remaining seats. If the first half
contains a of them, they induce C(a,2) + C(14−a,2) ≥ 42 edges within the
halves. At most three edges per matching would give at most 39. Hence one
matching contains four intact pairs outside both sets. Their contribution
is included if all honest-only groups deliver their receipts on time and
the agreed list includes them. Each matching alone retains at least seven
pairs after seven omissions. The observer set is a universal check on
coverage, not a second fault budget. The verifier checks the actual lists
against all 1,184,040 seven-seat coalitions before release.

**Uniqueness and recovery.** For a fixed roster two certificates of at
least 19 voters overlap in at least 10 seats. With at most seven static
faults at least three honest voters would have to sign twice. The lab
voter persists one digest per chain, epoch and key before signing. It
requires a single intact local journal per key and a pinned roster and
predecessor. Every included group has eight matching receipts, so at
least one honest holder can supply the opening. Under binding commitments,
authentic signatures and collision resistance, ordering all openings gives
one output. Missing data stalls recovery. A split vote can stall agreement
before certification. The journal cannot prevent rollback or key cloning.

**Evidence.** Run `python -m pytest -qs tests/v32/test_beacon_pairs.py`.
An independent bitset check covers all 40,116,600 fourteen-seat subsets
using half symmetry. Signed tests exercise recovery, voting after reopening
SQLite and a rejection despite AQ7 quorum when seats 6 through 13 are
absent. Seats 17 through 22 and 27 then intersect every included group.
Encoded receipts total 10,000,731 bytes at full capacity (largest list
769,287) and 5,617,016 with seven early omissions in the fixture (largest
469,894). Each list fits the wire limit separately. Totals exclude votes,
secret distribution, openings and transport. The 500 trials in §16 apply
only to version 2.

This assumes confidential delivery, independent honest randomness,
hiding commitments, durable custody and eventual delivery of honest
openings. The tests do not establish network liveness, secrecy, operator
independence or security against adaptive faults. Both active profiles
retain the withholding choice described in §16.

## 18. SYBIL-001 – Economic limit

**The protocol guarantees no positive minimum cash outlay per identity.**
Creating an extra key alone earns no capacity. For a qualified unit in
the strict default profile, §§9–11 give a conditional resource floor.
With honest majorities measuring simultaneous disjoint streams, 177 of
180 epochs must each support at least 5,000,000 bit/s for 20 seconds.
That is at least 2,212,500,000 payload bytes. The latest epoch must also
qualify. This volume covers one rolling window. Adjacent windows overlap,
so adding their totals would count traffic twice.

Consider two operators producing the same signed evidence. One rents
capacity by the byte. The other already has idle storage, processing,
power and connectivity under a fixed contract with spare allowance.
Within that allowance the second operator's bill stays constant when
one more unit qualifies. Both can consume real resources and face different
opportunity costs. The registry observes neither contract. No positive
cash floor follows even if every measurement is accurate.

Keys, tickets, IP addresses and regions cannot establish independent people.
Holding a 28-seat configuration fixed, one operator can control one seat
under separate ownership or all 28 under common ownership. The configuration
digest is identical. The conclusions about availability, quorum overlap and
probe majorities all change. The audit requires external control evidence.

Run `python -m pytest -q tests/v32/test_sybil_audit.py` for the two
control scenarios and the qualification boundaries. Public deployment still
requires a seat policy, independent review and WAN evidence. Neither profile
guarantees split neutrality across cohorts (§10).

## 19. SYBIL-002 – Seat policy for a verified roster

For an isolated 28-seat committee choose **one concurrent seat per verified
control group**. Capacity determines eligibility. Extra units confer no
additional turns. This deliberately sacrifices proportional selection and
unconditional occupancy (§10). The rule depends on an external authority or
review process capable of detecting common control. It cannot provide open,
permissionless Sybil resistance.

Freeze the complete independently reviewed group list and its order before
the first term. Specify one qualified unit and one signing key per group.
Never infer groups from self-declarations, addresses, tickets or keys. Reject
unresolved ownership. Publish and authenticate the order independently of
candidate submissions. The planner checks consistency only. A SHA-256 digest
binds the queue but cannot certify ownership or prevent a biased initial order.

For N ≥ 42 groups, row r takes positions (7r + j) modulo N for regions
j = 0…6. Term t uses rows t through t + 3, in permanent slots r modulo 4.
The 28 consecutive positions are distinct. Exactly seven change at each
transition. A departing row cannot return in the next incoming row either:
six rows span 42 distinct positions. The period is 4N / gcd(N, 28) since
both the queue offset and slot index must reset. Each group enters equally
often and stays four terms, including across wraparound.

Use synthetic data only. Both inputs are JSON arrays of triples containing
the group, unit and public signing key identifiers as strings. The first
input fixes order. The second lists the rechecked eligible nominees for that
term. Each identifier must be unique in its column. Example from the repo root:

```sh
python -c 'import json; print(json.dumps([[f"d{i}", f"u{i}", f"k{i}"] for i in range(43)]))' > frozen.json
PYTHONPATH=src python tools/v32/plan_control_rotation.py frozen.json frozen.json --election 0 --probers 15 --faults 7 > term0.json
PYTHONPATH=src python tools/v32/plan_control_rotation.py frozen.json frozen.json --election 1 --previous term0.json --probers 15 --faults 7 > term1.json
```

The example assumes unchanged eligibility. Supply a trusted predecessor and
the actual number of distinct assigned probers. Count collusion and all other
failures together. With 15 probers the static limit is seven, with three it
is one. This is a declared bound, not an observation. A missing nominee or
mismatched predecessor stops planning. Never silently substitute a standby,
start a fresh cycle or extend expired mandates. Recovery, changing membership,
independent verification and a certified handover remain prerequisites for
deployment. The tool neither signs nor submits a configuration.

## 20. SYBIL-002 – Unknown ownership in consensus

Use [the global unit election](../PROTOCOL.en.md) for unknown ownership.
Section 19 is an offline comparison and supplies no inputs to consensus.
The new genesis profile `v32-pocc-units` removes the admission-cohort cap
from the election. Each eligible single-plot ticket has its own credential
and signing key. An operator can win several seats through several qualified
units. The rule does not fill vacancies with unqualified candidates.

Fix the chain, seed, election, offered seats and eligible plot IDs. Relabel
the operators behind the IDs in any way. The ordered winning IDs are
identical because the comparison never reads those labels. Under a uniform
ranking of N eligible units, an unknown coalition with A units wins an
expected kA/N of k newly awarded seats by linearity of expectation.
With eight units competing for seven seats, every pair wins at least one
seat and can win both. Their expected combined count is 1.75 under that
model. This is a property of new awards, not the composition of all 28
seats over time.

This argument does not cover changing which plots qualify, manufacturing
credits, selectively participating, or influencing the beacon. Admission
still limits entries per region. The previous cohort limit on concentrated
entry no longer applies. A single operator holding all qualifying resources
could eventually control the entire committee. The static AQ7 and probe
bounds are conditional on faulty **seats**. Treat common control as unknown
in risk scenarios. Neither the offline ownership audit nor a claimed number
of independent operators is a prerequisite for these elections.
