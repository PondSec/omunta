# Security boundary — relative, not objective independence

## Indistinguishability argument (scoped model)

Assume ordinary copyable software keys, an open digital network, no externally authenticated unique physical identity, no independently verified scarce capability that limits the attacker's influence, and an adversary that may control arbitrary keys and machines. Consider an execution with N honest independent operators. Their programs, initial secrets, random tapes, message schedule and outward behavior induce a transcript T. A single controlling entity with access to the same keys and resources can execute the same N protocol instances with the same schedule and distribution of randomness. It can produce the same T (or identically distributed transcripts). It need not use the same physical machine: it can lease separate machines or instruct different instances. Verification of signatures, fresh challenges, correlations, clock delays or graph edges alone cannot distinguish the two ownership/control hypotheses if all observable inputs match. A test that accepts the independent case based solely on T therefore accepts the colluding case as well. A supposedly one-time software secret can be copied before use.

This is an indistinguishability argument about the stated model, not a proof against every conceivable future physical resource mechanism. It does not claim that all permissionless consensus is impossible. Bitcoin, for instance, weights a scarce resource rather than proving human uniqueness. The analogy with relative motion motivates distinguishing observations from an absolute hidden fact; physics is not a security proof for this protocol.

RIOC does not move the problem to a mandatory new issuer. It makes the remaining assumption local, explicit and measurable *conditional on a signed graph*. Independent owners are not certified. Root identities, trust edges and the assumed fault budget are not inferred from the transcript. The bound is useful precisely because it cannot be amplified merely by adding internal aliases to a fixed adversarial region. It is not an unconditional admission guarantee.

## Threat and evidence table

| Scenario | Expected model result |
|---|---|
| Replay in another chain/epoch/checkpoint, tamper, invalid possession | Reject signed snapshot |
| Duplicate or recycled path/root/relay within one roster | Reject capacity certificate |
| 1500 aliases behind three shared ingress routes at K=3 | At most one supported malicious seat simultaneously under given graph; all 1500 may individually qualify |
| 90% malicious keys, 4-seat model with K=1 and one ingress | At most one bad seat; 3-of-4 static quorum condition holds |
| Same graph with two ingress edges | Two bad seats feasible; no static quorum safety guarantee |
| One process controls every root and candidate key | Valid signatures and a valid allocation; wrong low fault assumption yields conditional result, not independence; deliberately reproduced |
| Two valid but conflicting candidate sets or local policies | Capacity certificates may both verify; no global election or consensus |
| Claimed graph root/policy supplied by malicious applicant | Not an authenticated policy; CLI separates inputs; caller must choose independently |
| Withheld honest edges/candidates | Availability/fairness failure or biased view; no completeness proof |
| Arbitrary many attack edges/compromised roots | Bound can reach full roster; reject any assertion of unconditional safety |
| Mobile corruption and historic key theft | Still open; re-auditing a new snapshot does not revoke old keys |

## Research alternatives and honest trade-offs

1. Federated/local trust: the RIOC route. No permanent global issuer for an assessment; explicit independently selected starting roots. Relative safety can be analyzed and compared, but a globally fungible currency needs shared acceptance and safe handoffs. It is not permissionless equal-power consensus.
2. Verifiable scarce participation resource: potentially open objective entry without a standing issuer, but not a proof of distinct operators. Computation, storage or communication capacity can be bought, rented and concentrated. Protocols must be evaluated for energy, cost, parallelization, grinding and mobile control. The maintainer has not selected or authorized any new resource weighting. Do not sneak in PoW or PoS under a different name.
3. Human/physical/operator attestations: can supply external observations, but depend on uniqueness, nondelegation, privacy, and independently governed enrollment. No issuer or registry may be described as trust-free simply because there are many signers.
4. Pure transcript-only universal independence with arbitrary aliases and no further assumptions: impossible within the scoped argument above. Increasing sample sizes, cryptographic key lengths, peer count or rotation speed does not fix that.

A design decision is required before making the currency's Guardian layer truly permissionless: accept a defensible extra assumption or change the global agreement target. There is no general software proof that an arbitrary number of valid identities correspond to independent controllers. Do not declare CAR-001 closed or promote this module to monetary authority.

## References (related work, not proofs of this implementation)

- J. R. Douceur, *The Sybil Attack* (2002), https://doi.org/10.1007/3-540-45748-8_24 — limits of inferring distinct identities in distributed networks.
- A. Lewis-Pye, T. Roughgarden, *Permissionless Consensus*, https://arxiv.org/abs/2304.14701 — formal permissionless settings and limits, including long-range concerns in particular settings.
- H. Yu et al., *SybilLimit: A Near-Optimal Social Network Defense against Sybil Attacks* (2008), https://ieeexplore.ieee.org/document/4531141/ — topology, attack-edge bounds and mixing assumptions; RIOC is a different deterministic capacity experiment.
- B. Viswanath et al., *An Analysis of Social Network-based Sybil Defenses* (2010), https://research.google/pubs/an-analysis-of-social-network-based-sybil-defenses/ — community structure and attack-link placement limitations.
- D. Mazieres, *The Stellar Consensus Protocol* (2015), https://stellar.org/papers/stellar-consensus-protocol.pdf — federated trust and quorum intersection; does not establish RIOC safety or operator independence.

No claim of patentability, unprecedented invention, proof of personhood, audited cryptography, or production fitness is made. The standard graph arguments and new code require independent review.
