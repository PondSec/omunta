# Draft: status page for Omunta.org (RELEASE-001c)

*English version of [OMUNTA_ORG_STATUS_ENTWURF.md](OMUNTA_ORG_STATUS_ENTWURF.md). If the two differ, the German file is the reference.*

*Historical draft. The published site is in [site/](../../site/) (WEB-001).*

---

## Where Omunta stands

Omunta is a research project for a decentralized payment network with post-quantum signatures (ML-DSA-65)
and post-quantum key exchange (ML-KEM-768). There is **no public network, no trading and no coins with
value**. Everything we test runs in private lab networks with disposable keys.

**What works in the lab:** consensus with regional quorums (including the Q7 rule for 28 seats), payments,
guardian changes with open payments, joint recovery of checkpoints, a wallet with paper code and Shamir
splitting, a lab model for encrypted file storage.

**What is still missing before others can join:**

- Networks with more than 64 guardians: message and receipt formats first have to become transferable in
  bounded form.
- Full-node compensation that arrives regularly and fairly even with many participants.
- An independent security review, a legal assessment and a licence decision (the licence is now
  Apache-2.0).
- A run with independent participants on separate machines over at least 30 days.

**What we do not promise:** no return, no earnings promises, no launch date. Numbers from simulations are
model values and not measurements of a running network.

We keep the current working state with all open tasks traceable in public in a single task list in the
repository.
