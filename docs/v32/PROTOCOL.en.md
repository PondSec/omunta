# PAY-001g · v32-service-rotation

*English version of [PROTOCOL.md](PROTOCOL.md). If the two differ, the German file is the reference.*

An isolated research profile, explicitly selected via the genesis, based on v26-decentralized with a dual
quorum. The genesis must not overfill the active pool. No change to the money supply or the task budgets.

After settlement and removal of inactive members, exactly one member is admitted in every certified round
divisible by the admission interval I, provided the FIFO is not empty. If the pool is full, the member with
the smallest pair (last admission, operator ID) moves to the end of the FIFO. Its new expiry is the round of
the latest re-entry. The queue does not grow through this swap. Accounts and miss streaks are preserved.

For an accepted registration after round r with q entries ahead of it, the latest admission is
I · (⌊r/I⌋ + q + 1). An earlier expiry is rejected. At every admission date until then the number of
predecessors drops by at least one or the operator is admitted. Later registrations and returners queue
behind. This assumes continuous certified rounds and no voluntary exit. With a full queue or too short a
maximum validity the registration itself can fail. No guarantee of a payment, a first task or an admission
in real time follows. Rotation by rounds deliberately differs from the task-based simulation, so that the
admission deadline stays verifiable.

Reproduction with `python -m pytest -q tests/v32/test_pool_rotation.py`. The independent settlement checks
accounts, membership, FIFO and miss streaks. A run with 48 certified rounds with a full pool checks the
actual custody fragments and delivery receipts with operator and guardian signatures. With two active places
and two tasks per round the two newcomers are admitted after two and four rounds. Their first payment
follows three and five rounds after registration respectively. Over the measurement period the four
participants receive 24 paid tasks each. The measurement uses complete deliveries in an isolated lab.

With one task and two active places the first payment in the test follows one to two rounds after admission.
Of twelve tasks per operator one delivery is deliberately skipped. This task stays unpaid. The next
successful delivery resets the miss streak.

With an admission interval of three rounds, nine skipped slots and three failed deliveries the newcomers are
admitted after three and six certified rounds. In the second 48-round scenario the four operators receive 8,
12, 12 and 16 tasks. With an odd interval the change in the active set, sorted by identifier, repeatedly
falls on the same position in the allocation cycle. The admission deadline is preserved. The uneven task
count is being worked on under PAY-001d.

The comparison with `5b70f2c` covers three parameter sets each for the seven previous cooperative profiles.
The sets vary round duration, task count and guardian weight.

# POCC-002 · v32-pocc

An isolated research profile, selected via the genesis, based on `v32-adaptive-q7` (aq7 rule, cohort cap,
reserve obligations). It brings Proof of Continuous Capacity (PoCC) into the registry state
`s["ocgp"]["pocc"]` ([ocgp/pocc.py](../../src/omunta/ocgp/pocc.py)). Money supply, rewards and all other
profiles are unchanged. Without chiapos the profile does not start.

**Genesis fields** (`POCC_FIELDS`, default in brackets): epoch length `pocc_epoch_rounds` (288 rounds),
response deadline `pocc_response_rounds` (1), probation `pocc_probation_epochs` (180), availability
`pocc_availability_permille` (980), validity `pocc_validity_epochs` (2), S0 `pocc_s0_bytes` (one k32 plot,
0.762 · 32 · 2³² bytes ≈ 97.5 GiB), B0 `pocc_b0_bps` (5 Mbit/s), `pocc_min_k` (32), `pocc_challenges` (16),
`pocc_min_proofs` (4), household cap `pocc_unit_cap` (10 units), probe `pocc_probe_lead_seconds`/
`pocc_probe_seconds` (4 s/20 s), `pocc_probe_tolerance_permille` (30), `pocc_genesis_cohort` (1) and `pocc_probers` (3, odd, 1–15;
POCC-002a) and `pocc_beacon_min_reveals` (1; POCC-002d).

**Ticket** (`pocc_ticket`): an admitted member binds an ML-DSA ticket key, its plots `[[index, k], …]`
(k ≥ `pocc_min_k`, at most 64) and an uplink group. Every plot id is `space_tickets.plot_id(ticket, index)`
and belongs to at most one member. The guardian key and the ticket key sign
`[domain, chain, member, registry head, ticket, plots, group]`. A ticket key may not be a guardian key and
may not belong to another member. Re-registration replaces the ticket and clears the unit history. A ticket
registered in epoch e counts from epoch e + 2: group and plots are fixed before any secret for R_{e+2} is
revealed, and never for a beacon that is already known (POCC-002d).

**Epoch:** when the certified round count reaches a multiple of `pocc_epoch_rounds`, the running epoch
closes and epoch e opens.

*Commit-reveal value R_e (POCC-002d):* an eligible guardian seat commits in epoch e − 2 with `pocc_commit` to
a 32-byte secret (`c = H(domain, chain, e, seat, secret)`, signed by the seat, once per seat). In the first
half of epoch e − 1 it reveals it with `pocc_reveal`; reveals are self-verifying, so any proposer can include
them. When e opens, `R_e = H(domain, chain, e, secrets sorted by seat)` if at least
`pocc_beacon_min_reveals` were revealed, otherwise, visibly degraded, `R_e = H(domain, chain, "fallback",
R_{e−1}, e)`. No block content enters R. A seat that committed and did not reveal is counted and may not
commit for `pocc_probation_epochs` epochs.

*Challenge beacon:* `beacon = H(domain, chain, R_e, parent head, e)`. The parent head keeps challenges secret
until the epoch opens; prober assignment and the lottery use R_e alone. At closing each ticket gets
`units = min(pocc_unit_cap, min(⌊S/S0⌋, ⌊B/B0⌋))`.

**Evidence** (`pocc_epoch`, open epoch only):

* *Space:* chiapos proofs for the `pocc_challenges` beacon challenges of every registered plot. Every replica
  verifies them. The plot counts `plot_bytes(k)` if at least `pocc_min_proofs` distinct proofs are valid.
  Space evidence is accepted only up to `pocc_response_rounds` rounds after the beacon. Each plot gets
  exactly one attempt per epoch.
* *Bandwidth:* exactly one entry `{group, members, reports}` per uplink group and epoch. It lists every
  counting member of the group. k = `pocc_probers` distinct seats are assigned: for j = 0, 1, … the seat
  `sorted(eligible seats)[H(domain, chain, R_e, group, j) mod n]` until k distinct seats are fixed (all
  seats if n < k). Each report `[seat, total, signature]` comes from an assigned seat, each seat at most
  once. At least m = ⌊k/2⌋ + 1 reports are needed. The m-th largest total counts (`majority_total`): a
  value holds only if at least m probers reach or exceed it. With an honest majority the result stays within the
  range of honest reports. A minority can affect which value wins within that range.
  Extrapolating unequal streams can overstate physical throughput (SYBIL-001).
  All groups of an epoch are measured in the same global window (4 s
  lead-in, 20 s window). The credited sum is at most majority value · 1000/970, otherwise it is scaled down
  proportionally.

**Qualification:** in addition to the v32-adaptive-q7 conditions a member needs at least one qualified unit
(`qualified_from_history`): the largest count c reached in at least 98 % of the last 180 epochs, capped by
the best of the last two epochs.

**Lottery:** the qualification snapshot records each candidate's units. Per region the candidates are
ordered by Efraimidis–Spirakis with one key per candidate, `U = H(domain, chain, R, election, region,
candidate)` (128 bits), ordered by U^(1/w) and compared exactly in integers
(`U_a^w_b · M^w_a > U_b^w_a · M^w_b`). R is the commit-reveal value of the open epoch. Because each key depends
only on its own candidate, adding or removing a candidate never changes the order of the others
(POCC-002d). The cohort cap takes the first admissible
candidate in that order.

**Genesis cohort (ROT-001e):** with `pocc_genesis_cohort = 1` the genesis members form their own cohort. A
member admitted in the first cohort window is therefore not blocked by founders in transitional mandates.

Reproduction: `python -m pytest -q tests/v32/test_pocc_protocol.py`. What the rules achieve against Sybil
attacks, and what they do not, is in [aq7/SYBIL_RESISTANCE.en.md](aq7/SYBIL_RESISTANCE.en.md).

## Local PoCC operations (POCC-002)

Use disposable lab keys and a trusted local node. Save a fresh
`GET /v1/pocc?cred=ID` response as work.json before each operation. Verify
the chain, credential and head independently. Private files stay local.
The following example assumes an existing plot directory, admitted member
and a k18 test genesis. Standard PoCC requires k32 and adequate plot storage.

```sh
omunta pocc keygen --ticket-key ticket.key
omunta pocc plot --ticket-key ticket.key --directory plots --index 0 --k 18
omunta pocc register --chain "$CHAIN" --cred "$ID" --work work.json --ticket-key ticket.key --guardian-key guardian.key --group home --plot "0=$PLOT"
omunta pocc prove --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --plot "0=$PLOT"
```

Set PLOT to the returned path. Repeat --plot for more indices. Submit each
registration or proof envelope separately via POST /v1/submit. Registration
binds the current head. Replacement requires --replace and resets probation.
Wait until the ticket counts and refresh work before proving. Confirm the
epoch beacon independently. Offline deadline checks use the saved round.
The registry decides timeliness on inclusion.

For a probe, agree on claims.json mapping every counting group credential
to claimed integer bit/s. On each assigned seat, independently check the
window, nonce-bound content, membership and claims. Supply only that
receiver's verified payload byte count for the whole group during the
common window, excluding lead-in. The command extrapolates by the actual
assigned count. It signs an operator attestation and cannot verify its truth.

```sh
omunta pocc report --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --seat "$SEAT" --guardian-key guardian.key --claims claims.json --received-bytes "$BYTES" > report.json
omunta pocc combine --chain "$CHAIN" --cred "$ID" --work work.json --beacon "$BEACON" --claims claims.json --report a.json --report b.json --report c.json
```

Collect distinct reports from the same assignment. The example uses three.
Submit only the verified combined envelope. Missing reports can reduce credit.

### Beacon operations

Use a fresh trusted work.json for each operation. In epoch E−2 create a
commitment to target epoch E. Set JOURNAL to a new private path for this
chain, seat and target. Keep the same file across retries and restarts.

```sh
omunta pocc commit --chain "$CHAIN" --cred "$ID" --work work.json --seat "$SEAT" --epoch "$E" --journal "$JOURNAL" --guardian-key guardian.key
omunta pocc reveal --chain "$CHAIN" --cred "$ID" --work work.json --seat "$SEAT" --epoch "$E" --journal "$JOURNAL"
```

Submit the first envelope and confirm inclusion. Refresh work.json in the
first half of E−1 before producing and submitting the second. The reveal
publishes the one-time secret. Never share the journal. A stale or forged
work file can misrepresent time. Check the current certified epoch before
revealing. The node only accepts a matching commitment. These commands do
not remove the advantage of withholding a reveal (POCC-002e).

## SYBIL-002 · Global unit elections

Select `v32-pocc-units` only at genesis on an isolated network. The profile
uses AQ7 and strict accounting (zero tolerance, latest closed epoch required),
15 assigned probers subject to available seats, positive availability, one
plot per ticket, one credited unit per credential and one replacement per
region. It omits both V26 cohort fields and pins `pocc_genesis_cohort = 0`.
Admission and its regional limits still apply. The region of admission does
not constrain the lottery. Seat regions are logical quorum positions.

The cutoff row appends the qualified unit count and the canonical hash of
the complete registered ticket, or null without a ticket. At election time
require exactly one cutoff unit, an unchanged ticket, current qualification,
member status and expired cooldown. Use the existing PoCC lottery with the
chain, open epoch lottery seed, election number, literal `global-units` and
the ticket-bound plot ID in hex. Every weight is one. The order is global,
without replacement. Plot IDs cannot appear twice. A pending winner, seated
member or cooling member cannot replace its ticket.

Each region offers its first vacancy, otherwise its first pending revocation,
otherwise its longest-serving seat (existing pool order breaks ties).
Order offers by category in that order, then by ascending mandate start
(zero for vacancies), then by seat ID. Pair them with the ranked units.
Unfilled occupied offers follow the existing overdue and safe vacation
rules. No fallback to unqualified keys. The plan hash, freeze, seal and
successor READY checks still apply. Old profiles keep their original rules.

This limits seats per eligible unit, with no bound per operator. A single
party may own every winner. Continuing service is not re-proven for every
incumbent at each election. No operator independence, unbiased beacon,
persistent physical ownership or public safety follows from this rule.

Reproduce with `python -m pytest -q tests/v32/test_unit_consensus.py`.
