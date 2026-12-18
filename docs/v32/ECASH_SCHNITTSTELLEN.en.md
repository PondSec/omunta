# Omunta eCash: core interfaces to keep open (FUTURE-001a)

*English version of [ECASH_SCHNITTSTELLEN.md](ECASH_SCHNITTSTELLEN.md). If the two differ, the German file is the reference.*

State: 2026-12-17. eCash is a **later, separately prioritized phase** (FUTURE-001, VERSCHOBEN/postponed).
This document changes no protocol; it records which properties the core should not rule out.

## Requirements of the later phase

| Requirement | Meaning |
|---|---|
| Private payments | sender and receiver not publicly linkable |
| Confidential amounts | amounts hidden, totals still verifiable |
| Unlinkability | a spend not linkable to another spend by the same person |
| Double-spend protection | every unit spendable at most once, even without plaintext |
| Post-quantum | no security assumption that a quantum computer breaks (also not for confidentiality, "store now, decrypt later") |
| Unambiguous OMT balance | total supply verifiably equal to the issued amount at any time; no burn, no additional mint |
| Independent review | cryptography only from reviewed libraries, external review before activation |

## Interfaces the core should keep open

1. **Versioned transaction types.** `core/coins.py` checks exactly one transaction form today. New types must
   be addable via a genesis-bound profile and a type identifier without changing the bytes of old
   transactions (same pattern as `v28-q7`).
2. **Balance interface.** Global conservation (`Ledger.supply`, `Registry._check`) should be able to take a
   separate item "shielded holdings" whose sum is booked exactly on entry and exit. That keeps the OMT
   balance unambiguous even when individual amounts are hidden.
3. **Nullifier set instead of coin IDs.** Double-spend protection for hidden coins needs an append-only set of
   spend markers with bounded growth and snapshot capability (related to HEAL-001b, snapshots > 64 MiB).
4. **Size budget.** PQ proof systems produce large proofs; the bounding format from SCALE-001e (separately
   transmitted, verifiable receipts) should also be usable for transaction proofs.
5. **Memo and key channel.** `core/memo.py` and ML-KEM-768 already offer encrypted notes; receiver addresses
   for later payments should be versioned separately from signing keys.
6. **No assumptions about plaintext amounts in audit and explorer.** New evaluations should treat amounts as
   optional, so that later hidden amounts do not lead to wrong displays.

## Not now

No change to the running payment protocol, no choice of a proof system, no implementation. Open research
question: which PQ-secure methods available through libraries allow confidential amounts at an acceptable
proof size.
