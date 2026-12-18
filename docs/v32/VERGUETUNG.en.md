# Full-node compensation: roles, qualification, limits (PAY-001)

*English version of [VERGUETUNG.md](VERGUETUNG.md). If the two differ, the German file is the reference.*

State: 2026-12-17, branch `dev-todo`, code state `c8bac69`. Working state: [TODO.md](../../TODO.md), PAY-001a–f.

## 1. Roles and what creates a claim (PAY-001a)

| Role | State in the code | A claim arises from | Source |
|---|---|---|---|
| Ordinary full node | no account in the ledger or not registered | **nothing**; syncing and relaying are not paid | – |
| Registered service provider, waiting | `service-pending`, in `service_pool.queue` | nothing; the entry expires after at most `10·election_interval` = 200 rounds | `ocgp/service.py` `_register`, `on_round` |
| Active service provider | `full-reward`, in `service_pool.active` | an assigned custody task delivered **and** confirmed by a double quorum of the guardians; share of the fixed full-node budget of the round | `core/registry.py` `_round` (d), `core/rewards.py` `delivery` |
| Guardian | account with a seat (`seat`) and status `member`/active | participation in the round (`participants`); seat share of the guardian budget, reduced for a transitional mandate; fees and recycling only for active holders | `core/registry.py` `_round` (d), (e) |
| Applicant for a guardian seat | application with a `service` reference | nothing; only admission if the linked service account is qualified | `ocgp/state.py` `service_record_ok` |

**Dual roles:** a service account must be seatless (`seat is None`), and one service account can back only
one application. The same person can, however, run both roles with different keys; this cannot be
prevented and is no Sybil resistance (SYBIL-001). **Paying twice for the same work** is excluded in the
code: deliveries in a round must be unique and sorted (`earned == sorted(set(earned))`), every assigned
account receives at most one share, and unearned shares stay `unissued` (neither burned nor redistributed
to guardians).

**Missing assignment ≠ refusal:** `misses` only counts rounds in which the account was assigned and did
not deliver (`on_round`: loop over `assigned`). An account that was never assigned has
`assigned = delivered = 0`; the 95 % rate is met, the minimum of 100 deliveries is not.


A test runs a guardian and a separate service account that both pay
out to the same wallet address. The guardian earns its seat share and
the service account earns one share for a certified fragment. The
registry rejects a duplicate receipt and a repeated claim. The other
assigned service account earns zero atoms without delivery.

[Dual-role regression](../../tests/v32/test_pool_rotation.py)

## 2. Is the qualification reachable? (PAY-001c)

Tool [tools/v32/pay_qualification.py](../../tools/v32/pay_qualification.py), result
[research/v32/pay_qualification.json](../../research/v32/pay_qualification.json), cross-checked against the
real assignment function in `tests/v32/test_pay_qualification.py`.

Assignment is exact round robin: each round a window of `W = min(full_task_limit, P)` consecutive members of
the sorted pool. Every member is assigned exactly `W/g` times in every period of `P/g` rounds
(`g = gcd(P, W)`). So the worst-placed member needs between `(k−1)·P/g + 1` and `k·P/g` rounds for 100
deliveries, with `k = ⌈100·g/W⌉`.

| Pool P | W = 4: days to 100 deliveries (upper bound) | within 180 days? | W = 8: days | within 180 days? | longest gap between two tasks (W = 4) |
|---:|---:|---|---:|---|---:|
| 100 | 8.7 | yes | 4.3 | yes | 2.1 h |
| 1,000 | 86.8 | yes | 43.4 | yes | 20.8 h |
| 1,024 (default maximum) | 88.9 | yes | 44.4 | yes | 21.3 h |
| 2,073 | 179.9 | yes | 93.6 | yes | 43.3 h |
| 4,096 | 355.6 | no | 177.8 | yes | 85.3 h |
| 10,000 | 868.1 | no | 434.0 | no | 8.7 days |
| 65,536 (configurable maximum) | 5,688.9 | no | 2,844.4 | no | 56.9 days |
| 100,000 | 8,680.6 | no | 4,340.3 | no | 86.8 days |
| 1,000,000 | 86,805.6 | no | 43,402.8 | no | 2.4 years |

In 51,840 rounds there are only 207,360 (W = 4) or 414,720 (W = 8) assignments in total. The qualification is
therefore **only reachable within 180 days up to 2,073 (W = 4) or 4,147 (W = 8) active members**. The
configurable maximum of 65,536 is incompatible with the qualification values.

## 3. Finding: with a full pool new participants never get their turn

Active members only leave the pool by exiting or by missing 8 consecutive *assigned* tasks. If the pool is
full with 1,024 reliable members, nobody is admitted from the queue; every entry expires after at most 200
rounds (≈ 16.7 h), and the queue holds only 256 entries. A newcomer's wait is then **unbounded**. This is a
fairness gap towards later participants, not a bug of the implementation relative to its specification. The
mechanism is tested in `tests/v24/test_service_pool.py`; the case "pool full, no turnover" is now documented
here analytically.

## 4. Requirements for the new service scheduling (input for PAY-001d)

1. **No additional emission and no invented tasks:** the full-node budget per round stays fixed; more
   participants share the same amount of real work. It follows necessarily that with P active members and
   W tasks per round a member receives on average `W/P` tasks per round. Regular work for everyone with a
   large P is only possible through **more real work** (additional custody, retrieval or vault tasks) or
   through **bundling**, not through redistribution.
2. **Fair rotation instead of fixed occupancy:** keep the pool bounded, but put members back into the queue
   after a fixed number of fulfilled tasks (rotation), so that a newcomer's wait is bounded by
   `⌈(queue + P)/admission rate⌉`.
3. **Couple qualification to pool size or base it on assignments instead of rounds:** e.g. 100 deliveries at
   ≥ 95 % without a time reference, or derive the number of rounds from `100·P/W`. This is a consensus change
   and only allowed in a new genesis-bound profile.
4. **Batch settlement:** confirmation of several deliveries in one receipt (SCALE-001e, variant B/D),
   atom-exact distribution with the existing `shares`/`remainder_offset` mechanism.

Task-based scheduling is implemented in the following research prototype.

## 5. Prototype of rotating service scheduling (PAY-001d) and scaling (PAY-001f)

Module [src/omunta/research/service_rotation.py](../../src/omunta/research/service_rotation.py) (research,
**not** in consensus, no profile), tests [tests/v32/test_service_rotation.py](../../tests/v32/test_service_rotation.py).
It reproduces the v0.24 pool (bounded active set, FIFO queue, round robin, inactivity only for assigned
missed rounds, fixed budget per round, atom-exact split with `shares`) and adds one rule: whoever has
delivered `term_tasks` tasks in their term goes to the back of the queue as soon as someone is waiting.

Shown by tests: without rotation a newcomer stays without a task forever when the pool is full; with
rotation every member gets a turn, the measured longest wait is below `q·term/W + term·⌈A/W⌉ + 1` rounds,
and the delivered work differs between members by at most one term plus one task; `paid + not issued =
budget` in every round, also without demand and on exit and re-entry; the display shows "unknown" as long
as the next assignment cannot be computed.

For the same two active places, one task per round, 48 rounds and failures in measurement rounds 13, 14
and 27, the prototype was compared with the [admission profile](PROTOCOL.en.md). The admission profile
assigns 8, 12, 12 and 16 tasks. The prototype with three successful deliveries per term assigns 11, 12, 12
and 13 tasks. In the prototype admissions happen after one and six rounds and the first payments after
three and eight rounds from registration. The measurement applies to this sequence.

For complete deliveries there is a conservative waiting bound. With `A` active members an active member
receives an assignment within `⌈A/W⌉` rounds. On a change the new member goes behind the active members
still waiting, and the order of the remaining members is preserved. With a term of `T` deliveries a free
position arises within `T · ⌈A/W⌉` rounds as long as there is a queue. With `q` predecessors admission
therefore takes at most `(q + 1) · T · ⌈A/W⌉` rounds. The bound assumes a saturated pool, complete
deliveries and continuous settlement.

Scaling ([tools/v32/pay_rotation_scale.py](../../tools/v32/pay_rotation_scale.py),
[research/v32/pay_rotation_scale.json](../../research/v32/pay_rotation_scale.json); A = 1,024, W = 4, term = 100):

| Participants | measured: ms per round (prototype, 2,000 rounds) | model: mean days between two tasks | model: days until the last in the queue works |
|---:|---:|---:|---:|
| 100 | 0.003 | 0.09 | 0 |
| 1,000 | 0.004 | 0.87 | 0 |
| 10,000 | 0.004 | 8.7 | 779 |
| 100,000 | 0.006 | 86.8 | 8,592 |
| 1,000,000 | 0.004 | 868 | 86,717 |

The computing time of the scheduling is not a bottleneck (measured). The bottleneck is the **volume of
work**: with four real tasks per 300 s round each of N members receives on average `4/N` tasks per round,
however it is scheduled. From about 10,000 permanently active units a unit no longer gets a turn regularly
(within weeks) under these assumptions. The only remedies are more real work (e.g. vault, retrieval and
repair tasks) or larger, bundled tasks; not additional emission.

## Restart and late delivery in the rotation profile

A ledger test for `v32-service-rotation` stores a fully signed delivery
receipt before certification and reopens SQLite. The next certified
round pays for the delivery once. A late repeat is rejected, and a round
without another delivery pays no Full Node share. The queue admits the
next service operator. After another restart, the active pool and supply
state agree. The test checks the 54/46 split to the atom on the service
account.

## Wallet verification through reserve release (PAY-001b)

The signed lab test uses the `v32-service-rotation` genesis profile with
a three-round lock. The wallet reads certified registry records through
an in-process test response and independently verifies both claims
against its pinned genesis.

| Stage | Certified point | Amount |
|---|---|---:|
| Verified fragment delivery | Slot 2, third certified round | 800,000,000 atoms |
| Claim of spendable share | Registry record 6 | 432,000,000 atoms |
| Reserve maturity | Sixth certified round | 368,000,000 atoms |
| Claim of matured reserve | Registry record 9 | 368,000,000 atoms |

A claim against the locked reserve is rejected before maturity. The wallet
verifies the full 800,000,000 atoms. Its independent replay agrees with
the node. This lab uses accelerated rounds and one host.

[Registry and wallet test](../../tests/v32/test_pool_rotation.py)

## Reusing the certified assignment (PAY-001f)

The registry computes one task assignment per round and reuses it when
checking individual signed deliveries. The custody path also skips the
unused slot-based assignment. The saturated-pool test certifies up to
two deliveries per round, counts real calls inside the registry and
still compares settlement and counters with independent replay.

The dynamic registry uses the active service IDs in their existing
certified order. An assignment of four tasks reads four entries even
when the active pool is larger. Selection cost depends on the number
of tasks.

## Native assignment timing

Each pool size ran 128 native registry assignments of four tasks.
The table reports the median of three measured medians in microseconds.
Both revisions used the same genesis and synthetic service pool.
Assignment digests matched byte for byte for each pool size.

| Active service accounts | Before (µs) | After (µs) |
|---:|---:|---:|
| 100 | 44.00 | 36.78 |
| 1,000 | 117.28 | 36.64 |
| 10,000 | 1,558.86 | 36.62 |
| 65,536 | 12,926.99 | 36.66 |

The benchmark uses the native registry assignment routine on an in-memory
synthetic pool. A regression suite ran concurrently on the same host.
Measuring multi-process operation and large-pool registration remains a
separate task.

[Individual measurements](../../research/v32/pay_registry_assignment.json) ·
[Benchmark tool](../../tools/v32/pay_assignment_scale.py)

A separate run with 28 guardians and two full nodes certified both
transferred fragments in registry step 1. All 30 processes agreed on
the certified history and conserved supply.
[Raw process data](../../research/v32/scaling/process-delivery-batch-indexed-assignment.json)
