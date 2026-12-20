# WAN-003 · Restart and blocked handover, 19–20 December 2026

Private test network, 28 guardians on seven guests plus a seed. UTC throughout.
Observations precede deployment of these patches. No private records or network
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

## Why the handover is still blocked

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

## Archive recovery profile (opt-in, offline tests only)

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
* Pending before rollout: compare every signer journal and full archive,
  verify transport envelopes, memory and timing on 28 isolated replicas,
  then confirm a fresh wallet payment after a coordinated activation.
  No deployment, election override or live unfreeze is implied.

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
