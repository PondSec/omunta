# WAN-003 · Restart and blocked handover, 19–20 December 2026

Private test network, 28 guardians on seven guests plus a seed. UTC throughout.
The initial timeline precedes deployment. The final section covers activation. No private records or network
addresses are included. The guests share a host and are not independent operators.

## Timeline

* [The 100-payment run](../wan-02/fairness.md) had nine unpaid assignments
  across slots 37–39. Two rounds closed before the first recorded OOM kill.
  A receipt for an earlier register head is not valid for a replacement task.
  We cannot attribute every missed assignment to either event.
* Before adding swap, kernel logs showed 12 process kills for lack of memory.
  Each guest had 1,280 MiB configured RAM. Each received 1 GiB swap.
  From 23:10 until the restart, six guests each recorded three further kills
  and one recorded six. At the morning sample two guests used at least
  1,018 MiB swap each. Swap did not resolve the sustained pressure.
* At 09:30 the VPS reported slot 123 at step 317 while wall time indicated
  slot 172. The wallet displayed zero available while the VPS and two
  guardians reported 255.28815267 unspent test units on the queried address.
  An unspent balance alone does not establish spendability.
* At 09:43 the test traffic timer was paused and the services stopped.
  Each guest's stopped data directory was backed up locally. Services started
  at 09:44 with unchanged identities and genesis. Never run duplicate signers
  or roll a signer journal back after it has resumed voting.
* At 09:48 all 29 processes and the VPS agreed at step 321, slot 175.
  The cumulative skipped-slot counter was 52, previously 2. A claim was
  confirmed at step 320. The same address had 266.08815267 unspent test units.
  The timer was re-enabled. Slot 175 had a missing receipt at the VPS.
  Slots 176–179 were paid. At 10:07 one guardian per guest reported step 328,
  slot 179. Available memory ranged from 117 to 258 MiB, swap use from
  17 to 75 MiB. No new kernel OOM kill was recorded since restart by then.
  This is a short observation, not an overnight endurance result.

## Why the handover was blocked

All 28 guardians reported a local freeze-report failure. A read-only
reproduction with one stopped ledger copy found 104 committed version-zero
coin decisions. Their encoded quorum certificates alone totalled 14,135,803
bytes. The proof list alone required 15,301,378 bytes. The existing encoder
rejected it with `message too large` (limit 2,097,152 bytes). This is sufficient
to explain a blocked report on that replica. It does not isolate a memory
leak or prove the sole cause of the register stall.

The node now defers its own proposal when even the committed certificate
lower bound exceeds the limit. It retains the signer's durable freeze on a
certified transition. It avoids reading the entire signer journal again for
that known oversized case and backs off other rejected reports for 30 seconds.
The lower bound excludes bodies, signatures and open instances. It cannot
guarantee that a smaller report or the combined seal will fit. Older proposers
can still start a freeze. Default validation and voter eligibility are unchanged.

## Archive recovery profile (opt-in, private testnet only)

Set `OMUNTA_RESEARCH_SEAL_REFS` to the exact chain fingerprint before
constructing the registry. This changes accepted seal encodings. Coordinate
every verifier including wallets and archives before any signer uses it.
Legacy clients reject the first reference and cannot follow that history.
Keep the same genesis and replay the entire certified prefix. Snapshot startup
is rejected. Never revert signer state or start two copies of one signer.

For each configuration, index previously checked fee completions in register
order (at most 128 coin proofs and 24 MiB encoded data). A compact proof
identifies the canonical transaction and commit certificate by digest. The
seven signed claim fields must match exactly. Reports retain every claim.
The seal verifier resolves the reference locally and runs the normal full
certificate, transaction and parent checks. Other proofs remain inline.
If the message still exceeds the limit, voting remains frozen. This addresses
the observed workload only. It does not bound arbitrary future handovers.

* Read-only replay through step 212 inclusive on an archive replica checked
  104 of 104 coin decisions against the certified prefix. The indexed proofs
  occupied 15,294,642 bytes. For 28 identical claim sets and fixed-length
  placeholder signatures, the modelled seal alone was 829,076 bytes.
  This estimate excludes any extra pending signer locks and outer messages.
  No live signature was requested or new step certified in this measurement.
* [Isolated handover test](../../../../tests/v23/test_ocgp_handover_sim.py)
  uses disposable keys, four initial seats, 104 prior transfers, a partially
  committed payment, a successor and an observer. It exercises forged
  references, replay, legacy rejection and a payment after rotation.
  Run `python -m pytest -q tests/v23/test_ocgp_handover_sim.py`.
* A fresh wallet payment remains a separate acceptance criterion. A claim
  certifies an operator payout and does not exercise a wallet spend.

## Regression checks

* [Proposal, signer and receipt tests](../../../../tests/v32/test_wan_recovery.py)
  cover version changes, persistent freezes and replacing local task diagnostics.
  No stale receipt is reused and no missed reward is retroactively credited.
* [Wallet rendering check](../../../../tests/ux/wan_balance.cjs) distinguishes
  a synchronized zero from unavailable data. Run with Node from the repo root.
* Run `make v19-e2e` with the project Python environment. The isolated five-process
  run passed 30 of 30 steps. It does not reproduce the 28-guardian handover.

## WAN-003 service upgrade on dev

For an opted-in open service network the first compact seal proposed by the
updated client includes `service_upgrade=grace-rejoin-v1`. Its certified
application arms a single network-wide window. The first subsequent certified
round sets the start. The exclusive end is 48 hours later in issuance slots
(576 slots for five-minute rounds). Skipped slots consume time. Further seals
cannot extend the window. An older archive-reference build also needs updating
because it rejects the new seal field.

Missed assignments during grace do not increase the inactivity counter.
A certified delivery still clears it. Unserved tasks still affect service
history and earn nothing. Qualification and seat eligibility remain separate.
The window does not reinstate anyone already removed. After synchronizing,
an exited operator can use the operator panel or append `--rejoin` to
`omunta service register` with both original keys. Both signatures bind a
distinct rejoin message to the exact current step and head. Retry with a
fresh head if overtaken. Admission uses the ordinary bounded FIFO. Account
history, payouts and locks stay intact. There is no automatic new identity.

[Service tests](../../../../tests/v24/test_service_pool.py) exercise the
exclusive boundary, stale request, key substitution, invalid signatures,
queueing and duplicate rejection. The signed handover test checks activation,
independent replay and legacy rejection. 240 selected tests and 30/30
five-process acceptance steps passed before deployment.

## First live recovery, 20 December 2026

The deployed protocol code is from dev commit `6a0f620`. Deployment retained
the existing test genesis, signer journals, local gateway and site-specific UI
edits. Test claims were paused during the stop and backup. Each of the 28
signer journals showed configuration zero frozen, 104 committed coin decisions
and no additional open coin witnesses. Read-only preflight on all seven guests
and one remote Full Node agreed at register step 340. A size model including
the service marker put the seal alone at 829,112 bytes.

* Certified record 340 contained 28 signed reports and 104 proof references.
  The entire record including the round and certificate was 1,380,637 bytes.
* Record 341 completed the scheduled handover with 19 READY signatures.
  All 29 local processes including the seed and the remote Full Node reached
  step 342, configuration 1, with the same head, local supply conservation,
  no safety halt and the coin freeze cleared. Seven founder seats were
  vacated, leaving 21 active guardians. There were no manual appointments.
* Record 342 contained a claim. The claim timer resumed. Neither this claim
  nor the earlier simulated spend proves a new live wallet spend.
* Issuance slot 187 started the grace period ending before slot 763.
  The two service accounts retained active status. One missed a task
  without an increased inactivity counter. The other received a certified
  reward. A single round cannot establish long-term fairness.
* A wallet verifier on a copy of the previous public cache synchronized
  through step 345. Checking one address with 131 rows took 2.0 seconds
  after sync using locally verified decisions for 104 transactions.
  This measurement excludes unlock and initial registry replay. A prior
  cold sync from genesis exceeded the 140-second diagnostic timeout.
  [Wallet regression](../../../../tests/v20/test_stabilization.py)
  checks local reuse, rejection of an altered certificate and retention
  of previously known spends. No user password or live spend was needed.

### Second WAN bootstrap, 20 December 2026

A fresh Debian 13 full node in Auckland ran revision c087e9a with its own
operator and the same genesis and archive profile. Starting at step zero,
it connected to 29 pinned identities (one seed and 28 guardian processes).
The process count includes nodes without an active seat. The new node
reached step 351 via P2P before submitting its registration. At step 352
the first VPS independently reported one queued account and two active
accounts. All seven original hosts reported the same register head prefix
across the 28 processes and the original seed. Both VPS nodes agreed on
the full register head and reported local conservation and no safety halt.

From the first VPS, a fresh client authenticated the new endpoint against
the key ID obtained separately over SSH. Registry requests from offsets
0 and 340 returned eight and three records respectively on separate
connections. These probes test inbound bootstrap across the handover.
They do not measure throughput under concurrent joins.

The raw decision sets differed including quorum certificates. Compare
the decisions separately after normal ledger verification. For each of
104 records on each VPS, encode the coin and transaction with the core
codec, hash with SHA-256, sort the binary digests, concatenate and hash
again. Both produced
`21fcbdb3606cce2f6d7f480df23d6230856d6b79437890d2d92f32659836d175`.
Both nodes reported zero pending dependencies. Global completeness
remained unknown. This comparison does not replace certificate validation.

The original VPS observed admission at round 139, step 353. In slot
191 the new operator delivered its first assignment with zero misses.
At step 356 the original VPS reported the same earnings and claimed
amounts as the new node. The new node showed a confirmed automatic
claim. This tests the initial payout only. A second hourly cycle and
long-term delivery reliability remain unmeasured.

## Registry step 426 on 20 December

Slot 235 was certified in record 425. All 28 local services reported the
same head and 31 peers each when sampled during the stall. Twenty seats
were eligible. At least 19 signatures and the AQ7 regional condition were
required. Thirteen seats signed PREPARE for the same values in views 0, 1,
3, 5, 6, 7, 10, 13, 15, 17 and 18. The other seven eligible seats recorded
no PREPARE for step 426 and were one or two views ahead in later samples.
No kernel OOM kill was recorded on the seven guests during this interval.

The admission at step 422 can leave multiple equivalent changes with
different endorsement lists. Exact byte equality removed only the winning
variant. An obsolete variant started a timer even with no valid proposal.
Only the local leader discarded it when building a proposal. The union of
leaders for steps 423–425 in views 0 through 5 matches the thirteen seats
that voted at 426. This explains the grouping. The discarded contents of
the original memory pools were not captured, so the precise triggering
message remains an inference.

With a base timeout of eight seconds, the deadline interval stops growing
at 128 seconds. Once groups run at this same speed, an offset can persist.
Seven reports alone cannot move the others forward (ten distinct reports
are required here). A leader in the slower group can collect earlier
reports, yet its proposal reaches the faster seats after they have left
the view.

Two local changes address these paths.

* On every cooperative registry update, discard queued admission and
  decline variants for applications that are no longer open.
* An AQ7 registry voter in a nonzero view with fewer than N − T + 1
  distinct signed view reports at timeout waits one more interval and
  sends its report again. Each running instance extends a given view
  at most once. Higher views still need the same signed evidence. Coin
  consensus, vote locks, signature formats, quorum checks and genesis
  are unchanged.

The [admission test](../../../../tests/v23/test_admission_pool.py) uses
two valid endorsement sets. The [timing tests](../../../../tests/v32/test_registry_pacing.py)
use real signatures, twenty eligible seats and a virtual clock. Against
the previous code, a one-, two- or four-view gap and a 300-second head
start each produced zero decisions within the test window. The patched
runs reached one common certified decision on all twenty engines. The
isolated-seat test checks that waiting is bounded.

The first seven updated processes rejoined using their existing journals.
Record 426 certified slot 243 in view 22. Record 427 included the 21 queued
guardian claims. Both records had 19 signatures. Record 428 certified
slot 244 in view 0. Seven wall-clock slots were skipped. Process restarts
also affected timer alignment, so the field recovery alone cannot establish
that the extra timeout caused it. The tests above run without a restart
during message exchange. Extended WAN partitions and repeated elections
under load still need field coverage.
