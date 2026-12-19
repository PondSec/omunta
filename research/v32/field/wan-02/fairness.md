# PAY-001h — service receipts across register changes

**Open, 19 December 2026.** A completed receipt on a participant node can
become unusable before its service round is certified. This matters because
a missing delivery affects both payment and the inactivity counter.

## Private deployment

We inspected committed registry bodies. The table counts intermediate
non-round steps since the prior round. Fees and claims include the closing
body. Certified deliveries count entries in the round's service list.
The third operator first earned a service payment in slot 36.

| Slot | Register step | Intermediate steps | Fees | Claims | Certified deliveries |
|---:|---:|---:|---:|---:|---:|
| 34 | 55 | 2 | 1 | 1 | 2 |
| 35 | 58 | 2 | 0 | 1 | 2 |
| 36 | 61 | 2 | 0 | 2 | 3 |
| 37 | 79 | 17 | 15 | 2 | 0 |
| 38 | 123 | 43 | 42 | 1 | 0 |
| 39 | 166 | 42 | 41 | 1 | 0 |

All three had one assignment each in each of slots 36–39. During the
[100-payment run](README.md) all nine assignments in slots 37–39 went
unpaid. Each operator accumulated three consecutive misses. The service
budget for those three slots totaled 24 test OMT. No individual operator
received an increased share at the expense of the others.

| Slot | Sender diagnostic | Remote replica diagnostic |
|---:|---|---|
| 36 | paid | paid |
| 37 | receipt-not-included | receipt-not-included |
| 38 | no-acknowledgment | no-acknowledgment |
| 39 | too-few-acknowledgments | no-acknowledgment |

We had no local journal from the third participant. The sender was retired
after verifying the payments. Later rounds have a different participant
configuration and cannot serve as a matched control.

In slot 40, after the burst ended, both remaining online participants
received payment and their consecutive miss counters returned to zero.
Three assignments were still issued because the retired operator remained
registered. Its fourth consecutive miss left its share unpaid. The two
successful deliveries earned 533,333,334 atoms in total. The remote node
reported balanced supply. This recovery alone cannot establish causation.

## Resource pressure during the run

A subsequent check of kernel and service-manager logs on all seven
1,280 MiB guardian VMs identified two out-of-memory kills on the same VM.
Two distinct guardian services were killed at 22:22:10 and 22:23:52 UTC.
Each was started again three seconds later. Start time alone does not
establish when either had caught up. The other six guests had no such
kernel entries in the current boot. Post-run available memory ranged
from roughly 30 to 64 MiB per guest.

The first two failed service rounds had already closed on the sender
before these kills. The events overlap the lead-up to slot 39. Memory
pressure is a confounder for the field run, independent of the controlled
receipt tests. Host-level CPU and memory samples alone missed the kills.
Future comparisons need guest-level memory and restart monitoring.

## Mechanism and reproducer

[Assignment construction](../../../../src/omunta/core/custody.py) binds the
task and signed message to the register head and step. Applying a certified
step clears cached receipts in [Ledger](../../../../src/omunta/ledger.py),
including a step with no service round. The next proposal can only include
receipts for the current parent. The [worker](../../../../src/omunta/node/custody.py)
restarts collection on a changed task. Its diagnostic journal is keyed by
slot and can retain an earlier receipt flag within that slot. A complete
receipt in this diagnostic does not establish timely receipt by the leader
on the final parent.

Run the [four regression cases](../../../../tests/v32/test_service_head_change.py)
with disposable keys and SQLite from the repository root.

```bash
PYTHONPATH=src:. python -m pytest -q tests/v32/test_service_head_change.py
```

All four passed. Each starts with three verified receipts on a 28-guardian
adaptive Q7 ledger. The intervening step is a signed guardian claim. The
test explicitly controls which participants resubmit before certification.

| Intervening step | Refreshed deliveries | Paid participants | Total service payment |
|---|---:|---:|---:|
| None | 0 | 3 | 8 test OMT |
| Claim | 0 | 0 | 0 |
| Claim | 1 | 1 | About 2.67 test OMT |
| Claim | 3 | 3 | 8 test OMT |

All old receipts were rejected after the change. Supply remained balanced.
The single refreshed participant received only its own share. This test
documents current behavior. It makes no protocol change.

## Interpretation

Frequent register changes can shorten the time available to refresh an
assignment. The experiment demonstrates that mechanism with a claim.
It does not prove which message arrived when at the live leader, establish
deliberate exclusion or isolate the impact of fee processing. Nine missed
deliveries cannot quantify long-run fairness or geographic bias.

The next controlled comparison should record parent, proposal time, receipt
arrival and rejection reason per attempt, varying fee traffic separately
from claims at fixed membership. Compare payment and inactivity by latency
group. Preserve parent validation and check for duplicate credits before
considering any change to how the assignment is anchored.
