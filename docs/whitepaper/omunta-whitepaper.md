---
title: "Omunta"
subtitle: "Regional quorums for digital cash without mining or staking"
author: "Joshua Pond"
date: "Research draft 2.0 · 20 December 2026"
abstract: |
  Can a recipient verify a payment without relying on a race for hash power or a vote weighted by wealth? Omunta assigns one vote to each Guardian seat. Adaptive Q7 constrains which seats must agree. Proof of Continuous Capacity (PoCC) is a separate experiment in limiting how many seats one operator can pursue. With 28 configured seats, two valid quorums share at least ten seats, including at least two in each of three regions. The crucial uncertainty is who controls those seats. We report the proof, a capacity experiment and measurements from a research testnet.
---

# 1 What a recipient verifies

Suppose Alice signs two payments spending the same coin. Both signatures can be valid. Bob needs evidence that the network can commit to at most one of them.

Each coin is a one-use consensus object. Its Guardians run a view-based protocol with rotating leaders, prepare, pre-commit and commit phases. A vote binds the network, configuration, object, step, view, phase and value. Honest Guardians persist their signing decisions across restarts. A timeout changes the view without reducing the threshold.

Bob checks ownership, conservation of value and a commit certificate for **every** input against the appropriate seat configuration. All inputs must commit to the same transaction before any output exists. If a competing payment wins an input, already committed inputs of the failed payment return to their owners as new coins. An unresolved input can delay settlement. Unrelated coins need no common transaction order.

## What still needs agreement

One ordered register covers issuance, fees, rewards and changes of membership. This shared dependency matters. In a field run the register advanced while a handover blocked coin voting. A moving register alone cannot tell Bob whether he can spend a coin.

The reference implementation uses ML-DSA-65 for signatures and ML-KEM-768 for memo key encapsulation. These choices do not establish the security of the protocol as a whole. Test units have no monetary value.

# 2 Adaptive Q7 and the cost of overlap

The test configuration has seven logical regions of four seats each. Region labels constrain voting. They carry no evidence of location or ownership. For a signer set $Q$, let $s_i$ count its seats in region $i$. Cap each deficit at three and sort in descending order. A certificate requires both conditions

$$c_i=\min(3,4-s_i),\qquad |Q|\ge19,\qquad \sum_{j=1}^{5} c_{(j)}\le7.$$

**Claim.** In one fixed configuration any two quorums share at least ten seats. At least three regions each contain two or more shared seats.

**Proof.** Two sets of at least 19 among 28 share at least $38-28=10$ seats. If a region has fewer than two shared seats, the two sets together miss at least three votes there. Capping each deficit at three preserves that lower bound. Five such regions would therefore contribute at least 15 missing votes across the two sets. The rule permits at most 14. Hence at most four regions can have fewer than two shared seats.

If signatures cannot be forged and at most nine seats can commit conflicting values, the intersection contains an honest seat. This excludes conflicting commits for the same object and step under the signing rule. The argument does not cover changes of configuration or establish progress.

## When twenty votes can still fail

Losing two whole regions leaves 20 seats and a capped deficit of six. Losing two seats in each of four regions also leaves 20, but the deficit rises to eight. Only the first set can certify.

| Missing seats | Possible sets | Sets allowing a quorum |
|---:|---:|---:|
| 7 | 1,184,040 | 1,184,040 |
| 8 | 3,108,105 | 1,386,105 |
| 9 | 6,906,900 | 932,260 |
| 10 | 13,123,110 | 0 |

For each vector of missing seats $m_i$ we count $\prod_i {4 \choose m_i}$ distinct sets. All losses of seven or fewer leave a quorum. These counts give no probability of a real outage. A single host failure can remove several regions at once.

# 3 Who gets a vote?

One operator can run every signer in a valid certificate. AQ7 limits how votes can be distributed across labels. The open Sybil problem is how to keep one operator from acquiring enough labels to defeat that protection.

## Admission on the running testnet

A full node can apply with a separate Guardian key. An existing quorum must approve admission. From cutoff round 176 the test profile requires 288 certified membership rounds, at least 100 certified deliveries and a 95% delivery rate. Elections occur every 20 certified rounds. New members admitted in the same 20-round window share a one-seat cap. An election and certified handover are still required. One operator can apply across windows.

The design limits discretion by fixing issuance and quorum parameters at genesis. Holders have no coin-weighted vote. Operators still coordinate upgrades and approve membership. The shorter test probation itself required a coordinated software change.

## Proof of Continuous Capacity in the lab

PoCC tests whether repeatedly demonstrating storage and simultaneous upload can put a cost on extra identities. The model credits whole units limited by both resources, with nominal thresholds of 64 GiB and 5 Mbit/s. The model requires 177 of 180 daily epochs and a proof in at least one of the last two. The running testnet does not use this experiment for admission.

With three receivers the strict rule sums the two lowest measured stream rates, counting a missing stream as zero. It assumes an honest majority and disjoint simultaneous streams. Three equal streams need a combined 7.5 Mbit/s to earn one unit.

| One sender, three receivers | Original credit | Strict credit |
|:---|---:|---:|
| Balanced, 8.4 Mbit/s total | 1 | 1 |
| Two streams, 3.3 Mbit/s total | 1 | 0 |
| Six-second pause | 1 | 0 |
| One stream stops early | 1 | 0 |
| Four identities sharing under 10 Mbit/s | 0 each | 0 each |

One Docker bridge carried 20-second TCP probes. We replayed the rates with lab signatures for one epoch. The strict rule also rejects degraded honest paths. A helper can supply bandwidth, and rented capacity can support many keys. The minimum uncompressed k32 plot is about 97.5 GiB, so the nominal storage unit remains under review. No experiment here establishes a cost per independent person.

# 4 What happened on the testnet

**Payments, 19 December 2026.** A wallet sent 100 serial payments of 0.01 test OMT. All 100 finalised. A second node checked the results. Times start at submission and include local polling at 40 ms intervals. The 95th percentile is observation 95 after sorting.

| Elapsed time | Median | 95th percentile | Maximum |
|:---|---:|---:|---:|
| Wallet acknowledgement | 48 ms | 69 ms | 79 ms |
| First local finality report | 6.882 s | 9.301 s | 12.413 s |

For payments 45–100, the first remote finality report followed the local report by a median 48.99 s (13.24–57.88 s). This includes sequential polling and return traffic. We did not measure recipient spendability or parallel throughput.

Nine service assignments went unpaid in slots 37–39. Two rounds closed before the first recorded memory kill. Adding swap did not end the failures.

**Recovery and rotation, 20 December.** A coordinated archive replay recovered the handover at record 341. A later stall ended at record 426 after changes to admission handling and timing, alongside restarts. Seven slots were skipped. The field observation cannot isolate the effect of the timeout change.

Across rounds 197–203 we sampled 28 lab processes and a seed 147 times. In 144 polls all 29 reported one head. Two polls caught adjacent heads and one returned only 24 responses. At round 200, 20 active Guardians retained their seats. This election did not demonstrate transfer to an independent operator.

**Ledger cross-check.** At record 466, round 211, two VPS nodes agreed on the register head and the digest of 106 distinct stored transactions. All inputs matched for all 106. Each node reported zero pending payments and local conservation. The two counts must not be added. We cannot infer global completeness from two copies.

**Fault injection, isolated simulation.** All 31 processes excluded the double signer in seven fault runs. Two ended with different final states and a common prefix. A withheld payment remained unconfirmed for 13 simulated seconds. Relaying the same signed payment through a second entry after three seconds produced one settlement 276 ms later. Silence alone gives no proof of intent.

# 5 The next test

A week with independent operators should answer a narrower question than whether the system scales. Can a new operator replay the register, qualify, receive a seat and continue signing after a restart without help from the original host?

Before each handover we will record the elected configuration, admission window and register head. After it we will compare heads, certificate availability and the time until a new payment settles. A missed poll, a stalled register and an unresolved payment must be counted separately. Operators sharing a host, administrator or signing keys cannot establish independent control.

## Issuance and recovery

The initial schedule issues up to 20 OMT per 300-second round and halves every 420,420 rounds. Integer rounding gives a cap of 16,816,799.94534540 OMT. There is no premine or founder allocation. Guardians and full nodes earn credits for service. The reference schedule releases 54% immediately and reserves the remainder for 180 days. Test credits have no claim on future issuance.

A recovering node checks the history behind a checkpoint. Restoring an old signing journal can violate the sign-once assumption. A separate document vault prototype reconstructs encrypted files from distributed fragments. Its laboratory tests do not justify entrusting it with important documents.

## Evidence and open questions

The [protocol and derivations](https://gitlab.pondsec.com/PondSec/omunta/-/blob/d600285107e5db6b1ca7845a92a641501d505529/docs/whitepaper/omunta-whitepaper.md) include the general AQ7 rule. The [PoCC experiments](https://gitlab.pondsec.com/PondSec/omunta/-/blob/d600285107e5db6b1ca7845a92a641501d505529/docs/v32/aq7/SYBIL_RESISTANCE.en.md) document probe assumptions and replay. Field records cover [serial payments](https://gitlab.pondsec.com/PondSec/omunta/-/tree/d600285107e5db6b1ca7845a92a641501d505529/research/v32/field/wan-02), [recovery](https://gitlab.pondsec.com/PondSec/omunta/-/tree/d600285107e5db6b1ca7845a92a641501d505529/research/v32/field/wan-03) and [Guardian admission](https://gitlab.pondsec.com/PondSec/omunta/-/blob/d600285107e5db6b1ca7845a92a641501d505529/research/v32/field/wan-03/CANDIDACY.md).

The design draws on Nakamoto (2008), Malkhi and Reiter (1998) on Byzantine quorum systems, Douceur (2002) on Sybil attacks and Yin et al. (2019) on HotStuff. Signature and encapsulation standards are NIST FIPS 204 and 203.

Data and method for the [December cross-check](https://gitlab.pondsec.com/PondSec/omunta/-/tree/311e5a9e6767a7053383001deb371631533821c1/research/v32/field/wan-04) accompany this edition.

The two main gaps are independent admission and safety across successive configurations. The project has no mainnet and has received no independent security audit.
