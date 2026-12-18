# Known limitations – Omunta v0.19

Stated plainly, so nobody has to discover them.

## Consensus and governance

1. **Operator independence is not established.** A seat is a key. One person
   can hold many seats; region labels and tags are self-declared. All safety
   numbers (e.g. "6 of 16") count keys, not people or machines.
2. **Admission is not trustless.** New guardians enter only through
   certified membership changes, i.e. with the consent of a current quorum.
   There is no open, Sybil-proof admission.
3. **A corrupt quorum can censor.** Transactions, claims or fraud proofs can
   be left out. Voters check for censorship of items they know about, but a
   quorum that agrees to censor is not stopped.
4. **Historical key compromise.** Keys stolen after they were retired or
   rotated can still sign old-version votes. Commit-once and lineage bans
   limit damage, but a safety halt can still be triggered.
5. **Beyond the conflict bound safety is lost.** With ≥ `min_conflict_keys`
   Byzantine keys conflicting certificates are possible; nodes halt rather
   than choose, and recovery needs people.
6. **Liveness needs a quorum.** In the 4-seat devnet two failed guardians
   stop the network (measured). In the 16/4 reference, 4 well-placed failures
   can block it (`min_blocking_keys = 4`), although losing a whole region is
   tolerated (measured).
7. **No economic security claim.** No attack cost is computed from real
   prices. The 46 % reserve is a deterrent of unknown strength.

## Performance

8. Python implementation; every vote is an ML-DSA verification. On a 4-core
   machine, 16 guardians plus 2 full nodes need ≥ 8 s rounds (2 s rounds fall
   behind, measured). The normative 300 s rounds leave large headroom.
9. Certificates carry one signature per signer (≈ 3.3 KB each); no aggregation.
10. Full nodes keep the whole registry history; no pruning or snapshots.

## Software

11. Only one transaction per coin decision; multi-input payments are limited
    to 8 inputs and are atomic by the refund rule, not by a cross-coin commit.
12. The wallet trusts the node for *availability* (it can hide coins or
    spends) but not for origin or finality.
13. The P2P TLS certificate is classical Ed25519 (identity comes from ML-DSA);
    confidentiality is post-quantum only with OpenSSL ≥ 3.5 hybrid groups.
14. No pinned dependency hashes for the Python packages; the Docker image
    uses Debian's OpenSSL. No reproducible builds.
15. The GitHub Actions workflow runs green; the GitLab CI configuration has
    not been run (no GitLab instance available).
16. The v0.18 suite was run without libsodium (80 failures/errors from that);
    it was not re-run with libsodium installed.
17. amd64 images were run and tested; arm64 images are built in CI but were never run.

## Legal

18. The code is licensed under Apache-2.0 (RELEASE-001f). The name, trademarks
    and the legal status in Germany and the EU have not been reviewed
    (RELEASE-001e).
