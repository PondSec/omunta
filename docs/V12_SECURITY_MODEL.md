# Security model and counterexamples — v12

## Assumptions

- Authenticated genesis pin and honest independent operators in its initial mint roster. No separate founder privilege is present, but a founder-selected malicious roster is possible.
- For every historical authorization roster and relevant input, at most f identities ever equivocate, including copied historical keys and rolled-back state. Honest operators retain durable locks and correct code. This is stronger than "at most f currently compromised."
- ML-DSA-65 unforgeability, SHA3-512 collision resistance, native OpenSSL behavior, correct canonical encoding. No claim of validated crypto module, side-channel immunity, or entire-system quantum safety.
- Eventual delivery and functioning quorum for progress; no universal availability under partitions. Controlled RPC driver and network allowlist. Relays are untrusted as to truth; they may still withhold data or flood resources.
- A direct honest sponsor's trust assertion is meaningful. Neither key possession nor age establishes human independence. Mature sponsor rule is a time/provenance condition only.
- Authentic checkpoint obtained independently when protecting against historical quorum compromise. A checkpoint supplied solely by untrusted peers is not a trust anchor.

## Claims and failures

| Scenario | Status |
|---|---|
| Arbitrary outsiders create many keys | No new seats or emission reward without valid admission |
| <=f compromised old seats alone sponsor applicants | Insufficient sponsor quorum |
| Applicant fakes another seat's index/signature | Rejected by signature and slot binding |
| Reuse old application, redirect payout, swap parent/chain | Rejected |
| Expand roster or replace several seats at once | Rejected in v12 mint path |
| Replace again before 288 finalized mint rounds | Rejected |
| Admit a retired signing/payout key | Rejected by history tags |
| Arbitrary new coin committee outside mint registry | Rejected |
| Old coin migration with wrong owner/target | Rejected |
| Old Guardian operator loses signing key | May stall old coins; no unsafe recovery override |
| Long-term old quorum key theft | Alternative signed registry can be accepted by fresh unanchored verifier; known conflict quarantines/fails closed |
| Majority of human operators controlled by one adversary | Not prevented by key count |
| Incumbent cartel denies all new candidates | Not solved; f+1 withholding can block quorum |
| Honest operators are fooled into endorsing an attacker | Not solved; one new malicious seat can cross bound if f already bad |
| Correlated operator compromise (same host/cloud/person) | Not solved by cryptography |
| Backlog of due mint rounds | Cooldown is finalized-round based, not elapsed wall time |
| Offline authorized seat earns fixed stipend | Present by design; proof of actual service/incentive compatibility remains open |
| DDoS, eclipse, public WAN hardening | Not proven, controlled network only |
| Private transfers | Not provided; encrypted memo only |

The proof of no seat inflation is a state-transition invariant on one accepted registry history. It is not a proof of BFT code across all adversarial schedules and not a proof of Sybil-resistant membership in an open permissionless network.

## Literature and why the remaining problem is real

- J. R. Douceur, *The Sybil Attack*, IPTPS 2002, DOI: https://doi.org/10.1007/3-540-45748-8_24 — independent identities cannot generally be inferred from remote keys without a trusted identification mechanism or restrictive resource assumptions.
- H. Yu et al., *SybilLimit: A Near-Optimal Social Network Defense against Sybil Attacks*, IEEE S&P 2008, https://www.cs.yale.edu/homes/aspnes/pinewiki/attachments/SybilAttack/sybillimit.pdf — bounded attack edges and social graph properties; these assumptions do not automatically hold for IP connectivity.
- A. Lewis-Pye and T. Roughgarden, *Permissionless Consensus*, https://arxiv.org/abs/2304.14701 — formal distinctions and limitations of open participation models.
- E. Budish, A. Lewis-Pye and T. Roughgarden, *The Economic Limits of Permissionless Consensus*, https://arxiv.org/abs/2405.09173 — security includes the economic cost of attack, not only signature validation.
- P. Kuznetsov and A. Tonkikh, *Asynchronous Reconfiguration with Byzantine Failures*, DISC 2020, https://arxiv.org/abs/2005.13499 — reconfiguration and stale committee problems; forward-secure assumptions matter.
- NIST FIPS 204 (ML-DSA), https://csrc.nist.gov/pubs/fips/204/final; FIPS 203 (ML-KEM), https://csrc.nist.gov/pubs/fips/203/final. Standard primitives alone do not establish end-to-end protocol security.

The above literature motivates the constraints; the CAR design is a research engineering choice, not a claimed new theorem from those papers. No proof of novelty or external audit.
