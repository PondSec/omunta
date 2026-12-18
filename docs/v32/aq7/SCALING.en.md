# Scaling 28 … 5,628 seats

*English version of [SCALING.md](SCALING.md). If the two differ, the German file is the reference.*

All signatures are full ML-DSA-65 signatures (pyca cryptography 50, OpenSSL 4.0.2). There is
no classical fallback, no weakened cryptography and no faked compact certificates. Measuring
machine: 4 vCPU, Linux x86_64, Python 3.13.18. Tools: `tools/v32/scaling.py` and
`tools/v32/process_aq7.py`. Raw data: `research/v32/scaling/`.

## Basic quantities (MEASURED)

Sign 1.12 ms, verify 0.19 ms, signature 3,309 B, public key 1,952 B.

## Certificates (MEASURED)

| Seats | T | Certificate | fits in 2 MiB | Verify seq. | 4 processes |
|---|---|---|---|---|---|
| 28 | 19 | 126 KB | yes | 4 ms | 22 ms |
| 308 | 206 | 1.37 MB | yes | 37 ms | 44 ms |
| 420 | 281 | 1.86 MB | yes | 58 ms | 52 ms |
| 560 | 374 | 2.48 MB | **no** | 73 ms | 80 ms |
| 840 | 561 | 3.72 MB | no | 104 ms | 83 ms |
| 5,628 | 3,753 | 24.9 MB | no | 854 ms | 515 ms |

The CPU is not the first limit. Even 3,753 verifications take less than 1 s.

## First limits in the order they appear

| Limit | from seats | Cause |
|---|---|---|
| Delivery receipts per round | **196** | `delivery_task_bound`: at 196 seats no delivery confirmation fits within the round limit any more; the genesis is rejected ("too many delivery receipts"). Already at 56 seats only 2 tasks are allowed, from 84 only 1. |
| Certificate within the 2 MiB frame | 560 (ladder step; exactly from ≈ 316 signatures with full seat sets) | MAX_WIRE = 2 MiB |
| Configuration (keys) within the frame | 560 | likewise |
| Collector upload at 5 Mbit/s in 60 s | 56 (model) | one collector sends the whole certificate to everyone |
| All-to-all upload at 5 Mbit/s in 60 s | 2,800 (model) | N votes to N receivers |

The first practical limit is **the number of delivery receipts at 196 seats**, not the
cryptography. It belongs to the overall assignment (SCALE-001b, SCALE-001f). The frame limit
is SCALE-001h.

## Epoch engine (MEASURED, one process, all seats sign)

| Seats | all sign | verify and apply |
|---|---|---|
| 28 | 0.06 s | 0.02 s |
| 84 | 0.38 s | 0.06 s |
| 196 | 1.37 s | 0.11 s |
| 308 | 2.63 s | 0.23 s |

At 308 seats the certificate of all seats is 2.04 MB and so just under the frame. The engine
itself therefore scales to 308. It does not run in the network daemon, however.

## Real multi-process network (MEASURED)

`process_aq7.py` starts 7 · n omuntad processes plus an observer on localhost with the
profile `v32-adaptive-q7`.

**28 seats, 15 s round:**

| Phase | Result |
|---|---|
| Start to step 3 | 52 s |
| all active | progress (6 steps in 90 s) |
| h = 7 failures (pattern 3, 3, 1) | progress (5 steps in 90 s) |
| h + 1 = 8 failures (3, 3, 2) | halt, all on the same step |
| one seat back (7 failures again) | **no progress in 360 s + 90 s** |
| agreement of all nodes | yes, 16 steps identical |
| CPU per guardian | 1–4 % of one core, RSS ≈ 103 MB |

This confirms the tolerance and the halt limit in a real network. The missing resumption is
an open liveness finding (TODO Q7-003b). A comparison run with the profile `v28-q7`
clarifies whether it is AQ7-specific (result in
`research/v32/scaling/process-q7-28-compare.json` once available). *Note: the follow-up in
[TEST_REPORT.en.md](TEST_REPORT.en.md) shows the same halt with Q7 and a fix of the start
release.*

**56 seats and more:** At 56 seats 57 processes of ≈ 100 MB each have to run on 4 vCPU. This
was not carried out reproducibly in this work package and is open. The highest
**reproducibly stable real multi-process configuration is therefore 28 seats**. 308 seats
are practically not runnable, because from 196 seats the delivery receipts prevent the
genesis (see above) and because the frame limit is reached.

## Modelled round load (MODELLED)

Lower bounds for finality at 5 Mbit/s upload: all-to-all 0.9 s (28) to 188 s (5,628),
gossip 3.3 s to 1,603 s, collector 16 s to 674,915 s. Full table:
research/v32/TABLES.md §5.
