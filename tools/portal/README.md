# WEB-002 · Testnet portal and field check

The [German](../../site/testnet/index.html) and [English](../../site/testnet/en/index.html) guides use the deployed home page theme. The installer pins Core 913ba42. No consensus, wallet, genesis or peer protocol changes are required on existing participants.

## Run on a separate Debian 13 x86-64 VM

Review [join.py](../../site/testnet/join.py) from a trusted checkout. Compare its SHA-256 with the download before running it. The checksum on the download site only detects a mismatch between the two files. Use a regular user with a writable, executable home directory, curl, a systemd user session and Python 3.13. Allow outbound HTTPS and TCP ports 19645 and 19700–19727. The software needs no inbound listener for this test. Peers can see the transport address.

* Run `python3 -I join.py --observe` for foreground verification without service registration. Wait for 31 authenticated contacts if all endpoints are available, a recent slot, and agreement on the register step and head with a second trusted node. Stop with Ctrl+C.
* Run `python3 -I join.py --join` to create a persistent user service and request registration. This publishes a service identity in the shared register. Use the same installer to reuse an observer directory. Back up the entire stopped directory before changes. A user service may stop at logout unless lingering is enabled. Check with `loginctl show-user "$USER" -p Linger`.
* Run `python3 -I ~/.omunta-testnet/join.py --status`. Readiness checks local health and freshness. A peer count alone cannot guarantee an independent view. The admission queue and the guardian election are separate. See [candidacy](../../research/v32/field/wan-03/CANDIDACY.md). No payout policy is set by the installer.
* Stop with `systemctl --user disable --now omunta-testnet`. Stopping does not withdraw an on-chain registration. Missed tasks can lead to inactivity. For an active signer, coordinate handover before stopping. Keep keys, state and signer journal together. Never start a duplicate signer or roll its journal back.

## Collector

Install sample.py as /usr/local/lib/omunta-sample.py, create a system account named omtmetrics with no login and install both systemd units. Supply ORIGIN in a root-only /etc/omunta-sample.env file with the HTTPS origin of a pinned node. Provide the CA and client certificate pair via LoadCredential. The process reads only /v1/status and /v1/txs. The unit needs no wallet database, wallet passphrase or node signing keys. Enable omunta-sample.timer. Do not copy deployment credentials into the repository.

Serve /run/omunta-stats/stats.json as /testnet/stats.json with revalidation, JSON content type, no ETag or timestamp-based conditional responses. Bypass CDN caching. Keep /testnet/genesis.json byte-identical to the existing genesis. Serve join.py as text, never via a script handler. Allow the same origin for connect-src on both testnet pages. No node API route is proxied. The browser only reads numeric counters, a time stamp and a boolean. The sample is marked stale after 180 seconds. A failed request clears values. The last 50 local transactions do not measure throughput or network-wide finality.

## Field log · 20 December 2026

* The live home pages differed from the repository. Preserved the deployed typography, theme, logo and layout in both languages.
* A default HTTP client was refused during setup. Identifying the installer fixed genesis retrieval. A restricted temporary service filesystem prevented loading a native module. A dedicated unprivileged user on Debian 13 launched the node successfully.
* A fresh observer on the second VPS shared its host with a running node. The test used another local API port. The observer reached step 405 from genesis, with 3 seeds, 28 authenticated founding processes and 21 active seats. The existing node and observer agreed on the register head, conserved supply and showed no halt. Peak observer cgroup memory was about 334 MiB. This is a short test, not a sizing guarantee.
* A second clean installation through systemd --user reached step 406 with 31 peers. The harness changed the local port and passed --offline at registration to avoid creating an extra service account. It produced a service registration without broadcasting it. A live admission with this exact installer and 20–50 simultaneous joins remain untested. Both temporary nodes were removed.
* The published sample advanced from step 405 to 406. Chromium at 1360 px and WebKit at 390 px loaded both languages without horizontal overflow. Test stale and unavailable states by intercepting stats.json in a browser test with a timestamp older than 180 seconds and HTTP 503 respectively. The unavailable state must display dashes.
* Reproduce offline checks with `python3 -m pytest -q tests/test_testnet_portal.py tests/v23/test_candidacy.py tests/v24/test_service_pool.py`. The [previous WAN run](../../research/v32/field/wan-03/README.md) records real service registration and failure modes.
