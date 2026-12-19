# Proof of Continuous Capacity (PoCC)

*English version of [POCC.md](POCC.md). If the two differ, the German file is the reference.*

**Status:** isolated research profile `v32-pocc-lab` (`src/omunta/v32/pocc.py`).
Not a genesis profile; no node can activate it.

## Idea

A candidacy for a guardian seat requires **simultaneously committed storage and upload
capacity**, proven continuously over a probation period. There is no OMT deposit and no vote
weight. Each qualified unit is one lottery ticket; a seat drawn from it is an equal seat.

## Parameters (all configurable, `PoCCParams`)

| Parameter | Default |
|---|---|
| S0 (storage per unit) | 64 GiB |
| B0 (upload per unit) | 5 Mbit/s |
| Availability | 98 % (980 ‰) over the probation window |
| Probation | 180 epochs |
| Validity of a proof | 2 epochs |
| Minimum plot size | k ≥ 32 (v0.31 floor) |
| Challenges per epoch | 16, at least 4 proofs per plot |
| Bandwidth probe | simultaneous per uplink group: 4 s lead, 20 s measurement window, 15 MB per unit |
| Probe tolerance | 30 ‰ on the group sum (over-claim at most 3.1 %) |
| OMT deposit | none |

## Capacity

C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋). Non-amplification (Theorem P1 in
[MATHEMATICAL_PROOFS](MATHEMATICAL_PROOFS.en.md)): splitting across several keys never yields
more units.

## What counts

* **Storage S**: only chiapos proof-of-space plots whose plot ID is bound to the participant's
  ticket key (v0.31 Space Tickets). Each plot ID counts exactly once per epoch (global index).
  Plots below k = 32 do not count.
* **Plot binding in the registry (POCC-001, 2026-12-18):** if a participant registers its
  ticket key (`Registry.register(pid, region, ticket_pub)`), a storage record counts only if it
  carries the plot index and the plot ID is exactly `space_tickets.plot_id(ticket_pub, index)`.
  A foreign or invented plot-ID record does not count and establishes **no** ownership.
  Previously "first to report owns it" applied. Had the upstream proof check let a foreign
  record through, a participant could have blocked another participant's plot permanently
  (`test_registered_ticket_key_binds_plot_ids_and_prevents_squatting`). Participants without a
  registered key keep the old behaviour.
* **Bandwidth B**: only upload measured in a *simultaneous* probe window. All participants that
  declare the same uplink group are probed in the same window. The measured sum is shared
  pro rata, so one connection cannot be presented several times in sequence. At most one probe
  counts per participant and epoch.
* **Vault storage does not count.** Storage proofs about self-supplied data are cheap to produce
  (self-dealing, [docs/v31/SYBIL_UND_SPEICHER](../../v31/SYBIL_UND_SPEICHER.en.md)) and are
  therefore no Sybil resource. Vault and service work are recorded but not counted
  (`test_vault_storage_and_service_are_recorded_but_not_counted`).

## Finding: 64 GiB is incompatible with real proof of space

Following the v0.31 model, an uncompressed k = 32 plot is 0.762 · 32 · 2^32 bytes ≈ 97.5 GiB.
Not a single admissible plot fits into S0 = 64 GiB (`compatibility()`: `compatible = False`,
`test_64_gib_is_incompatible_with_the_k32_floor`). The options are:

1. S0 ≥ 97.5 GiB (one k = 32 unit) or a multiple of it,
2. allow smaller k. This is a security decision, because small plots can be regenerated faster
   and weaken the evidence of continuous storage,
3. another storage proof (PoRep/PoSt with slow encoding).

This decision has **not** been made. The defaults are deliberately left unchanged so that the
contradiction stays visible.

## Bandwidth probe measured (POCC-001, 2026-12-18)

Tool [tools/v32/pocc_probe.py](../../../tools/v32/pocc_probe.py), data
[research/v32/pocc_probe.json](../../../research/v32/pocc_probe.json), tests
[tests/v32/test_pocc_probe.py](../../../tests/v32/test_pocc_probe.py). Label: **measured over
real TCP on loopback, uplink emulated** (one shared token bucket for all provers of a process,
30 Mbit/s). The verifier sends a fresh nonce to all provers at the same time. A response counts
only if all bytes arrive within the window and equal SHAKE-256(domain | nonce | prover), so
precomputation is impossible.

| Probe | Provers | passed simultaneously | passed sequentially | Bound `⌊U·T/(8·Bytes)⌋` |
|---|---:|---:|---:|---:|
| 1.75 MiB in 5 s (v0.30/v0.31) | 9 | 9 | – | 10 |
| | 10 | 6 | – | 10 |
| | 11 | 0 | – | 10 |
| | 14 | 0 | 14 | 10 |
| 3.125 MB in 5 s (B0 = 5 Mbit/s) | 5 | 5 | – | 6 |
| | 6 | 1 | – | 6 |
| | 7 | 0 | – | 6 |
| | 10 | 0 | 10 | 6 |

Findings:

1. **Simultaneity carries the bound.** Sequentially, all 14 or 10 provers behind one uplink pass.
   Simultaneously, never more than `⌊U·T/(8·Bytes)⌋` pass. With fair sharing of the uplink, all
   of them fail under overload.
2. **Exactly at the bound, honest provers fail.** With 10 of 10 possible probes only 6 pass, with
   6 of 6 only 1. A single prover needs 0.51 s instead of the computed 0.49 s (nonce latency,
   connection setup, bucket granularity). A tolerance is needed, for example window × 1.1 or
   90 % of the bytes. This is a parameter decision and remains open.
3. **The v0.31 probe does not prove B0.** 1.75 MiB in 5 s is 2.94 Mbit/s, less than
   B0 = 5 Mbit/s. For B0 a 5 s window needs 3.125 MB, the 20 s window from `PoCCParams` 12.5 MB
   per unit and epoch. `per_ticket_overhead_limit` from v0.31 therefore holds only for
   2.94 Mbit/s per ticket.
4. **Cost of the probe:** with a daily epoch and `probe_seconds = 20`, each unit uploads 12.5 MB
   per day, about 375 MB per month. Verification (generating and comparing the expected value)
   took 18 ms per 3.125 MB locally, about 0.07 s CPU per 12.5 MB probe. A verifier with
   1 Gbit/s download can check at most 200 units simultaneously in a 20 s window, i.e. 864,000
   unit probes per day. The verifier's download therefore bounds the size of an uplink group
   that has to be probed in one window.

Still open: the measurement only shows the mechanics on one machine. Honest verifiers remain an
**assumption**. A prover can answer with helpers on other connections (outsourcing the upload
work). The probe measures the path to the verifier, not the participant's connection.

## Chosen probe: lead time and measurement window (POCC-001, 2026-12-18)

Owner's instruction: find and use the best tolerance and probe size. Two procedures were
compared under the same emulation (loopback, RTT 20–600 ms, TCP slow start with an initial
window of 10 segments, uplink exactly n · B0, n = 1 and 4). Tools
[pocc_probe_tolerance.py](../../../tools/v32/pocc_probe_tolerance.py) and
[pocc_probe_window.py](../../../tools/v32/pocc_probe_window.py), data
[pocc_probe_tolerance.json](../../../research/v32/pocc_probe_tolerance.json) and
[pocc_probe_window.json](../../../research/v32/pocc_probe_window.json).

**Procedure 1, deadline from nonce (previous):** all bytes must arrive by T + g. The measured
overhead until the last byte is at worst 3.1 s (T = 10 s), 3.4 s (20 s) and 3.6 s (30 s), mainly
due to slow start at high RTT. A deadline that lets every honest prover pass allows a weaker
uplink an **over-claim of g/T: 31 %, 17 % and 12 %**.

**Procedure 2, lead time and measurement window (chosen):** the verifier counts only bytes that
**arrive** in the window [t0 + 4 s, t0 + 24 s]. Credited are 8 · bytes / 20 s. The lead time
absorbs RTT and slow start. The arrival rate is limited by the bottleneck uplink, so the lead
time yields no over-claim.

| Scenario | Result |
|---|---|
| one prover, RTT 20–600 ms | 99.1–99.2 % of B0 credited, independent of RTT |
| four provers behind 4 · B0 | group sum 97.9 % of the uplink; individual flows 88–107 % (uneven sharing) |
| eight identities behind 4 · B0 (Sybil) | 44–54 % of B0 each, sum 97.8 % of the uplink: no unit |
| four identities alternating on 2 · B0 | 21–58 % of B0 each: no unit |
| largest sum of all credits / uplink | 0.992 |

**Chosen parameters (`PoCCParams`, lab profile `v32-pocc-lab` only):** `probe_lead_seconds = 4`,
`probe_seconds = 20`, `probe_tolerance_permille = 30`, probe size `probe_bytes = B0 · 24 s / 8 =
15 MB` per unit and epoch (450 MB per month).

* **Tolerance per group instead of per member:** flows behind one uplink share it unevenly.
  Single honest flows were at 88 %, the group sum never below 97.9 %. The registry therefore
  compares the sum of the claims with `total · 1000 / (1000 − 30)` and shares pro rata if it is
  exceeded.
* **30 ‰:** the largest measured shortfall of an honest group is 2.1 %. 30 ‰ leaves about one
  percentage point of margin and limits the over-claim to 1000/970 − 1 = **3.1 %** instead of
  17 % for procedure 1 with the same window.
* **4 s lead time:** the largest measured delay until full throughput (RTT 600 ms) was 3.6 s.
* **20 s window:** kept. A longer window does not reduce over-claiming in the chosen procedure
  but costs linearly more traffic and verifier time. A shorter one increases the relative edge
  error of a chunk.

Limits: measured only on loopback with emulated RTT and emulated slow start. Loss, bufferbloat
and real congestion control (CUBIC, BBR) are not modelled. A WAN measurement is required before
any use (PERF-001c). Honest verifiers remain an assumption.

## What is proven, measured, modelled and assumed

| Statement | Label |
|---|---|
| No amplification by splitting | PROVEN |
| A plot counts only once, for one owner | tested |
| A simultaneous probe does not multiply an uplink | tested, measured over TCP (emulated uplink) |
| Plot size k = 32 ≈ 97.5 GiB | MODELLED (v0.31 formula) |
| Honest verifiers of the bandwidth probe | **ASSUMED** |
| Qualification probability of an honest participant | MODELLED (`honest_qualification_probability`) |
| Two units belong to two people | **not** claimed |

Bandwidth is a measurement by assigned verifiers, not a cryptographic proof. A trustless
bandwidth proof is an open research problem.

## Tests

`tests/v32/test_pocc.py` (12 tests, Hypothesis and real chiapos plots). Without chiapos only the
plot test is skipped, no longer the whole module: capacity formula, 64 GiB finding,
non-amplification, exclusive plot binding, shared uplink, vault not counted, k below the floor,
probation, availability and expiry, controller measurement from the PoCC registry, real plots
bound to tickets, plot binding to the registered ticket key, model of the qualification
probability.

## In the protocol path (POCC-002)

Since 2026-12-18 the lab profile is carried into the registry state as the genesis-bound profile `v32-pocc`:
every replica verifies the plots, the beacon-assigned seat attests bandwidth, units with a household cap,
weighted guardian lottery. Rules in [PROTOCOL.en.md](../PROTOCOL.en.md#pocc-002--v32-pocc), attack
simulations and limits in [SYBIL_RESISTANCE.en.md](SYBIL_RESISTANCE.en.md).
