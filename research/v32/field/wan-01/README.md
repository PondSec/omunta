# Private testnet run 01 — service delivery over the Internet

**19 December 2026 UTC · PERF-001c · partial field evidence**

An invited full node reached the private testnet over the Internet. On its
existing service account it delivered three consecutive assignments after seven
misses. It earned 12 test OMT and claimed 2.16. The register advanced while
the external connection was in use. This is the first WAN run documented
for this deployment. The release gates in [TODO.md](../../../../TODO.md) remain open.

## What changed

The participant initially reported a working seed connection and zero
guardian connections. Synchronization alone did not demonstrate delivery.
The operator published separate TCP forwarding paths to all guardians.
The participant then configured outbound contacts pinned to the guardian
P2P identities from the existing genesis. The network and service account
stayed the same. A participant restart overlapped early failures, so the
records cannot establish the exact cause of every miss.

| Slot | Register record | External account | Result |
|---|---|---|---|
| 20–26 | 33, 34, 35, 38, 40–42 | 0 of 7 delivered | Seven consecutive misses, one below removal |
| 27 | 43 | Delivered | Miss counter reset, 4 OMT earned |
| Between 27 and 28 | 44 | Claim | 2.16 OMT claimed, 21 distinct signers |
| 28 | 46 | Delivered | 8 OMT cumulative |
| 29 | 47 | Delivered | 12 OMT cumulative |

The three successes give **3/10** across all assigned tasks. The streak
counter returned to zero. The historical ratio still includes the seven
misses. No guardian qualification or election was demonstrated.

The first delivery and claim preceded the live sampling window. We reconstructed
them from certified records and local ledger effects. The third delivery
occurred during sampling. The service account ended the window with 2.16
claimed, 4.32 available and 5.52 locked. These sum to 12 OMT. The claim
created a coin in the register. We did not inspect the remote wallet or
verify repeated hourly execution.

## Network and observations

- Profile `v32-adaptive-q7`, unaccelerated 300-second slots. The deployment
  script identifies revision `a12a4d4`. Regression tests ran on `dev` at
  `5eebec4`. No remote binary attestation was performed.
- Seven VMs each hosted four guardians. One VM also hosted the seed.
  All seven shared one physical host, one gateway and one public IPv4.
  The seven protocol regions do not represent geographic diversity.
- The local Mac saw 28 guardians and the seed. Each guardian saw the other
  27 guardians, the seed and two participant nodes. The seed saw 28 guardians
  and both participants. The same two non-seed full-node peer IDs appeared
  on all 29 server processes. An outbound-only participant can deliver
  without a direct Mac-to-participant session.
- Two read-only sweeps covered every guardian and the seed. Their heads
  matched the Mac at status steps 47 and 48 respectively. Status step 48
  means record 47 was applied. A record value and a resulting head are
  different fields. All sampled replicas reported local supply conservation
  and no halt. Global coin-history completeness remained unknown.
- Eight TCP connects succeeded from [Check-Host](https://check-host.net/)
  probes at about 21:33 UTC. Two probes each reached the seed and guardian
  paths 0, 13 and 27. Reported connect times ranged from 97.673 to 349.495 ms.
  This small sample tests TCP setup only. It does not measure consensus
  latency or individually test all 28 paths from independent locations.

## Five-minute observation window

From 21:32:28 to 21:37:36 UTC, all 21 polls showed the seed and
28 guardian TCP sessions on the gateway-facing side of the forwarding host.
The same socket tuples were present at each poll. Short interruptions
between polls cannot be excluded. Across the 29 sockets, per-poll median
Linux smoothed RTT ranged from 23.204 to 27.851 ms. The highest per-poll
95th percentile was 117.599 ms (nearest rank). Smoothed estimates can
remain stale on idle connections.

Across those sockets, cumulative counters increased by 49,385,702 bytes
acknowledged toward the client and 23,038,619 bytes received by the proxy.
Linux also counted 1,684,680 retransmitted bytes. Most traffic coincided
with the register transition. These counters include protocol traffic.
They cannot isolate useful fragment bytes, identify a loss location or
establish a sustained bandwidth requirement.

## Evidence and repeat procedure

1. Record the genesis fingerprint and slot duration from the local node.
   Read `/v1/events` while the relevant events are retained. For each assigned
   slot check membership in both assignment and delivery lists. Match the
   registry record and count unique signers via `/v1/registry/step/{k}`.
   [Round evidence](rounds.csv) includes certified record values.
2. Check the claim origin against the same service account and its amount
   of 216,000,000 atoms. All 29 server processes returned record 44 value
   `153e0eb22827429e476d4c4ab19f5a0f7b98ebb5a38b57af81df97bd02793b6c`.
   Use `/v1/service/{op}` to reconcile balances in [samples.csv](samples.csv).
   One OMT equals 100,000,000 atoms.
3. At each server process read loopback `/v1/status`, `/v1/peers` and the
   service account. Compare genesis, head, step, balances and peer sets.
   The [replica observations](replicas.csv) are sequential snapshots.
   Monitor the gateway-facing proxy sockets with `ss -Htin state established`.
   Record only aggregate counts and timing. [TCP samples](tcp.csv) list
   the external probes separately.
4. Run `python3 research/v32/field/wan-01/check.py` from the repository root
   to check the published tables. This checks internal consistency only.
   Repeating the live observations requires authorized node access.
   The repository omits addresses, operator and peer IDs, account labels,
   keys and raw logs. Attribution of the operator to the invited participant
   relies on their report and matching service history. NAT hides the source
   from the proxy, and the ledger does not record an Internet route.

Genesis fingerprint: `626d4b8364b810add815398e659ab94516892a5ffa6103d5593d10a52538635b`
Genesis file SHA-256: `a047db9ae42d53d0ad63a0c7631f266bfc94c386ce5f96aeffebf020545e1eee`

The separate regression command
`PYTHONPATH=src pytest -q tests/v24 tests/v32/test_aq7_profile.py tests/v32/test_aq7_wallet_genesis.py`
passed 56 tests. No running guardian was stopped, restarted or rotated.
The next run needs four independent participants, participant-to-participant
payments, rotation, restart and continued operation after founder exit.
This observation does not establish sustained availability, independent
guardian ownership, PoCC bandwidth or production readiness.
