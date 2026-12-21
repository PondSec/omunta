# WAN-003 · Register stall under concurrent payment load

Private research testnet, 21 December 2026 UTC. Source baseline
`311e5a9e6767a7053383001deb371631533821c1` on dev. The field deployment was
updated in stages. The test data below describe this incident only.

## Observations

At step 804, the registry had issued 462 rounds through slot 521. Wall
slot 598 was already due. Both gateways had the same 27 pending signed
payments spending 111 distinct inputs. The last certified membership had
22 eligible seats out of 28. The clients correctly declined to present a
stale snapshot as live. The 31 monitored processes include non-voting nodes.

Memory exhaustion repeatedly killed processes on seven small shared-host
VMs. At one gateway the outbound queue reached its 256-message limit and
the cumulative dropped NEW-VIEW send counter reached 1,476,865. This is
a message counter, not a count of lost payments. The old engine started
timers for every input and retained past view reports. Their exact share
of total memory use was not isolated.

After limiting timer work, the register still stalled. In view 165, 15
local seats and two remote seats recorded commit votes. Five local seats
advanced to view 166 after prepare or precommit. Seventeen votes cannot
meet the flat minimum of 19. The regional requirement also remains in force.

## Changes and limits

* NodeLogic defaults to three local coin timers per window. Operators can
  set OMUNTA_COIN_WINDOW to 1–32. Use the same setting across a deployment.
  Selection rotates every two maximum timeout intervals. Peers with different
  backlogs or clocks can select different work. There is no bound on completion
  time. Incoming consensus traffic is still verified independently.
* Retire outdated NEW-VIEW reports and completed instances after delayed
  certificate handling. Keep locks, highest certificates and signer history.
  After an AQ7 prepare vote, leave at least one base timeout interval once
  per view. Repeated proposals cannot renew the grace period.
* Persist accepted pending payments in the local ledger database, up to 4096
  entries and 32 MiB of canonical transaction bytes. Revalidate after certified
  history replay, including partially committed inputs. Remove settled and
  conflicting entries. Up to 16 rejected competitors remain queryable in memory.
  The migration adds a table and cannot reconstruct old volatile queues.
  Protect database copies like other transaction history. A pending row
  conveys no finality. This is local recovery, not a network delivery guarantee.

## Reproduction

Run from the repository root in the test environment with the pyca provider.

```sh
export PYTHONPATH=src OMUNTA_PQ_BACKEND=pyca
python -m pytest -q tests/v32/test_{coin_window,registry_pacing,wan_recovery,future_votes,delivery_batch,aq7_profile}.py tests/v24 tests/v20/test_stabilization.py tests/v23/test_admission_pool.py
make v19-e2e
```

88 targeted tests and 30 process checks passed. The first process run
exposed a missing lookup for a competing payment after eviction. The
bounded failed-payment lookup fixed that regression. The burst test uses
synthetic coins and signed payments with simulated replay state. The separate
22-seat test uses real signatures, a synthetic host and a simulated clock.
Neither measures sustained WAN throughput or proves mainnet readiness.

## Recovery observation

At 21:23 UTC all 31 monitored processes agreed at step 807, round 464,
slot 602. A separate wallet verifier using a copy of the previously verified
history reported zero lag. The public explorer rendered 22 eligible seats
at 390 and 1360 CSS pixels. The skipped-slot counter increased from 60 to 139.
The window was active on all monitored nodes. Five processes had additionally
loaded the grace interval and the durable queue. Both a restart and changed
timing were involved, so this observation cannot isolate the effect of grace.

By 21:24 UTC all 31 processes reported the original 27 pending payments again.
Two status sweeps exceeded a five-second request timeout during this burst.
A subsequent sweep completed. Queue admission alone does not establish payment
completion. The VM service restart counters were zero at that sample.

At 21:25 UTC, with the 27 payments still pending, all 31 processes reached
step 809, round 465, slot 603. Both gateways reported conserved supply and
no halt. This verifies register progress under the restored workload for
one further slot. Long-run backlog clearance remains open.
