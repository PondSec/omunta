# WEB-002 · Testnet portal and field check

The [German](../../site/testnet/index.html) and [English](../../site/testnet/en/index.html) guides use the deployed home page theme. The installer pins Core 0c88d0b. No consensus, wallet, genesis or peer protocol changes are required on existing participants.

## Run on a separate Debian 13 x86-64 VM

Review [join.py](../../site/testnet/join.py) from a trusted checkout. Compare its SHA-256 with the download before running it. The checksum on the download site only detects a mismatch between the two files. Use a regular user with a writable, executable home directory, curl, a systemd user session and Python 3.13. Allow outbound HTTPS and TCP ports 19645 and 19700–19727. The software needs no inbound listener for this test. Peers can see the transport address.

* Run `python3 -I join.py --observe` for foreground verification without service registration. Wait for 31 authenticated contacts if all endpoints are available, a recent slot, and agreement on the register step and head with a second trusted node. Stop with Ctrl+C.
* Run `python3 -I join.py --join` to create a persistent user service and request registration. This publishes a service identity in the shared register. Use the same installer to reuse an observer directory. Back up the entire stopped directory before changes. A user service may stop at logout unless lingering is enabled. Check with `loginctl show-user "$USER" -p Linger`.
* Run `python3 -I ~/.omunta-testnet/join.py --status`. Readiness checks local health and freshness. A peer count alone cannot guarantee an independent view. The admission queue and the guardian election are separate. See [candidacy](../../research/v32/field/wan-03/CANDIDACY.md). No payout policy is set by the installer.
* Stop with `systemctl --user disable --now omunta-testnet`. Stopping does not withdraw an on-chain registration. Missed tasks can lead to inactivity. For an active signer, coordinate handover before stopping. Keep keys, state and signer journal together. Never start a duplicate signer or roll its journal back.

## Collector

Install sample.py as /usr/local/lib/omunta-sample.py, create a system account named omtmetrics with no login and install both systemd units. Supply ORIGIN in a root-only /etc/omunta-sample.env file with the HTTPS origin of a pinned node. Provide the CA and client certificate pair via LoadCredential. The process reads only /v1/status and /v1/txs. The unit needs no wallet database, wallet passphrase or node signing keys. Enable omunta-sample.timer. Do not copy deployment credentials into the repository.

Serve /run/omunta-stats/stats.json as /testnet/stats.json with revalidation, JSON content type, no ETag or timestamp-based conditional responses. Bypass CDN caching. Keep /testnet/genesis.json byte-identical to the existing genesis. Serve join.py as text, never via a script handler. Allow the same origin for connect-src on both testnet pages. The monitor only reads numeric counters, a time stamp and a boolean. The sample is marked stale after 180 seconds. A failed request clears values. The last 50 local transactions do not measure throughput or network-wide finality.

## Field log · 20 December 2026

* The live home pages differed from the repository. Preserved the deployed typography, theme, logo and layout in both languages.
* A default HTTP client was refused during setup. Identifying the installer fixed genesis retrieval. A restricted temporary service filesystem prevented loading a native module. A dedicated unprivileged user on Debian 13 launched the node successfully.
* A fresh observer on the second VPS shared its host with a running node. The test used another local API port. The observer reached step 405 from genesis, with 3 seeds, 28 authenticated founding processes and 21 active seats. The existing node and observer agreed on the register head, conserved supply and showed no halt. Peak observer cgroup memory was about 334 MiB. This is a short test, not a sizing guarantee.
* A second clean installation through systemd --user reached step 406 with 31 peers. The harness changed the local port and passed --offline at registration to avoid creating an extra service account. It produced a service registration without broadcasting it. A live admission with this exact installer and 20–50 simultaneous joins remain untested. Both temporary nodes were removed.
* The published sample advanced from step 405 to 406. Chromium at 1360 px and WebKit at 390 px loaded both languages without horizontal overflow. Test stale and unavailable states by intercepting stats.json in a browser test with a timestamp older than 180 seconds and HTTP 503 respectively. The unavailable state must display dashes.
* Reproduce offline checks with `python3 -m pytest -q tests/test_testnet_portal.py tests/v23/test_candidacy.py tests/v24/test_service_pool.py`. The [previous WAN run](../../research/v32/field/wan-03/README.md) records real service registration and failure modes.

## Desktop kit and explorer

Run `python3 tools/portal/package.py /tmp/omunta.zip` at the repository root.
Serve the archive at /testnet/omunta.zip and compare the SHA-256 with both pages.
The Compose project uses separate persistent volumes. Run only the desired service.
The node command registers a service after synchronization. For an observer use
`docker compose run --rm node observe` with the node service stopped. Never run
two processes over the same volume. The wallet command needs no service account.
It verifies the pinned genesis and register locally. Public requests reveal the
queried addresses to the gateway and seed. Local access requires the session link.
No real payments are part of the smoke tests.

Use the same pinned core as the node for the gateway. Install gateway.py and
sample.py in /usr/local/lib/omunta-public and use omunta-public.service.
The existing sample environment supplies the fixed HTTPS origin. Systemd loads
the client credentials. Only the local reverse proxy should reach port 18679.
Route /testnet/api/v1/ to /v1/ there. Drop inbound headers except Content-Type
and Origin, disable access logging, limit bodies to 2 MiB and limit requests
and connections at the edge. Keep peer, control, status and registration APIs
private. Only omunta.org accepts signed testnet transactions. Forward each
payment at most once per request. A timeout requires a status check.
The read filter rejects non-null endpoints, including those in signed records.
A future admission carrying a network endpoint will stop public verification
until a privacy-preserving proof format is available. Never edit signed records.

Serve site/explorer/index.html at the explorer host root with /assets/,
/explorer/, /testnet/stats.json and read-only /testnet/api/v1/ on that origin.
Allow same-origin connect-src. The monitor samples one node. The explorer reads
that node's transaction window, register summaries, supply and coin receipts.
Theme preference is local to each origin and carried in a fragment across links.

Linux x86-64 Compose smoke test used a pinned local genesis fixture due to a
network filter on the test host. Both processes started without a restart.
The UI returned 200 and an unauthenticated API request returned 401.
No peers connected on that host. Desktop OS and ARM64 tests remain open.
Browser tests covered the explorer switch, register step, payment, coin,
owner, both color schemes and both landing pages. An empty POST returned
400 on the relay and 403 on the explorer. No signed payment was broadcast.

Two clean verifier runs reached step 416 at slot 229 with zero lag, one
through the public HTTPS path and one directly through the local gateway.
Both checked a signed transaction and verified its finality certificate.
The first public sync took about six minutes. Run the wallet verifier with
the desktop user agent, pinned network, and an empty verification directory
seeded with the checked genesis. Check sync state, transaction verification
and address pagination without sending a payment.

On a separate Linux host the public ZIP passed its digest check. Its Python
entrypoint ran as an unprivileged observer outside Docker with an alternate
local port. It downloaded genesis, core and dependencies, established 31
contacts and reached Ready True at step 416. The temporary service ran for
91 seconds and peaked at 245.3 MiB. No service account was registered.

## Explorer releases

Run `python3 tools/portal/explorer.py dist`. Upload the generated assets first.
Verify each public response against the staged bytes before atomically switching
the explorer root to dist/explorer/index.html. Revalidate the HTML on each visit
and retain previous assets for open tabs. The CDN previously allowed four hours
of caching for mutable CSS and JavaScript URLs. Each changed file now gets a
new URL. Reload and network switching were checked in WebKit, Chromium and Firefox.

[Genesis](https://explorer.omunta.org/#testnet/genesis) precedes certified
step 0, a service registration. The explorer includes selected fields from the
pinned launch document, checked with omunta.core.genesis.validate. Both the
network fingerprint and the file digest resolve to the genesis view. Keep the
original seat count separate from the live active count. No operator endpoint
or key is included in this view.

### WEB-002 · Detached launch and remote wallet

Reproduce the core download from the merged commit. Serve this one
static file under /testnet/ alongside the ZIP, installer and genesis.

```sh
rev=0c88d0bdb2c2493c58803a3b8cf4632be629b0fc
git archive --format=tar.gz --prefix=omunta-$rev/ "$rev" src/omunta LICENSE >core-0c88d0b.tar.gz
sha256sum core-0c88d0b.tar.gz
```

Check against SOURCE in join.py before publishing. The script downloads
only a pinned core and platform wheels. A new kit does not replace the
library of an existing volume. Use one Compose project per identity.
Run `sh Node.command` on Linux or macOS, or `Node.cmd` on Windows.
The launcher checks the local Docker context, uses detached Compose and
retains a manually stopped service's state until explicitly started.
Docker Desktop needs sign-in startup enabled. On standard Linux hosts
use `sudo systemctl enable --now docker.service`. Monitor free space.
Rotating container logs do not limit register growth.

Run the wallet launcher on the receiving device. Follow the
[separate wallet procedure](https://omunta.org/testnet/en/#payouts).
The operator enters only the checksummed public receive address.
The local payout key signs a versioned destination policy. Restart
the node after confirmation, then inspect `--status`. A claim can
expose the relationship between the operator and that address.
Disabling requests does not revoke a signed claim already in progress.

The 22 December 2026 ARM64 Linux VM check used the ZIP with a
Compose override selecting observer mode to avoid a new registration.
The local HTTPS inspection CA was mounted for that environment only.
The node and wallet started, the wallet link was generated locally,
and after stopping and starting the VM the node container resumed
with the same service key and a new process start time. This tests
Docker engine restart, not a physical desktop login. See
`tests/test_testnet_portal.py` for a disposable signed policy round
trip using the real scheduler and a simulated local admin transport.
