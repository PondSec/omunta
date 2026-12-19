---
title: "Omunta"
subtitle: "Regional quorums for digital cash without mining and without staking"
author: "Joshua Pond"
date: "Research draft 1.0 · December 2026"
abstract: |
  Omunta is a research project for a digital cash system in which payments are
  finalised by certificates from a known set of equal voting seats instead of
  by proof of work or by coin-weighted stake. Each coin is its own small
  consensus object, so unrelated payments never have to be ordered against
  each other. The seats are grouped into seven regions, and a quorum rule
  called Adaptive Q7 limits how strongly missing votes may concentrate in any
  five regions. For a fixed configuration we prove that two valid quorums
  share seats in at least three regions, and we count exactly which failure
  patterns still allow progress. All signatures are post-quantum (ML-DSA-65).
  The monetary policy is fixed at genesis: no premine, no founder share, no
  sale, a hard cap of 16,816,799.94534540 units, and no coins are ever burned.
  Rewards go to seats and to full nodes that deliver verifiable service, never
  in proportion to coin holdings. The central open problem is stated plainly:
  a signature proves which key voted, not who controls the key. We describe
  Proof of Continuous Capacity, a resource-based admission experiment, and
  the limits of what it can and cannot show. Omunta runs only in private
  laboratory networks. There is no public network, no token and no trading.
---

# 1 Why another design?

A digital signature proves that a key authorised a payment. It does not stop
the same key from signing a second, conflicting payment of the same money. Every
electronic cash system therefore needs a rule by which the recipients agree on
at most one use of each unit.

Bitcoin solves this with a single history secured by proof of work [1]. Its
security rests on the share of global hash power that honest miners control.
That design has held up for more than fifteen years, but it ties security to
energy expenditure and to specialised hardware, and the reward goes to whoever
can afford the most of both. Proof-of-stake systems replace energy with locked
capital. There, influence over consensus grows with the amount of coins a
participant holds.

Omunta explores a third starting point that is older than both: Byzantine
quorum systems [2]. A known set of voting seats signs decisions, and any two
sufficiently large signer sets are guaranteed to overlap in honest members. A
recipient can then check a single certificate and know, under stated
assumptions, that a payment is final. No mining, no stake and no ordering of
unrelated payments are needed.

The price of this approach is well known and is the main subject of this
paper. It moves trust onto the question of **who holds the seats**. Quorum
arithmetic counts keys. It cannot see whether ten keys belong to ten people or
to one. Omunta therefore treats seat admission, rotation and resource
qualification as first-class research problems, and it reports where they
remain unsolved.

## 1.1 Design goals

Omunta is guided by the following goals. The status column shows where the
project actually stands today.

| Goal | Status in December 2026 |
|---|---|
| Finality by certificate, checkable by the recipient | implemented in the lab |
| No proof of work, no proof of stake, no special hardware | holds by construction |
| Voting power never proportional to coin holdings | holds by construction |
| Post-quantum signatures for all votes and coins | implemented (ML-DSA-65) |
| Monetary policy fixed at genesis, no discretionary minting | implemented, tested to the atom |
| Rewards for verifiable service, including for full nodes | implemented in lab profiles, not final |
| Recovery of lost node state from the network | implemented in the lab |
| Open, Sybil-resistant admission of seat holders | **open research problem** |
| Operation by independent operators on separate machines | **not yet tested** |

## 1.2 Minimal governance

Omunta is meant to run with as little governance as possible. There is no
foundation that can change the rules, no on-chain voting by coin holders and no
emergency key. The monetary parameters, the quorum geometry and the protocol
identifier are bound into the genesis fingerprint. A different rule set is a
different network with a different genesis, not an upgrade decided by a
committee. Seats are equal; nobody can buy a heavier vote. What remains as
governance is the admission and replacement of seat holders, and Section 6
shows why that part cannot simply be wished away.

# 2 System overview

Omunta has four kinds of participants.

* **Wallets** hold keys and build payments. Keys never leave the wallet
  process.
* **Guardians** are nodes that hold a registered seat and sign votes. A seat
  is one equal vote. Guardians are grouped into regions.
* **Full nodes** verify and relay everything, store data and can deliver
  stored fragments to others. Holding a copy of the ledger does not grant a
  vote.
* **Explorers** show the verified state of one node in read-only form.

A recipient needs a trusted genesis file and the chain of certified
configurations that follow from it. With these, it can check every certificate
offline.

~~~
          TLS 1.3 + ML-DSA handshake (P2P)
  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌───────────┐
  │ guardian │───│ guardian │───│ guardian │───│ full node │
  └──────────┘   └──────────┘   └──────────┘   └─────┬─────┘
                                     local read API  │
                               ┌──────────────┬──────┴───────┐
                               │    wallet    │   explorer   │
                               │ (keys local) │  (read-only) │
                               └──────────────┴──────────────┘
~~~

The reference implementation is written in Python. The node is `omuntad`;
the command line tool `omunta` handles keys, genesis ceremonies and
administration; `omunta-wallet` and `omunta-explorer` are local web interfaces
bound to `127.0.0.1`.

# 3 Coins and payments

## 3.1 Coins as one-shot consensus objects

A coin consists of an identifier, an owner key identifier, an integer amount
and an origin (`claim`, `tx` or `refund`). A transaction names a set of
distinct input coins $I$, an ordered list of outputs $O$ and a fee $f$. All
amounts are integers of atoms, with $1\ \text{OMT} = 10^8$ atoms. A
transaction is valid only if value is conserved:

$$\sum_{c \in I} v(c) \;=\; f + \sum_{j=1}^{|O|} v(O_j). \tag{1}$$

Each input carries an ML-DSA-65 signature of its owner over the network
identifier and the transaction identifier.

The key idea is that **every coin is decided on its own**. Guardians vote, per
input coin, on which transaction spends it. A coin is a one-shot consensus
object: once a quorum has committed a value for it, no other value can be
committed for the same coin. Payments that touch different coins never have to
be placed in a global order, so they do not compete for space in a common
block.

## 3.2 Deciding an input

For each input, guardians run a view-based protocol in the style of HotStuff
with rotating leaders: a proposal supported by a quorum of view-change
messages, followed by prepare, pre-commit and commit. Every vote binds the
object, step, configuration, view, phase and value. A persistent sign-once and
commit-once journal on every guardian forbids an honest seat from committing
two different values for the same object and step, even across restarts.
Thresholds never drop on timeouts.

## 3.3 Multi-input payments and refunds

A payment with several inputs needs a commit certificate for every input. Only
when all inputs are committed to the same transaction do its outputs come into
existence. If one input is committed to a different transaction, the payment
fails, and every input that was already bound to it is returned to its previous
owner as a new coin of equal value (origin `refund`). Until every decision is
known, a recipient must assume neither success nor refund. In the base profile
a transaction has at most 8 inputs and 16 outputs.

## 3.4 The registry chain

Everything that cannot be expressed as an independent coin decision runs on
one serial **registry chain**: emission rounds, reward accounting, fees, the
recycling pool, membership changes and discipline. Its steps are certified by
the same guardians. Every membership change creates a new registry version and
a new configuration digest. Certificates are always checked against the
version they name, so later changes never invalidate history.

# 4 Regional quorums: Adaptive Q7

## 4.1 Why regions?

A plain two-thirds threshold guarantees that two quorums overlap in enough
seats. It says nothing about *where* the overlap lies. If the overlap may sit
entirely inside one group of machines that fail or are captured together, the
guarantee is weaker in practice than the arithmetic suggests. Omunta therefore
assigns seats to seven regions recorded in the registry and adds a second
condition on how missing votes may be distributed.

A region label is a registry entry, not a proof of geographic separation or of
independent operators. The rule makes a statement about labelled groups of
keys. Whether those groups are truly independent is a separate question
(Section 6).

## 4.2 The rule

The base profile of the reference node uses a simpler dual-floor rule: a flat
supermajority plus a minimum number of regions. Adaptive Q7 is the regional
rule studied in the current research profiles (`v28-q7`, `v32-adaptive-q7`);
at 28 seats Adaptive Q7 is identical to the earlier Q7 rule.

A configuration has seven regions with $n$ seats each, where $n$ is a positive
multiple of four. All parameters are computed from the configuration alone:

$$N = 7n,\qquad T = \left\lfloor \tfrac{2N}{3} \right\rfloor + 1,\qquad F = \left\lfloor \tfrac{3N}{10} \right\rfloor, \tag{2}$$

$$d = \begin{cases} 3 & n = 4\\ \lfloor 2F/5 \rfloor + 1 & n > 4\end{cases},\qquad h = \left\lfloor \tfrac{5d-1}{2} \right\rfloor,\qquad r = n - d + 1. \tag{3}$$

Let $s_i$ be the number of distinct eligible signers from region $i$, let
$m_i = n - s_i$ be the number of missing votes there, and let
$c_i = \min(m_i, d)$ be the capped deficit. Sort the seven capped deficits in
descending order to $c_{(1)} \ge \dots \ge c_{(7)}$. A signer set $Q$ is a
quorum if and only if

$$|Q| = \sum_{i=1}^{7} s_i \ \ge\ T \qquad\text{and}\qquad \sum_{j=1}^{5} c_{(j)} \ \le\ h. \tag{4}$$

The five largest capped deficits maximise the load over all 21 groups of five
regions, so one sort replaces 21 checks. Adding a signer can never violate
either condition. $F$ is used for sizing only and is not a promise about
tolerated faults.

## 4.3 Safety: overlap in at least three regions

**Theorem 1 (overlap).** Two quorums $A$ and $B$ of the same configuration
share at least $2T - N$ seats. In at least three regions they share at least
$r$ seats each.

*Proof.* The global bound follows from $|A \cup B| \le N$. Suppose five regions
each had fewer than $r$ common seats. In each such region at least
$n - r + 1 = d$ votes would be missing across both sets together, so even after
capping $c^A_i + c^B_i \ge d$. Summing over these five regions gives
$5d \le \sum_{i \in G} (c^A_i + c^B_i) \le 2h \le 5d - 1$, a contradiction.
Hence at most four regions can miss the bound. $\square$

For the reference size of 28 seats ($n = 4$) the parameters are
$(T, d, h, r) = (19, 3, 7, 2)$. Any two certificates share at least ten seats.
If at most nine of them can sign conflicting votes, unforged signatures and the
journal rule exclude two different commit values for the same object and step.
This holds within one fixed configuration; a safety proof across configuration
changes requires additional transition rules (Section 6.4).

The rule and its theorems have been checked in three independent ways: an
exhaustive enumeration for $n \le 20$, a separately written reference
implementation in exact fractions, and SMT proofs with Z3 for $n = 4$ and for
all $n \ge 8$ [5].

| $n$ | Seats $N$ | Threshold $T$ | Cap $d$ | Budget $h$ | Regional overlap $r$ | Global overlap $2T-N$ |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 28 | 19 | 3 | 7 | 2 | 10 |
| 8 | 56 | 38 | 7 | 17 | 2 | 20 |
| 20 | 140 | 94 | 17 | 42 | 4 | 48 |
| 44 | 308 | 206 | 37 | 92 | 8 | 104 |
| 120 | 840 | 561 | 101 | 252 | 20 | 282 |

: Table 1. Adaptive Q7 parameters for selected geometries [5].

## 4.4 Liveness: when can the network still decide?

Overlap excludes contradictory decisions. Progress is a different question: do
the reachable seats suffice to form a certificate at all? Consider $n = 4$. If
two whole regions fail, eight votes are missing, the capped deficits sum to
$3 + 3 = 6 \le 7$, and the remaining 20 seats form a quorum. If instead four
regions each miss two votes, the sum is $2+2+2+2 = 8 > 7$. The same number of
reachable seats fails the regional condition. This is a deliberate consequence
of the rule: it can refuse a decision that a plain two-thirds threshold would
allow, because the missing votes are spread in a way that weakens the regional
overlap.

For $k$ missing seats we count all sets of distinguishable seats. A deficit
vector $m$ with $\sum_i m_i = k$ stands for $\prod_i \binom{4}{m_i}$ such sets.
With $A(m)$ the indicator of condition (4), the share of sets that still allow
a quorum is

$$p_k = \binom{28}{k}^{-1} \sum_{\substack{m \in \{0,\dots,4\}^7 \\ \sum_i m_i = k}} A(m) \prod_{i=1}^{7} \binom{4}{m_i}. \tag{5}$$

| Missing seats $k$ | Seat sets | Quorum still possible | $p_k$ |
|---:|---:|---:|---:|
| ≤ 7 | – | all | 100 % |
| 8 | 3,108,105 | 1,386,105 | 44.60 % |
| 9 | 6,906,900 | 932,260 | 13.50 % |
| 10 | 13,123,110 | 0 | 0 % |

: Table 2. Exact count for the fixed configuration 7 × 4.

Up to seven failures the network can always decide. From ten failures on, too
few votes remain globally. In between, the outcome depends on where the
failures are. The percentages assume equally weighted seat sets; if one
provider runs several seats, its outage can favour particular patterns, and an
operational availability cannot be read off this table.

# 5 Cryptography

Omunta does not implement its own cryptographic primitives. It uses the
standardised post-quantum schemes from NIST through native OpenSSL (version 3.5
or later, or a `cryptography` build that exposes them):

* **ML-DSA-65** (FIPS 204) for every signature: coin ownership, guardian votes,
  registry steps and node identities [7].
* **ML-KEM-768** (FIPS 203) combined with key derivation and AES-256-GCM for
  encrypted payment memos [8].
* **TLS 1.3** between peers, with node identity bound to an ML-DSA handshake.
  Transport confidentiality is post-quantum only where OpenSSL offers hybrid
  key-exchange groups.

The node runs a self-test at start-up and refuses to fall back silently to
classical schemes. Each ML-DSA-65 signature is about 3.3 KB. Certificates carry
one signature per signer; there is no cryptographic aggregation. To keep
certificates manageable, a laboratory profile signs a sorted batch of coin
decisions once per seat: for eight decisions with all signatures, this reduces
the encoded size by about 87 % at both 28 and 308 seats [6].

Encrypted memos hide their content, not the transaction graph. Inputs, outputs
and timing remain visible. Omunta makes no anonymity claim.

# 6 Who holds the seats?

## 6.1 The Sybil problem, stated plainly

Signature checks answer which key voted. They do not answer who controls
several keys. Douceur showed that, without a trusted authority, logical
identities cannot in general be mapped to independent participants [3]. Every
safety number in this paper (for example "at most nine conflicting seats")
counts keys, not people or machines. Omunta therefore separates three
quantities in its analysis: the number of seats, the number of operators and
the amount of service that has been proven.

## 6.2 Proof of Continuous Capacity

Proof of Continuous Capacity (PoCC) is Omunta's experiment for tying candidacy
to a scarce physical resource without tying influence to wealth. A candidate
must prove, continuously over a probation period, that it commits **both**
storage and upload bandwidth at the same time. There is no coin deposit and no
vote weight: every qualified unit is one lottery ticket, and a seat drawn from
it is an ordinary equal seat.

With unit sizes $S_0$ for storage and $B_0$ for upload bandwidth, a participant
with storage $S$ and bandwidth $B$ is credited with

$$C(S, B) = \min\!\left(\left\lfloor S / S_0 \right\rfloor,\ \left\lfloor B / B_0 \right\rfloor\right) \tag{6}$$

units per epoch. Splitting fixed, disjoint resources over several keys never
yields more units. The laboratory parameters are $S_0 = 64$ GiB,
$B_0 = 5$ Mbit/s, a probation of 180 epochs and an availability of 98 %,
i.e. at least 177 of 180 days, with a proof in at least one of the last two.

* **Storage** counts only as Chia-style proof-of-space plots whose plot
  identifier is bound to the participant's registered ticket key. Each plot
  identifier counts once per epoch network-wide. Storage used for other
  people's data does not count, because proofs about self-supplied data are
  cheap to fake.
* **Bandwidth** counts only as upload measured in a *simultaneous* probe:
  everyone who declares the same uplink group is probed in the same window, so
  one connection cannot be shown several times in sequence. The chosen probe
  uses a 4-second ramp-up, a 20-second measurement window, 15 MB per unit and a
  30 ‰ tolerance on the group sum. In emulation, over-claiming was limited to
  3.1 %, honest groups reached at least 97.9 % of their units, and Sybil and
  relay groups received none [4].

A time-based bound shows how many lottery tickets a capacity can carry: with a
constant 59 units per day, at most 60 tickets can qualify under the 177-of-180
rule, and at most 59 when the most recent joint measurement is also binding.

PoCC has honest limits that are recorded rather than hidden. A single
uncompressed proof-of-space plot at the minimum size $k = 32$ is about 97.5 GiB,
larger than the 64 GiB unit; the unit size or the proof scheme must still be
decided. The probe measures the path to the verifier, not the participant's own
line, so helpers elsewhere can answer for a prover, and honest verifiers remain
an assumption. Most importantly, a resource formula bounds influence per unit
of resource, not per person. Anyone who rents enough capacity can qualify for
proportionally many tickets. PoCC raises the cost of a Sybil attack; it does
not prove that seat holders are independent.

The optional genesis profile v32-pocc-strict credits the sum of the smallest
strict majority of extrapolated rates divided by the assigned prober count,
rounded down, with missing rates set to zero and no tolerance. At least a
majority must report. With an honest majority measuring disjoint simultaneous
streams, the credited rate cannot exceed their combined throughput.
Three balanced probers need 7.5 Mbit/s for a 5 Mbit/s unit. Withholding can
reduce credit. Strict lottery weight is bounded by both the cutoff and
election qualification, each capped at the last closed epoch. A missed probe
can therefore eliminate a candidate for an epoch. Active mandates continue.
Splitting across admission cohorts can still increase concurrent
seat holdings even when only one seat changes per election.

A separate laboratory model fixes a permutation of capacity units before
mapping them to keys. Four consecutive rows of seven units rotate by one
row per election. Regrouping fixed units under different keys changes no
seat. The experiment permits several seats under common control. With
independently established control groups, the full cycle can be checked
against a seven-seat fault budget. Neither ownership evidence nor a stable
roster follows from PoCC. Predictable rotations allow targeted disruption.
This model is outside consensus.

A separate beacon experiment fixes 1,001 contributions from groups of
four seat pairs in a 28-seat roster when every receipt is present.
A contribution requires eight matching signed storage receipts. A certified
list must contain a group outside each possible coalition of seven seats.
After this cutoff, seven silent seats leave at least one holder per group.
Only the complete ordered opening list determines the output. A missing
opening yields no output. Four early omissions in distinct pairs can
prevent certification. This conditional result assumes private delivery,
durable storage, honest randomness and a unique cutoff. The experiment
has no effect on the deployed commit and reveal rule.

Version 3 combines 13 pairings in one certificate. Each pair within
either half of the roster occurs once. After excluding seven faulty seats
and any seven observers, any 14 remaining seats induce at least 42 pairs
within the halves. Three per pairing would give only 39. Thus at least
one group of four pairs avoids both sets. This assumes independent
secrets and timely inclusion of all honest groups. Full receipts total
about 10 MB. The model checks coverage and recovery. Agreement under
network faults and secure storage remain open.

## 6.3 Limits that no formula removes

Two results from the research notes frame what is achievable.

First, any anonymous scheme with additive weights $w$ must satisfy
$w(x+y) \ge w(x) + w(y)$, or splitting would pay. Then $w(mx) \ge m\,w(x)$,
so no finite cap on the influence of one actor is possible. Neither a per-key
maximum nor square-root weighting escapes this. Bounding a single operator to,
for example, five of 28 seats therefore needs information that the protocol
cannot observe by itself. One proposal is a set of explicit, externally
confirmed statements that certain pairs of seats are not controlled by the same
party; in the pairwise model, 65 such statements are the minimum to cap every
operator at five of 28 seats. This is partially trusted admission, and it is
described as such.

Second, if the old seat holders could be replaced completely by freely chosen
successors, those successors could all belong to one actor. Omunta's notes
therefore study **rotation budgets**: between two checkpoints only a bounded set
of seat positions may change. At 28 seats the unique optimal distribution is
one change per region, and two certificates under the same restriction share at
least three unchanged positions. Such rules limit how quickly control can move,
independent of who owns the new keys.

## 6.4 Admission and rotation today

The genesis-only research profile `v32-pocc-units` accepts unknown ownership.
One qualified ticket with one plot and its own guardian key supplies one
entry in a global draw without replacement. Admission regions and cohorts
do not divide the draw. Each region changes at most one seat. The lottery
checks the same ticket and qualifying capacity at cutoff and election.
Freeze, seal and successor approval install the new keys. An operator with
several qualified units may win several seats. This relinquishes the cohort
cap and gives no independent-operator guarantee. Concentration of capacity
and manipulation of the beacon remain risks.

An offline planner studies a different trust assumption for 28 seats.
An independent process verifies common control and freezes an ordered
list of at least 42 distinct operator groups, each with one nominated
unit and signing key. Each election advances a circular window of 28
groups by seven positions. One seat changes per region. Every group
gets equal time over a full cycle, irrespective of how many credentials
it holds. A missing scheduled nominee stops the plan. This gives up
unconditional filling of vacancies and capacity-proportional selection.
False group labels invalidate the limit. The planner has no consensus role.

In the reference profile, new guardians enter only through certified membership
changes, that is, with the consent of the current quorum, after a probation in
which they prove liveness. Founders are replaced gradually. A model that allows
at most one seat per weekly entry cohort needs at least 307 further weeks to
replace 308 seats from a single starting cohort. That shows diversity of entry
times, not diversity of owners: one operator can apply over many weeks.

A separate study examines a referendum carried by full nodes as an emergency
hand-over mechanism. With 1,000 fixed votes, 667 are needed for a decision and
334 can block it. None of these numbers proves control over the next guardian
committee.

# 7 Monetary policy

All monetary rules are integer arithmetic fixed at genesis.

* **Emission.** The schedule starts at 20 OMT per round of 300 seconds and
  halves every $H = 420{,}420$ rounds, about four years. With the zero-based
  round index $t$ the issuance in atoms is

  $$b_t = \left\lfloor \frac{2 \cdot 10^9}{2^{\lfloor t/H \rfloor}} \right\rfloor, \qquad \sum_{t \ge 0} b_t = 1{,}681{,}679{,}994{,}534{,}540 \text{ atoms}. \tag{7}$$

  The hard cap is therefore 16,816,799.94534540 OMT. There are 31 positive
  reward eras; the last reward is one atom.
* **No premine, no founder share, no sale.** Genesis supply is zero. There is
  no exceptional minting key, no price oracle and no peg.
* **No burning.** Coins are never destroyed. Fees, confiscated reserves and
  unpaid shares stay in the system's accounting.
* **Reserve.** Every credit is split 54 % available and 46 % locked for
  51,840 rounds (180 days). With prior earnings $E$ and a new amount $a$ the
  reserve grows by $\lfloor 46(E+a)/100 \rfloor - \lfloor 46E/100 \rfloor$,
  so the split is exact regardless of how payments are divided. The reserve
  gives no vote, no seat and no selection weight.
* **No Mercy.** A verifiable double-signing proof consists of two valid
  signatures by the same key for different values at the same object and step.
  Once included in a certified registry step, it bans the operator and all its
  keys, moves its locked reserve into the keyless **recycling pool** and frees
  the seat. The pool pays the confiscated amount back out to serving seats over
  103,680 rounds, at most 20 OMT per round. Thresholds do not change.
* **Fees** are absorbed once per completed transaction and paid to active seats
  that prove service in later rounds, with the same 54/46 split.

Conservation of the total supply has been tested to the atom across halvings,
the end of emission, payouts, guardian replacement, recycling, replay and
recovery from checkpoints [9].

The nominal reserve is a deterrent of unknown strength. No attack cost has been
derived from real market prices, and the project makes **no economic security
claim**.

# 8 Rewards for verification

A design goal of Omunta is that people who independently verify the network
with an ordinary computer can earn coins, not only those who hold voting
seats. Merely running a copy of the ledger is not enough, because a copy can be
faked by copying someone else's result. A reward therefore requires verifiable
work.

In the current laboratory profiles, a fixed, genesis-pinned share of each
emission round goes to guardian seats and the rest to **full-node service
tasks**. A registered full node is assigned a custody task, delivers the
requested data, and the delivery is confirmed by a guardian quorum before the
reward is credited. Each assigned account receives at most one share per round;
unearned shares remain unissued rather than being redistributed or burned.
Research profiles compare different splits (for example 60/40 and 70/30); the
final split is not decided.

Fair access is enforced by rotation. In a FIFO rotation profile, one place from
a waiting queue is filled every $I$ certified rounds. A valid registration
after round $u$ with $q$ predecessors is admitted at the latest in round

$$u_{\max} = I\left(\left\lfloor u / I \right\rfloor + q + 1\right). \tag{8}$$

In a 48-round experiment with two places and two tasks per round, the first
reward of two newcomers followed after three and five rounds. Without real
demand for service, the wait for a payment can still be unbounded: the
reward budget is fixed, so more participants share the same amount of real
work.

# 9 Recovery and storage

A node that returns after a failure must answer two questions: are the received
data unchanged, and do they belong to a validly certified state? A hash alone
answers only the first, and only relative to a value already trusted.

Omunta's recovery mechanism ("heal") splits certified snapshots into erasure
coded fragments stored by different guardians. A returning node checks five
fragments against an authenticated directory, reconstructs the file, compares
the digest of the whole file with the certified value and only then replaces
its local state. Fragments that were already verified can be reused after an
interruption.

In a documented run with 29 processes, eight local ledgers were deleted. Each
affected guardian rebuilt its state from five fragments; participation resumed
49.74 seconds after restart, and a common ledger state was reached after 80.72
seconds [6]. This single measurement gives neither a latency quantile nor an
upper time bound.

A related laboratory component, the vault, stores encrypted user files as
fragments across holders. Vault storage is recorded but deliberately does not
count as Sybil-resistant capacity for PoCC.

# 10 Implementation and evidence

The reference implementation is open source under the Apache License 2.0 [10].
It contains the node, wallet, explorer, command line tools, the research
profiles and the tools that regenerate every number in this paper.

* About 1,900 tests run in continuous integration, including end-to-end runs of
  a 4-guardian devnet in Docker. The final regression of the current
  development state passed 1,873 tests with no failures and one skip.
* TLA+ models check the journal and view-change rules; Z3 proofs cover the
  Adaptive Q7 theorems.
* Multi-process laboratory networks with 28 guardians, partitions, restarts and
  ledger loss have been run on single machines.
* Every task, its status and its evidence are tracked in one public list
  (`TODO.md`). Reports state whether a number is proven, measured, modelled or
  unknown.

The project is developed with substantial help from AI coding assistants. Their
instructions are part of the repository (`AGENTS.md`, `CLAUDE.md`). Results are
checked by tests, by independent reference implementations and by scripts that
recompute published numbers; checksums pin the evidence files.

# 11 Limitations

The following problems are open. They are listed here so that nobody has to
discover them.

1. **Operator independence is not established.** A seat is a key. One person
   can hold many seats; region labels are self-declared.
2. **Admission is not trustless.** New guardians need the consent of a current
   quorum. PoCC is a laboratory profile and does not prove independence.
3. **A corrupt quorum can censor.** It can leave out transactions, claims or
   fraud proofs. It cannot forge payments or inflate the supply, but it can
   stall the network.
4. **Historical key compromise.** Keys stolen after retirement can still sign
   old-version votes. The journal and lineage bans limit, but do not remove,
   the damage.
5. **Beyond the conflict bound, safety is lost.** Nodes then halt rather than
   choose, and recovery needs people.
6. **Scale.** The base profile is limited to 64 seats. From about 316 seats a
   complete certificate does not fit into a 2 MiB message frame; a bounded
   evidence format is in progress.
7. **Performance.** Every vote is an ML-DSA verification in Python. The
   normative 300-second rounds leave headroom, but large networks have not been
   measured.
8. **No independent review.** Neither the protocol nor the code has had an
   external security audit or a legal assessment.
9. **No real-world operation.** All results come from laboratory networks with
   disposable keys on machines controlled by the author.

# 12 Status and next steps

Omunta is a private research testnet. There is no public network, no token
sale, no premine, no listing and no promise of value. Test units have no
intended monetary value.

The next milestones are, in order: a bounded evidence format for networks above
64 seats; live reconfiguration and recovery after a halt in the 28-guardian
network; a wide-area measurement of the PoCC bandwidth probe; a decision on the
storage unit; a private run with two and then four independent participants on
separate machines; and long runs of 7 and 30 days. An external security review
and a legal assessment are preconditions for any public test network.

Criticism is the most useful contribution at this stage, in particular of the
Sybil and independence assumptions in Section 6.

# References

[1] S. Nakamoto. *Bitcoin: A Peer-to-Peer Electronic Cash System.* 2008.

[2] D. Malkhi and M. K. Reiter. Byzantine quorum systems. *Distributed Computing* 11, 203–213, 1998. DOI 10.1007/s004460050050.

[3] J. R. Douceur. The Sybil Attack. *Peer-to-Peer Systems (IPTPS 2002)*, LNCS 2429, 251–260, 2002.

[4] Omunta repository. `docs/v32/aq7/POCC.md`, `docs/v32/aq7/RESOURCE_MODEL.md`, `tools/v32/pocc_probe_window.py`.

[5] Omunta repository. `docs/v32/aq7/ADAPTIVE_Q7.md`, `docs/v32/aq7/MATHEMATICAL_PROOFS.md`, `docs/v32/aq7/FORMAL_VERIFICATION.md`, `src/omunta/core/aq7.py`.

[6] Omunta repository. `docs/v32/HEAL_BATCH.md`, `docs/v32/SKALIERUNG.md`.

[7] NIST. *Module-Lattice-Based Digital Signature Standard.* FIPS 204, 2024.

[8] NIST. *Module-Lattice-Based Key-Encapsulation Mechanism Standard.* FIPS 203, 2024.

[9] Omunta repository. `src/omunta/core/params.py`, `docs/v19/PROTOCOL.md` § 9, `TODO.md` (ECON-001b).

[10] Omunta repository. <https://github.com/PondSec/omunta>, `LICENSE`, `KNOWN_LIMITATIONS.md`, `TODO.md`.

*This is a research draft without external peer review. Project measurements are
taken from the linked reports and were not re-run for this paper.*
