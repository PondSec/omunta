# WAN-003 · Deferred handover at election 24

Private testnet, 21 December 2026 UTC. Baseline
`172b17f5bc28e0ee955bebcd2115a8e0a8ea52c7`. All times UTC.

At 22:42 all 31 monitored processes reported the same register at step 830,
round 480. The register was current but the handover was deferred. Three
of the 27 previously submitted transactions had finalized. In version 3,
56 committed inputs at one gateway all belonged to zero-fee payments. The
commit certificates alone occupied over 6 MiB against a 2 MiB message bound.
No version-3 input had a registry archive reference. A zero fee had excluded
even complete transactions from the local list of proofs to propose.

## Local policy

With the chain-pinned archive option enabled, a proposer can now include a
completed zero-fee transaction containing a current-version input in the
existing registry fees list. The value absorbed is zero. The absorption
counter counts records, including zero-fee records. Every input certificate
is still required. Proposals budget two thirds of the message limit for
whole proofs. A separate local size estimate accounts for repeated claims
in the projected seal. This estimate cannot anticipate all open locks.

When scheduling a coin timer, a lagging signer considers each verified
NEW-VIEW sender at most once. If at least n − flat + 1 such senders are
already at or above a later view, it can persist that view and send its own
report. Reports from different views cannot jointly justify any proposal.
No vote, lock, genesis or certificate rule changed.

## Checks

From the repository root, with the project test dependencies installed:

```sh
export PYTHONPATH="$PWD/src" OMUNTA_PQ_BACKEND=pyca
python3 -m pytest -q tests/v23 tests/v24 tests/v32/test_{coin_window,zero_archive,registry_pacing,wan_recovery,aq7_profile,future_votes,consensus_view}.py tests/v20/test_stabilization.py
make v19-e2e
```

242 tests passed. The separate five-process loopback run passed 30/30.
A synthetic 28-seat fixture built 19-signature certificates for 111 inputs
across 27 payments and recovered all 111 references in a second registry.
It tests proof packing and verification, not WAN throughput. An initial
unit failure exposed a certificate lookup on non-archive zero-fee payments.
The lookup is now scoped to paid or archive transactions.

A separate compatibility run used the baseline ledger module for the
observer and the first three of four founders in the compact zero-fee case
of `test_open_payment_survives_certified_handover`. One updated founder
could propose the four zero-fee completions after 100 paid completions.
The simulated handover and subsequent payment succeeded. All nodes already
supported the archive option. This does not establish compatibility with
clients lacking the archive verifier.

## Field observations and limits

Five managed signers loaded the new code in stages. Two took over three
minutes to replay their databases under load. Their old processes had only
volatile queues. The original signed pending transactions were revalidated
and relayed locally from peers. No transaction was newly signed. Further
restarts were paused. A large proposal at step 833 required multiple views.
At 23:00 a gateway showed nine archived inputs. At step 835 all 31 monitored
processes again agreed on the register. A subsequent gateway read found 14
archived inputs out of 68 current-version decisions. The public view still
indicated an incomplete handover.

A legacy proposer may not collect zero-fee proofs. A new proposer must
participate and be selected. An incomplete transaction cannot yet be
archived this way. The existing per-version prefix bounds of 128 entries
and 24 MiB remain. Individual proofs above the local proposal budget, slow
peers, competing traffic and an oversized seal can still delay progress.
The register can advance while payments or seat transitions wait. A full
WAN handover, backlog clearance and a sustained test remain unverified.

## Late references and mixed deployments

A signed freeze report may arrive before the corresponding completion
is in the certified archive. At proposal time the ledger now looks up the
selected commit claim again. Only an exact archived claim can replace a
full proof. The signed reports, rank selection, verifier, message limit and
quorum rule are unchanged. Seal proposals leave fee batches for a separate
step. Local completion sizes are cached only while pending.

The regression in `tests/v32/test_zero_archive.py` combines 19 signed
reports with disjoint subsets of 111 full proofs, then checks the result
with and without an individual archive entry. An additional synthetic
113-input sizing run used 29 transactions and 28 signed reports. It used
19,459,134 archive bytes and encoded the combined reports and references
in 891,069 bytes, excluding the surrounding proposal. These sizes depend
on the fixture. They do not measure throughput or bound future traffic.

For the private network, upgrade proposers gradually. A peer with the
existing archive verifier can validate the result without a simultaneous
upgrade. Do not mix in peers lacking that verifier. Wait for the same
certified registry head, a live signer where assigned, and conserved
supply before rotating the next voter. A visible seat chart alone does
not certify a handover.
