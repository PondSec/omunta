# Independent operator eligibility: experiment and impossibility boundary

## Goal and non-goal

A public key establishes possession of a secret, not the identity or independence of the controller. An adversary can run the exact same protocol as N independent operators on one machine. For any transcript produced by those operators, a single controller given their keys and scheduling can reproduce that transcript (or the same distribution for randomized protocols). A decision based solely on those transcripts cannot distinguish the two worlds. This argument concerns unobservable control, not a proof that all permissionless consensus is impossible. A scarce resource can bound adversarial influence without identifying humans.

## Options

- CAR: incumbent sponsorship with fixed seat count; prevents unilateral seat creation, not collusion or censorship.
- External threshold attestations: eligibility checked without incumbent signatures, but depends on independent external issuers, a canonical uniqueness scheme, and honest enrollment. No mandatory special hardware. The research implementation is in `operator_credentials.py`. This is not integrated into consensus, and grants no seats or rewards.
- Resource-weighted open entry: useful if a verifiable scarce resource is accepted (work, storage, capital); not proof of distinct owners. No resource scheme has been selected because of the design constraints. Renting and concentration need economic analysis.
- Social trust graph: depends on independently meaningful edges and trusted seeds; it does not solve bootstrap or unbounded infiltration.
- Network location/uptime: defense in depth only. Never count them as independent ownership.

## External threshold experiment

Seven separately pinned issuer public keys, five ML-DSA-65 signatures per chain/epoch/operator-tag/candidate-key statement. Candidate signs proof of possession. An issuer must verify a canonical unique operator tag outside this protocol. A snapshot rejects duplicate tags and keys; it does not prove completeness or globally agree on the snapshot. No personal identifying data should be put in a public tag; designing a privacy-preserving interoperable uniqueness credential is future work. The sample tags are synthetic. Issuer governance, revocation, compromise, censorship, and credential sale/delegation are not implemented. Issuer public keys must be independently authenticated; accepting arbitrary issuer keys supplied by a candidate is not secure.

With seven issuers and threshold five, two sets of signatures overlap in at least three issuers. If at most two issuers ever equivocate within a given epoch, and honest issuers durably enforce one key per canonical tag, two conflicting credentials for that tag cannot both be issued. This is a conditional quorum argument, not a guarantee of actual independence; different tags for the same controller break the premise. The example signing helper intentionally does NOT enforce enrollment uniqueness or persistent locks and is NOT an issuer service.

The 15 actual ML-DSA tests cover valid independent eligibility, insufficient signatures, duplicates, tampering, replay, outsider issuer, duplicate tags and two deliberate counterexamples: aliases certified by an issuer quorum and different locally valid snapshots. Passing those negative tests means the limitation was reproduced, not prevented.

## Integration gate

Do not connect eligibility to finality or rewards until an independently reviewed uniqueness/resource model, issuer selection/rotation without incumbent control, anti-censorship publication, globally consistent candidate snapshots, safe committee reconfiguration and historical bootstrap have been established. Even perfect eligibility does not guarantee independent operational control after admission. The current CAR ledger remains permissioned at the Guardian layer; relays remain open.

References: Douceur, The Sybil Attack (2002), https://doi.org/10.1007/3-540-45748-8_24 ; Lewis-Pye and Roughgarden, Permissionless Consensus, https://arxiv.org/abs/2304.14701 ; Budish et al., The Economic Limits of Permissionless Consensus, https://doi.org/10.1137/24M1677514 .
