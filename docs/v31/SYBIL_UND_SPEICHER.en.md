# Omunta v0.31 · Storage vault and proof-of-space tickets

*English version of [SYBIL_UND_SPEICHER.md](SYBIL_UND_SPEICHER.md). If the two differ, the German file is the reference.*

Research draft of 17 December 2026 · builds on v0.30 (proof of continuous service and regional lottery) · lab, no
runtime feature

## Decision

**The encrypted storage vault is worthwhile, but as a market and not as Sybil protection.** It creates demand for OMT
and a fee budget for nodes after the halvings. Storage earnings must not create voting weight, however. In the lab an
uploader paying their own nodes passed 140 of 140 checks for a 64 MiB file while storing only 7,232 bytes instead of
94 MB.

**As Sybil protection without PoW and PoS we recommend proof-of-space tickets.** They form the entry ticket into the
regional guardian lottery from v0.30. A ticket needs pre-generated Chia plots (chiapos) that are firmly bound to the
ticket key. Added to this is the bandwidth probe from v0.30 in the common check window. Plots can neither be "bought"
by oneself nor recomputed from a seed. That is the difference from user data.

**What this does not achieve:** it does not detect a common owner. Whoever has ten times as much disk and line gets
about ten times as many lots. The advantage thus grows proportionally, but not more than proportionally. According to
v0.30 §1.1 this is the best possible limit for anonymous participation. Security only arises from many honest
households.

**A cap per ticket helps less than hoped.** A large operator simply spreads its storage across several tickets. A
tight cap (100 GiB), on the other hand, also cuts honest households and so lowers the attack cost. Recommended is a
generous cap of household size (1 to 4 TiB, to be calibrated with field data). It takes away the dominance of a single
giant store without cutting normal participants.

Encryption, splitting, checks, the attack, sealing and chiapos plots up to k = 20 were measured on a machine with 4
cores. Household distribution, large operators and network sizes are assumptions. There is no field measurement and
no monetary value.

## 1. The vault flow and what we changed in it

| Step | Proposal | Implementation in the lab |
|---|---|---|
| Encryption | ML-KEM-768 and a symmetric payload | ML-KEM-768 encapsulates to the user's own key. HKDF-SHA3-256 produces a one-time file key, AES-256-GCM encrypts blocks of 64 KiB with index and header as associated data. |
| 5+2 split | Reed-Solomon into 7 fragments, SHA3-256 per fragment | Systematic Reed-Solomon over GF(256) with a Cauchy matrix. All 21 combinations of 5 of 7 fragments reconstruct the file. |
| Anchor | 7 hashes, duration and fee | **Changed:** 7 SHA3-256 **Merkle roots** instead of plain hashes. With a plain hash a node would have to send the whole fragment for every check. The transaction is about 790 bytes, of which about 150 bytes are for owner and identifier. |
| Delivery | 7 nodes from 7 regions | **Changed:** a public beacon chooses the nodes, not the client. Self-chosen regions are not provable and count only as a label. |
| Service proofs | a random challenge unlocks the fee | The beacon chooses leaves of 4 KiB, the node delivers leaves and Merkle paths. **No burning:** every coin ends up with a node that earned it, or back with the owner. |

Measured (research/v31/results/storage_pipeline.json):

| File | Encrypt | Split and Merkle | Storage need | Recovery from 5 fragments | Check with 8 leaves |
|---:|---:|---:|---:|---:|---:|
| 8 MiB | 17 ms | 100 ms | 1.40× | 40 ms | 0.12 ms check time, 35 KB response |
| 64 MiB | 118 ms | 809 ms | 1.40× | 363 ms | 0.15 ms check time, 36 KB response |

Further points about the flow:

* **Legal protection through encryption** is a legal question that was not examined here. Encryption prevents
  inspection. Whether it protects operators legally depends on the law of the respective country. The sentence
  "protects legally" should not appear in documents without legal review.
* **Quantum security:** ML-KEM-768 and AES-256 are considered suitable by today's standards. If the ML-KEM key is
  lost, the data are lost. The vault therefore needs a key backup concept.
* **5+2 tolerates two failures** and is too tight for important documents. Repair and the choice of split are in
  section 7.

## 2. Self-dealing: passing checks without storage

The attacker generates their plaintext from a seed and knows the file key. They upload the file regularly and
afterwards keep only header, key, seed and the upper Merkle levels. On a check they only recompute the affected
subtree (research/v31/results/generation_attack.json).

| Level kept | Stored | Honestly needed | Share | Response time median / maximum | Passed |
|---:|---:|---:|---:|---:|---:|
| from height 4 | 93,696 B | 93.99 MB | 1.0 · 10⁻³ | 13 / 21 ms | 140 / 140 |
| from height 6 | 24,704 B | 93.99 MB | 2.6 · 10⁻⁴ | 41 / 84 ms | 140 / 140 |
| from height 8 | 7,232 B | 93.99 MB | 7.7 · 10⁻⁵ | 155 / 319 ms | 140 / 140 |

The deadline from v0.30 is 5 seconds; the response here takes at most 0.3 seconds. At the same time the fee flows back
to the attacker, so self-dealing costs them nothing. This is harmless as long as the vault grants neither votes nor
emission. So no burning is needed as a deterrent either. **Consequence:** service proofs in the vault are a billing
mechanism for customers whose data one does not know. They are not suitable as proof of scarce resources. Voting
rights, guardian lots or emission shares must therefore not depend on them. Third-party customers stay protected by
the beacon allocation: their fragments end up with random nodes that do not know the key.

## 3. Vault storage as Sybil weight with sealing?

The idea: every node stores a copy sealed only for it (proof of replication). Then knowledge of the plaintext alone
does not help. We measured the simplest form, a sequential chain per node in which every leaf depends on the previous
sealed leaf (research/v31/results/toy_sealing.json).

| Effort per leaf | Honest sealing per GiB | Check deadline | Additionally stored by the cheater per GiB |
|---:|---:|---:|---:|
| 0.03 ms | 7.5 s | 1 s | 239 B |
| 0.53 ms | 138 s | 1 s | 4.4 KB |
| 10 ms | 44 min | 1 s | 85 KB |
| 10 ms | 44 min | 5 s | 17 KB |

Even with 44 minutes of sealing per GiB, 85 KB of intermediate states per GiB suffice for the cheater. A chain is not
depth-robust. Real PoRep schemes such as Filecoin's SDR therefore use stacked depth-robust graphs. That costs a great
deal of computing time and memory per sector and is unsuitable for home computers. **Comparison:** plain plots are
generated once with ordinary hardware. They have a reviewed security proof and cannot be attacked through
self-dealing. We recommend the plots for Sybil protection and the vault as a useful market alongside. User data as
Sybil weight remain an open research question ("useful proof of space").

## 4. Proof-of-space tickets

Flow (src/omunta/research/space_tickets.py):

1. **Ticket and plots.** A ticket is an ML-DSA key. Every plot ID is SHA-256(domain, ticket key, plot number). A plot
   therefore counts for exactly one ticket. A plot generated for another key is rejected. In production k ≥ 32
   applies, about 100 GiB per plot.
2. **Registration before the randomness.** Ticket and plots are registered before the 90-day window from v0.30
   begins. A later swap creates no new proof. So nobody can adjust plots or keys after learning the beacon
   (grinding).
3. **Epoch proof.** Per epoch the beacon derives R challenges per plot. A plot delivers about one proof per challenge
   on average. The ticket passes the epoch with at least half of the expected proofs. With R = 32 and at least 16
   proofs an honest single-plot participant fails by bad luck with probability 0.066 %.
4. **Bandwidth probe from v0.30** in the common check window. Per ticket 1.75 MiB in 5 seconds are needed. So a
   1 Gbit/s connection can carry at most 340 tickets, however much disk is behind it.
5. **Weight** = registered space, at least 100 GiB and at most the cap. **Lottery** weighted without replacement,
   reproducible from the beacon, regional as in v0.30. Every seat has the same vote.

Measured with chiapos 2.0.12 (research/v31/results/pospace.json):

| k | Plot size | Plotting | Proofs per challenge | Proving | Verifying |
|---:|---:|---:|---:|---:|---:|
| 18 | 3.6 MB | 0.9 s | 0.84 | 3.8 ms | 0.09 ms |
| 19 | 8.0 MB | 1.5 s | 0.95 | 3.7 ms | 0.08 ms |
| 20 | 17.7 MB | 3.2 s | 1.17 | 4.8 ms | 0.10 ms |

For a plot with k = 32 the size formula gives about 97.5 GiB. This value is extrapolated, not plotted. Proofs for a
foreign ticket key, for another epoch and proofs submitted twice were all rejected.

**Known risks:**

* **Computing time against storage.** With a single table, storage can be replaced by computing time (Hellman). That
  is why the multi-stage Chia construction is used and not a home-made one.
* **Plot compression.** In the Chia ecosystem there are compressed plots that trade storage for computing power.
  Short deadlines dampen this. The remaining advantage must be measured before use.
* **Randomness source.** Commit-reveal and withholding from v0.30 apply unchanged.
* **Storage is reusable.** Whoever has empty disks anyway pays little, and so do data centres. Therein lies the
  opportunity for households and at the same time the limit of the protection.

## 5. Fairness: how much advantage does a lot of storage give?

Assumption: 1,000 households with free storage of 100 GiB (30 %), 250 GiB (30 %), 500 GiB (20 %), 1 TiB (15 %) and
4 TiB (5 %). The attacker distributes optimally across as many tickets as their upload can carry and fills each up to
the cap. The table shows their weight share (research/v31/results/cap_tradeoff.json).

| Cap per ticket | 10 TiB, 1 Gbit/s | 100 TiB, 1 Gbit/s | 100 TiB, 10 Gbit/s | 1 PiB, 1 Gbit/s | 1 PiB, 10 Gbit/s |
|---:|---:|---:|---:|---:|---:|
| 100 GiB (all equal) | 9.3 % | 25.4 % | 50.6 % | 25.4 % | 77.3 % |
| 256 GiB | 4.7 % | 29.4 % | 32.9 % | 29.4 % | 80.7 % |
| 1 TiB | 2.4 % | 19.7 % | 19.7 % | 45.4 % | 71.5 % |
| no cap | 1.7 % | 14.5 % | 14.5 % | 63.5 % | 63.5 % |

The probability of getting at least 10 of 28 guardian seats was determined with 1,000 simulated elections per row
(fairness.json). According to v0.30 §5, 10 seats block every Q7 pattern, 8 or 9 seats some of them. The values
therefore underestimate the risk.

| Large operator | Cap | Tickets | At least 10 of 28 seats |
|---|---:|---:|---:|
| 100 TiB, 1 Gbit/s | none | 340 | 0.2 % |
| 100 TiB, 1 Gbit/s | 1 TiB | 100 | 2.6 % |
| 100 TiB, 1 Gbit/s | 100 GiB | 340 | 16.4 % |
| 1 PiB, 1 Gbit/s | none | 340 | 99.9 % |
| 1 PiB, 1 Gbit/s | 1 TiB | 340 | 89.5 % |
| 1 PiB, 1 Gbit/s | 100 GiB | 340 | 14.1 % |

**What one learns from this:**

* A cap only helps against someone who has a lot of disk but little upload. Against everyone else it mainly cuts
  honest households with large disks.
* "All tickets equal" is fairest for small participants, but cheapest to attack. 34 TiB and 1 Gbit/s already give
  25 % of the weight.
* **Recommendation:** a cap of household size (1 to 4 TiB) together with the bandwidth probe per ticket. Then almost
  every normal household counts fully, and an individual with very large storage must additionally buy line and
  tickets.
* In every variant 1,000 households are too few. According to v0.30 §5, with 340 attacker tickets at least about
  2,450 other equally weighted tickets are needed for at most 1 % blocking risk per election. For 0.1 % it is about
  3,700.

## 6. What "really good" realistically looks like

Without personal identity the strongest achievable form is a combination of several independent resources proven per
ticket, with proportional weight:

1. **Space** via chiapos plots, bound to the ticket.
2. **Line** via the common bandwidth probe from v0.30.
3. **Time** via 90 days of continuous qualification before the first election. An attacker must keep space and line
   available for that long.
4. **Randomness** via registration before the beacon, regional lottery and equal votes per seat.
5. **Separation:** vault fees finance nodes, plots choose guardians. No conversion between the two.

This way fake nodes without disk and line earn nothing. A single giant store has no leverage without line and
tickets. The advantage of large operators stays proportional to the resources they actually provide on an ongoing
basis. Households provide free disk and line they already have, so their marginal costs are low. The remaining
threshold depends only on the number of honest participants.

## 7. Vault end to end: key backup, repair, retrieval

Implemented in src/omunta/research/vault.py, measured in research/v31/results/vault.json.

**One secret for everything.** From a 32-byte master secret SHAKE-256 derives the ML-KEM-768 key (opening documents)
and the ML-DSA-65 key (signing anchors and finding one's own anchors in the ledger). Whoever has the master secret
gets everything back. Whoever loses it loses everything.

**Two backup paths:**

* **Paper code:** 56 characters of Crockford Base32 in groups of five, i.e. without the easily confused characters
  I, L, O and U. A 24-bit checksum detects typos. Upper and lower case and spaces do not matter.
* **3-of-5 split (Shamir over GF(256)):** five slips with 64 characters each, for example for family, notary and a
  bank safe deposit box. Any three slips give the secret, two reveal nothing about it. Every split carries a random
  identifier, so that slips from two different splits are not mixed unnoticed.

**Repair.** If a holder fails three checks in a row, the beacon chooses a replacement node in a region not yet used.
The replacement fetches k checked fragments, rebuilds the missing one and must hit the anchored Merkle root exactly.
Reed-Solomon is deterministic, so the anchor never changes. Only the change of holder is recorded in the ledger.
Unearned check shares move into the repair reserve of this file and pay the replacement node. Nothing is burned.

**Retrieval.** Any k fragments that match the root suffice. A tampered fragment is detected and skipped. Delivered
fragments are counted per node, as a basis for a later retrieval fee.

**Measured flow** (8 MiB, 60 simulated nodes in 24 regions): store the file, device "lost", restored with 3 of 5
slips. Then n−k holders fail and are repaired, after which another n−k fail. The file still came back bit for bit.

| Split | Storage factor | Store | Repair of n−k holders | Retrieval afterwards |
|---|---:|---:|---:|---:|
| 5 of 7 | 1.40 | 0.15 s | 2 fragments, 0.28 s | 0.08 s |
| 8 of 14 | 1.75 | 0.23 s | 6 fragments, 1.44 s | 0.16 s |

**Loss probability per year (model, exact Markov chain).** Assumptions: holders leave the network independently and
permanently at rate d per day. Every missing fragment is repaired per day with probability 1/R. Correlated failures
such as a power cut or a provider with many nodes are not included.

| Departure per day | Mean repair | 5 of 7 | 5 of 9 | 8 of 14 | 10 of 16 |
|---:|---:|---:|---:|---:|---:|
| 0.1 % | 1 day | 1.3 · 10⁻⁵ | 4.6 · 10⁻¹¹ | 1.2 · 10⁻¹⁵ | 4.1 · 10⁻¹⁵ |
| 0.1 % | 3 days | 2.4 · 10⁻⁴ | 9.4 · 10⁻⁹ | 2.5 · 10⁻¹² | 8.1 · 10⁻¹² |
| 0.5 % | 1 day | 1.6 · 10⁻³ | 1.4 · 10⁻⁷ | 9.5 · 10⁻¹¹ | 3.1 · 10⁻¹⁰ |
| 0.5 % | 3 days | 2.7 · 10⁻² | 2.7 · 10⁻⁵ | 1.7 · 10⁻⁷ | 5.4 · 10⁻⁷ |
| 2 % | 1 day | 9.2 · 10⁻² | 1.4 · 10⁻⁴ | 1.4 · 10⁻⁶ | 4.6 · 10⁻⁶ |
| 2 % | 3 days | 7.1 · 10⁻¹ | 1.9 · 10⁻² | 1.6 · 10⁻³ | 4.8 · 10⁻³ |

**Recommendation:** 8 of 14 as the default for documents. The storage factor is 1.75 instead of 1.4, and the loss risk
is orders of magnitude below 5+2 in every row. At 0.5 % departure per day and 3 days of repair, 5+2 loses about 2.7 %
of files per year, 8 of 14 about 0.00002 %. 5+2 stays as a cheap option for unimportant data. The split is in the
anchor; both run in the same network. 8 of 14 needs at least 14 regions with nodes.

**Payment for repair and retrieval.** The anchor contains three additional conditions. By default 10 % of the fee
flows into a repair reserve. Every successful repair pays the replacement node a fixed amount from this reserve. For
retrieval a price per *checked* fragment applies: a node with a damaged fragment gets nothing. After expiry the owner
gets back the unused reserve and all rounding remainders. Tests check after every epoch and at the end that payouts,
open reserve, escrow and refund together equal exactly the fee. So not a single coin is burned, not even with 0, 2 or
6 failed holders.

**Correlated failures (model).** Because the holders of a file lie in different regions, a region failure costs at
most one fragment. If a share p of all regions is dark at the same time, the file is not retrievable during that time
with the following probability (no data are lost):

| Regions down at the same time | 5 of 7 | 5 of 9 | 8 of 14 | 10 of 16 |
|---:|---:|---:|---:|---:|
| 1 % | 3.4 · 10⁻⁵ | 1.2 · 10⁻⁸ | 3.2 · 10⁻¹¹ | 1.1 · 10⁻¹⁰ |
| 5 % | 3.8 · 10⁻³ | 3.3 · 10⁻⁵ | 2.0 · 10⁻⁶ | 6.0 · 10⁻⁶ |
| 10 % | 2.6 · 10⁻² | 8.9 · 10⁻⁴ | 1.8 · 10⁻⁴ | 5.0 · 10⁻⁴ |

**The more dangerous case is an operator with many nodes that disappears all at once.** This is the Sybil problem in
the storage part. Regions are self-declared, so an operator can have nodes in all "regions". Probability that a file
is lost immediately, i.e. before a repair can take effect:

| Operator share of all nodes | 5 of 7 | 5 of 9 | 8 of 14 | 10 of 16 |
|---:|---:|---:|---:|---:|
| 5 % | 3.8 · 10⁻³ | 3.3 · 10⁻⁵ | 2.0 · 10⁻⁶ | 6.0 · 10⁻⁶ |
| 10 % | 2.6 · 10⁻² | 8.9 · 10⁻⁴ | 1.8 · 10⁻⁴ | 5.0 · 10⁻⁴ |
| 20 % | 1.5 · 10⁻¹ | 2.0 · 10⁻² | 1.2 · 10⁻² | 2.7 · 10⁻² |
| 30 % | 3.5 · 10⁻¹ | 9.9 · 10⁻² | 9.3 · 10⁻² | 1.8 · 10⁻¹ |

From about a 20 % share of a single operator the vault is no longer reliable for important documents, whichever split
is chosen. Countermeasures that work without identities: additionally select holders via the proof-of-space tickets
from section 4, so that nodes without their own plots get no fragments. For important files create two independent
anchors with separate allocation. Network diagnosis as a warning signal, without automatic punishment.

**Command line for the lab** (`tools/v31/vault_cli.py`): `new` creates a paper code. `split` and `join` create the
3-of-5 slips and put them back together. `net-init`, `store`, `list`, `get`, `fail`, `epoch` and `status` run a
simulated network in a local folder. The paper code is entered hidden or passed via `OMUNTA_VAULT_CODE` and never
written to disk. The flow code → slips → back → store → let 6 holders fail → 3 epochs → retrieval bit for bit was
tested. A foreign code sees no documents, a typo is rejected.

**Wallet page "Vault"** (`omunta-wallet`, only with an unlocked wallet): create a vault key and show it as a paper code
(once, printable), split it into t-of-n slips (2 to 4 of 3 to 7) and restore from slips. The page stores nothing. The
key functions are in `src/omunta/research/vault_keys.py` (pure Python, without numpy). Checked with
`tests/v31/test_wallet_vault.py` against the real wallet process and with a browser run (German desktop, English
mobile, no JavaScript errors, no horizontal scrolling).

**Still open:** storing and retrieving via the wallet page. That needs a real vault service in the node; so far there
is only the lab network. A time limit for repairs. The metadata owner, size and time stay visible. A variant with a
changing owner identifier per file is possible, but makes finding files harder. Holder selection via proof-of-space
tickets is not built yet.

## 8. Next steps

* Measure a plot with k = 32 on a home computer and on a Pi: duration, RAM, power.
* Measure compressed plots against the deadline.
* Calibrate cap and floor with real field data on free storage.
* Calibrate the vault's fee curve with field data.
* Combined risk evaluation with the exact Q7 and AGR pattern counts from v0.30 instead of the approximation
  "10 of 28".

## Reproduction

```
pip install -e '.[v31-lab]'
python3 -m pytest -q tests/v31
python3 research/v31/lab.py            # all parts, about 4 minutes on 4 cores
```
