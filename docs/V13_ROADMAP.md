# v13 research gates

These extend, not replace, `V12_ROADMAP.md`. No real-money release.

| ID | Priority | Status / acceptance criteria |
|---|---|---|
| RIOC-001 | P0 | Implemented research-only: signed snapshot, pinned policy, full-roster route conservation, independent path verifier; unit tests and exact small-graph oracle. |
| RIOC-002 | P0 | Implemented research-only: hypothetical min-cut audit and conditional cross-view quorum intersection. Need independent review and larger/real graphs. |
| RIOC-003 | P0 | OPEN: defensible fault assumptions for root selection and meaningful attestations; measure correlated ownership, bribery, delegation and mobile compromise. No automatic root promotion. Objective uniqueness is impossible under the stated pure-transcript model. |
| RIOC-004 | P0 | OPEN: snapshot publication and completeness, conflicting snapshot detection, consistent global or explicitly relative agreement, open application queue and protection against incumbent censorship. Do not use graph pin from candidate as trusted input. |
| RIOC-005 | P0 | OPEN: transparent, deterministic and scalable candidate selection with whole-roster capacity constraints. The current algorithm only checks a fixed candidate roster; greedily accepting each candidate separately is unsound. A new election cannot replace old/new quorum handoff. |
| RIOC-006 | P0 | OPEN: safe rotation of trust roots/committee and historical bootstrap without permanent trust in a founder. Treat historical corruptions cumulatively, prove transitions, retain conflict evidence. A valid new view is not revocation of old certificates. |
| RIOC-007 | P0 | OPEN: live admission and reward integration. Require resolution of RIOC-003 through 006, review of monetary and BFT invariants, safe old-coin migration and public attack testing. Do not award extra money or seats to a RIOC proof. |
| RIOC-008 | P1 | OPEN: authenticated paged graph distribution, anti-DoS, privacy-preserving attestations, root policy management, heterogeneous graph availability, independent implementation, performance and real WAN tests. |
| CAR-001 | P0 | STILL OPEN at the currency level. Current global Guardian registry remains v12 and permissioned. RIOC is a conditional improvement, not trust-free independence. |

Keep ordinary hardware and no mandatory PoW/PoS. If the maintainer wants *objective* permissionless admission, first agree which additional non-copyable/cost-bounded capability or real-world trust assumption is acceptable. If no such assumption is accepted, design for explicitly federated/relative security instead and analyze its implications for fungibility and consensus; do not label it Bitcoin-equivalent.

All previous historical-key, BFT, privacy, P2P, incentives, time-policy, formal-proof and production-engineering gates remain in force. See `V12_ROADMAP.md` and the previous archived releases. No financial or investment claim is implied by these research prototypes.
