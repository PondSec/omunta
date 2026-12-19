# HEAL-001d · Decision batch in the AQ7 lab

*English version of [HEAL_BATCH.md](HEAL_BATCH.md). If the two differ, the German file is the reference.*

Under the same trusted genesis and checked epoch view, all seats sign the canonical list, sorted by coin, of one to
4096 pairs (coin ID, transaction ID) via its digest. Domain, chain, configuration, epoch, height, head and count are
part of the statement. The import checks every pair, every signature and AQ7. A subset does not match the original
signature.

`python -m pytest -qs tests/v32/test_decision_batch.py` measures eight individually signed lists against one common
list, each with all signatures. Canonical bytes for decisions and signatures, without transaction bodies, transport
and other snapshot data.

| Seats | individually | together |
|---:|---:|---:|
| 28 | 1,486,472 | 186,761 |
| 308 | 16,341,816 | 2,043,679 |

## Manifest from finalized AQ7 state

`finalized_manifest` reads the spent coins and their transaction IDs from the state of the AQ7 lab node after it has
verified the blocks and payments. An AQ7 certificate binds genesis, configuration, epoch, height, head, count and the
ordered digests of all batches. The verifier only outputs the complete list after checking the quorum. Missing,
duplicate, reordered and altered batches are rejected. A test finalizes a signed payment with two inputs and checks
both batches at the same head.

The statement depends on every signer deriving the manifest at the same finalized head from its own state.
`verify_payments` additionally checks the owner signatures and the exact match of all transaction inputs with the
manifest. Every input must match an already checked transaction output or an independently certified payout. The
caller supplies these payouts for the checkpoint. A lab test runs a payment and the onward transfer of its output.

`finalized_checkpoint` produces a complete lab receipt from an AQ7 node with verified block history. The signers bind
the snapshot state, the measurement values needed for continuation and the payouts already issued to the decision
manifest. `restore_checkpoint` checks this receipt with an explicitly given chain and genesis. The receiver checks the
epoch proofs, the checkpoint quorum and the payment bodies including payout origin. Only then does it receive a new
lab replica. With a database path the import installs the checked checkpoint atomically into a fresh SQLite file. On
restart the node checks the checkpoint again and replays later certified blocks. The restored replica can form a
follow-up checkpoint from the checked payment prefix and the new blocks. The lab test compares it with the checkpoint
of a node that processed the entire history. An invalid receipt creates no database, and an existing database is
preserved.

AQ7 finalizes multiple inputs atomically, so this path rejects refund coins. In the existing node a single QC proves
the decision for exactly one input. Refunds and receipts for wallets and peers continue to use these QCs. An AQ7
manifest signature cannot be converted into the individual signatures. For the integration into `omuntad`, transport
of complete receipts and the size comparison of a complete checkpoint remain open.

## SCALE-001h · Transport experiment

The framing experiment also carries native registry COMMIT certificates.
The receiver reassembles 336 signatures, verifies them against the registry
configuration and checks the result with `check_qc`. Native offers and their
parts use a separate domain. The test uses the peer framing codec over loopback
TCP. Integration with `omuntad` routing remains open.

The receiver allows two active downloads per statement and round. A new
source can start after one finishes or is aborted. The memory bound depends
on the size of two certificates even when more guardians offer a copy.

In the native test the receiver retains parts across a disconnect. After
authenticating the same signed offer again, it requests only missing parts.
It rejects a different pin as a retry and verifies the complete certificate
after reassembly.

`python -m pytest -q tests/v32/test_cert_parts.py` checks 336 real signatures. A frame with all signatures fails at
the unchanged 2 MiB limit. Eleven parts of up to 32 entries each fit individually into 256 KiB. The receiver holds at
most ceil(seats / 32) such byte strings plus management data and temporarily decoded signatures. The expected digest
binds configuration, statement, count and all parts in index order. Foreign parts are detected at completion. Even
with a matching digest every signature must still be checked.

In the lab the calling layer chooses the expected statement and round locally. The offering guardian signs the
digest, the count and the context of the transfer. Per admitted source at most one reconstruction with
`ceil(seats / 32)` parts stays open. Abort and the end of the round free the buffer. A renewed fetch of the same
announcement starts with an empty buffer and checks all signatures of the certificate at the end. The TCP lab test
uses the peer frame codec, interrupts a fetch after the first part and reconstructs 336 signatures after
reconnecting. Every response fits under half a standard frame. Integration into the daemon and the complete flow of
peer authentication remain open.

## HEAL-001b · Piece proofs for large files

`omunta.heal.pieces` indexes a file in 256 KiB pieces and retains only
hashes in the Merkle tree. Each proof binds the file size and piece index.
The receiver checks the exact piece length and a logarithmic path against
the expected root. A test verified pieces from a fragment of 65 MiB plus
three bytes without keeping the complete file in memory. A separate layout
binds seven piece roots to the snapshot pin. Layout generation validates the
codec digests in the same pass, and the new layout checker accepts snapshot
metadata up to 256 MiB. The node still uses its existing 64 MiB layout.
Receiving the new format and importing it with bounded memory remain open.

The node uses the same private SQLite candidate for each recovery attempt.
A retry discards the incomplete import and its SQLite sidecar files. Verified
fragment pieces remain in the download directory. On cancellation the node
waits for the import worker to finish before releasing the candidate.

## Ledger restart memory

SQLite replay decodes coin decisions one at a time in stored order. Only
decisions whose input coin is still unknown are kept for later passes. The
snapshot test compares a reopened ledger with full replay and checks that
each decoded record is applied immediately in that fixture. The ledger
still retains its existing coin and certificate indexes.

Recovery releases the first ledger object and the decoded snapshot before independently reopening SQLite. A test checks the release and still compares the resulting state after replay.

SQLite sorts row IDs by sequence and then reads the corresponding certificate
records one at a time. Full certificates stay out of the temporary sort tree.

Three runs per revision used the same 17,022,976-byte SQLite file with
1,024 chained payments and real ML-DSA-65 signatures. All runs reproduced
the same registry head and coin prefix with conserved supply. On this
four-vCPU x86-64 host, median peak RSS fell from 68,244 KiB to 67,712 KiB.
Median reopen time rose from 1.932 s to 2.146 s. Incremental decoding alone,
before the sorter change, had a higher median peak RSS of 69,656 KiB.
These runs reopen one local file in separate Python processes. Larger
datasets and network recovery remain to be measured.

To repeat the measurement, create a fixture with `python tools/heal/replay_memory.py /tmp/heal-fixture --create 1024`. Run the same command without `--create` to measure a reopen. Set `PYTHONPATH` to each revision’s checked-out `src` directory to use the same fixture and measurement tool for both revisions.

[Individual measurements](../../research/v32/heal_replay_memory.json) ·
[Measurement tool](../../tools/heal/replay_memory.py)

## Peak memory during snapshot import

Three runs per revision imported the same 32,406,505-byte legacy snapshot
with 1,024 chained payments and real signatures. Each run created a fresh
ledger, imported the snapshot, reopened SQLite and compared the resulting
states. Every run reached the same head and a 17,051,648-byte ledger.
After releasing the first ledger before replay, median peak RSS fell
from 108,356 to 90,824 KiB. Median duration rose from 9.132 to 10.062 s.
This measures local file import without network retrieval.

To repeat, add `--include-snapshot` when creating the fixture, then run
`python tools/heal/replay_memory.py /tmp/heal-fixture --stage /tmp/heal-before.sqlite`
with a fresh target and the appropriate `PYTHONPATH` for each revision.

[Individual measurements](../../research/v32/heal_snapshot_import_memory.json)

The node checks the limit of 16 simultaneous partial fragments before
allocating a slot for a new fragment. Transfers already in progress can
continue when the limit is reached.

The regular integrity audit discards incomplete fragments after 15
minutes of inactivity. Active writes retain their slots. The partial
file and the slot are released together before the same fragment can
start a new transfer.

On restart the node discards orphaned uploads from its private partial
directory. Recovery pieces in the separate download directory remain
available for the next attempt.

## Write volume during native registry transfer

The existing registry transfer writes each newly received piece directly
to its file offset. It synchronizes the piece before replacing the
persisted piece list. For a 2 MiB record split into eight 256 KiB pieces,
the theoretical data written across seven partial states drops from
14 MiB to 1.75 MiB, plus metadata. The final verification and 2 MiB
protocol limit still apply.

A test alters the disk file after the first write. The next write leaves
the earlier piece untouched. After restarting, the receiver requests the
damaged piece again and reconstructs the complete record.

As soon as the registry advances beyond a record, the node releases the
open fragment transfers and files for that step. On restart it checks
the stored registry cursor before loading any leftover fragments into
memory. This also covers a switch from fragments to ordinary registry pages.

When reopening the spool, the node bounds metadata and fragment reads
by their expected sizes. It validates piece indexes before using them
and retains at most four competing transfers per record. These bounds
also apply after restarting.

After changing peers, native registry transfer requires the same manifest
for pieces already in the spool. A different piece list for the same
object digest leaves the current transfer intact.

The regular integrity audit reads a locally held fragment through a
bounded buffer. It checks the file length and SHA3-384 digest. The test
detects corruption in the already installed file.

For a repair from the same region, the node downloads pieces into a
staging file. After a disconnect it verifies existing pieces against
the layout and fetches missing pieces from another holder. The
repair installs the fragment after checking the complete digest.

When same-region copy and fast MSR repair are unavailable, the node
downloads five full fragments to files. It checks their digests and
reconstructs only the requested fragment. The file codec works on
stripes and checks the expected digest before installation. Tests
cover data and parity fragments for both codes.

Fast MSR repair receives one helper half from each of six regions and
checks the files against their target, length and digest. The codec
rebuilds the target fragment stripe by stripe. A corrupt helper leaves
the previous target intact. Tests compare the result byte for byte with
the reference codec.

Before issuing a storage receipt the holder synchronizes the verified
fragment, installs it atomically, and synchronizes both destination
directories. The same procedure covers local fragments and repaired copies.
