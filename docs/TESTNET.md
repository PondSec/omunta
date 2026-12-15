# Local research network: operator guide

**Only test coins.** The current server binds to 127.0.0.1 and refuses remote client URLs. Do not forward ports, expose RPC with a reverse proxy, or use real money. All processes on one machine share an administrator and hardware. Not a real-world decentralized deployment.

## Setup

Install Python >=3.11 and libsodium (Debian/Ubuntu: `sudo apt install python3-venv libsodium-dev`). Create virtual environment; `pip install -e '.[research]'`. On Linux run `c3t doctor`. A failed guarded memory allocation is an actual blocker; don't replace it with an insecure fallback. Disable core dumps, hibernation and memory snapshots before serious experiments. The lab token and wallet key files are plaintext development secrets with restricted permissions.

`c3t policy` prints selected constants; `c3t demo` runs the automatic ten-process smoke test. `python tools/lab_smoke.py` exercises the separate manual operator workflow. Both use temporary directories and do not export private keys.

## Manual ten-process lab

```bash
c3t-lab --dir ./lab init --base-port 17300
for i in {0..9}; do
  c3t-lab --dir ./lab node "$i" > "./lab/node$i.log" 2>&1 &
done
# Inspect logs for startup. Nodes 0–6 witness; 7–9 relay.
c3t-lab --dir ./lab genesis
c3t-lab --dir ./lab mint
c3t-lab --dir ./lab wallets
c3t-lab --dir ./lab summary
```

First round is due at genesis start, second at +300s. The controller rejects an early mint before allocating child keys. Reward outputs are distributed to seven test payout addresses. Use the actual public key returned by `wallets` (64 lowercase hex characters) to pay a recipient, e.g.:

```bash
c3t-lab --dir ./lab pay --wallet 0 --to PUBLIC_KEY_HEX --amount 1.00000000
c3t-lab --dir ./lab summary
c3t-lab --dir ./lab status OBJECT_ID_HEX
c3t-lab --dir ./lab publish
c3t verify ./lab/proof.json --pin "$(cat ./lab/genesis.pin)"
c3t balance ./lab/proof.json --pin "$(cat ./lab/genesis.pin)" --owner PUBLIC_KEY_HEX
```

`pay` picks one sufficient input and returns change; it will not silently attempt multiple inputs. `summary` and `balance` show verified **prefix** data, not a proof of current network balance. `status` uses a nonce challenge against known live seal keys. `publish` sends the independently verifiable proof to three relays. Keep the witness processes alive. The same genesis cannot be recreated from arbitrary new keys.

## Failure handling

A submitted proposal is persisted in `pending.json` before voting. If a call fails after submission, `recover` retries the same proposal or uses a durable commit QC from a witness. Never delete the pending state and generate a different spend just because a request timed out. If a proposal cannot be recovered, inspect logs and the valid proof prefix; no safe emergency reset. `recover` needs the exact body and enough valid signatures, and does not implement autonomous view changes. Python API exposes `change_view` for experiments; a full recovery controller is a backlog item.

In the **legacy v0.8 RAM mode**, a stopped/restarted witness loses *all* its live volatile seal keys. It can re-deliver staged historical receipts under the RAM-loss assumption but cannot re-enroll a lost key. New outputs may be formed with five valid key commitments; those outputs can then tolerate no further loss if exactly five are enrolled. The demo deliberately stops two witnesses before child enrollment. For a fresh valueless experiment use a new directory and new genesis rather than restoring old private state. Never apply this to economic assets.

## Operations limits

- Max 256 complete records in a replay prefix, max 2 MiB per message, 256 live seal keys per witness (including speculative enrollment), max 8 outputs per spend. Relay quota 128 proof objects. Memory/disk/network resources can be exhausted. Bounds are research safety controls, not scalability claims.
- Public-facing TLS, mutual authentication, peer discovery, gossip, persistent active key backend and independent data availability are missing. Do not distribute the lab token publicly. Local `c3t-lab` stores wallet private keys in its directory; use dedicated test keys only.
- There is no autonomous emission scheduler yet: operator calls `mint`. Rounds may be overdue; the target interval is 300 seconds, not guaranteed finalization throughput.
- Tests with separate processes do not simulate independent operators, ASNs or production hardware. A future multi-host test must satisfy P0 in the roadmap first.

## v0.9 durable reference lab

For a fresh lab use `c3t-lab --dir ./lab-v09 init --anchor-root ./separate-anchors` instead of legacy init. Follow the same node/genesis/mint/pay commands with `./lab-v09`. Keep anchor/vault storage independently protected and never restore or copy old anchors or wrapping keys. On an ordinary restart, live keys can be recovered. An acknowledged DB rollback against the current anchor is rejected. `c3t continuity-check --dir ./lab-v09/node0` is an OFFLINE open/reconcile diagnostic (it may complete pending retirement); stop the witness first. No hardware non-exportability or physical erasure is provided. If anchor or vault is lost, do not reset it; use certified handoff with a surviving quorum or start a fresh valueless genesis. See `SECURE_STATE_ENGINE.md`.
