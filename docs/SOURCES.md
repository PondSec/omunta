# Research sources and scope

Primary references for design choices, not endorsements or proof that C³T Cash is secure or novel. The current implementation and tests are original research artifacts, not implementations of the full cited protocols.

- John R. Douceur, *The Sybil Attack* (2002): https://nymity.ch/sybilhunting/pdf/Douceur2002a.pdf — digital identities do not establish independent operators.
- Andrew Lewis-Pye and Tim Roughgarden, *Byzantine Generals in the Permissionless Setting* (2021): https://arxiv.org/abs/2101.07095 — formal frameworks and limitations on permissionless consensus.
- Haifeng Yu et al., *SybilLimit* (2008): https://dl.comp.nus.edu.sg/handle/1900.100/2822 — graph assumptions and attack edges, not identical to TAP.
- Castro and Liskov, *Practical Byzantine Fault Tolerance* (1999): https://www.usenix.org/conference/osdi-99/practical-byzantine-fault-tolerance — prepare/commit/view-change inspiration; full protocol not implemented.
- Dwork, Lynch, Stockmeyer, *Consensus in the Presence of Partial Synchrony* (1988): https://dspace.mit.edu/entities/publication/108bf327-aff6-414b-a48f-b357a821c48e — network timing assumptions.
- Kuznetsov and Tonkikh, *Asynchronous Reconfiguration with Byzantine Failures* (2020): https://arxiv.org/abs/2005.13499 — dynamic objects and forward-secure signatures; relevant to retirement of old configurations.
- Castro and Liskov, *Proactive Recovery in a Byzantine-Fault-Tolerant System* (2000): https://www.usenix.org/legacy/events/osdi2000/castro/castro_html/ — window-of-vulnerability assumptions for mobile compromise.
- Guerraoui et al., *The consensus number of a cryptocurrency* (2021): https://pmc.ncbi.nlm.nih.gov/articles/PMC8882574/ — independent asset transfers under specified models need not globally agree on every transaction.
- Libsodium, *Secure memory*: https://doc.libsodium.org/doc/memory_management — guarded allocation, memory locking, zeroization, limitations for stack/registers/swap.
- NIST SP 800-88 Rev.2 (2025): https://csrc.nist.gov/pubs/sp/800/88/r2/final — media sanitization terminology and limits; no certification of our software.
- OASIS PKCS #11 v3.1: https://docs.oasis-open.org/pkcs11/pkcs11-spec/v3.1/pkcs11-spec-v3.1.html — candidate interface for hardware object lifecycle, not proof of hardware erase.
- NIST FIPS 204 (2024): https://csrc.nist.gov/pubs/fips/204/final — ML-DSA for future PQ domain; not implemented. Check errata before adopting.
- NIST FIPS 205: https://csrc.nist.gov/pubs/fips/205/final — SLH-DSA alternative for future research.

The first eight references also appear in historical research reports; the v0.8 review checked current libsodium documentation, NIST SP 800-88 Rev.2, NIST FIPS 204, PBFT, Byzantine reconfiguration and permissionless consensus sources. No exhaustive novelty or patent search was performed.

## v0.9 continuity sources

- Parno et al. (2011), Memoir: Practical State Continuity for Protected Modules: https://www.microsoft.com/en-us/research/publication/memoir-practical-state-continuity-for-protected-modules/
- SQLite WAL/FULL and atomic commit: https://www.sqlite.org/pragma.html#pragma_synchronous ; https://www.sqlite.org/atomiccommit.html
- Libsodium XChaCha20-Poly1305 and guarded memory: https://doc.libsodium.org/doc/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction ; https://doc.libsodium.org/doc/memory_management

These sources inform the reference design; no external proof of C³T Cash is asserted.


## v0.15 regional quorum research

- Alpos, Cachin, Tackmann and Zanolini, *Asymmetric distributed trust* (2024): https://link.springer.com/article/10.1007/s00446-024-00469-1 — quorum consistency and availability under explicit failure sets; ARQ is not the full published protocol.
- Martin Florian, Henningsen, Ndolo and Scheuermann, *The sum of its parts: Analysis of federated byzantine agreement systems* (2022): https://link.springer.com/article/10.1007/s00446-022-00430-0 — quorum intersection and fault-aware topology analysis.
- Lewis-Pye and Roughgarden, *Permissionless Consensus*: https://arxiv.org/abs/2304.14701 — differing permissionless settings and impossibility results; do not conflate distinct models.
- Douceur, *The Sybil Attack*: https://doi.org/10.1007/3-540-45748-8_24 — transcript/identity boundary.

No claim of novelty relative to all hierarchical, federated or asymmetric quorum systems. Our explicit two-tier threshold criterion, RIOC cut composition, reference code and counterexample suite are the new repository contributions, not a new unconditional consensus theorem.
