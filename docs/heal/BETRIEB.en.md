# Omunta Heal · Short operating guide

*English version of [BETRIEB.md](BETRIEB.md). If the two differ, the German file is the reference.*

Applies to the branch `dev-quorum`, private test network, disposable test data only. Nothing here is released for
mainnet or real balances.

## Switching on

The profile is off by default. All guardians of a network must use the same values for `interval` and `budget`,
otherwise no manifest quorum comes about.

```toml
[heal]
enabled = true
interval = 4          # checkpoint every 4 register steps
budget = 0            # b: additional unreliable holders per region (0..2)
audit_seconds = 30    # read and check the node's own fragment
request_timeout = 5.0
repair_rate_mib = 4   # own budget for repair bytes
resume_quarantine = 30
retain = 2            # at least two released checkpoints are kept
```

For the seven sites `tools/field/sites.py install … --heal` writes the section as well. Without `--heal` the
existing configuration stays unchanged. The admin socket stays active on normal Linux hosts. `node.admin_socket =
false` is only meant for disposable experiments in environments without AF_UNIX. There is no admin replacement over
public TCP.

## Checking the state

```bash
curl -s http://127.0.0.1:8645/v1/heal | python -m json.tool
```

| Field | Meaning |
|---|---|
| `heal.latest_step`, `heal.bundles` | newest released checkpoint, number of locally held bundles |
| `heal.own_fragment_step` | checkpoint whose own fragment was last checked or repaired |
| `heal.job` | recovery job (`fetching`, `failed`, `staged`, `swapped`, `done`) |
| `signer_init` | `created` (first journal from the marker) or `resume` |
| `gate.state` | `waiting-for-fresh-quorum`, `catching-up`, `open` or `observer` |
| `signer_blocked`, `signer_locked`, `signer_floor` | reason for the block and floor after a recovery |
| `heal.last_repair` | last repair of the own fragment: `region-copy`, `msr-halves` or `rs-five`, with fetched bytes |
| `heal.probe_ok`, `heal.probe_fail` | remote read probes at other holders of the region |

## Maintenance pause for checkpoints

If the file `heal/hold-checkpoints` exists in the data directory, the node keeps computing its facts but proposes no
checkpoint and co-signs none. Audit, repair and recovery continue. Deleting the file lifts the pause. The probe uses
this in case 7, so that no newer checkpoint overtakes the deliberately damaged one.

## New guardian

`omunta devnet init`, `tools/field/sites.py init` or any other tool that uses `keys.write_key(..., "guardian")`
creates the marker `signer.init` next to `guardian.key`. On first start exactly one journal is created, after
which the marker is used up. A key without a marker is started by the daemon as an observer.

## Restart with intact data (case 1)

Just restart. The gate opens as soon as a fresh double majority of other guardians is reachable, the ledger has
caught up and the journal matches the certified history. In the local experiment this took a few seconds.

## Ledger or fragments lost, journal preserved (case 2)

1. Make sure that the old instance is permanently stopped and that no copy of the key is running elsewhere.
2. Keep `signer.sqlite3`, `keys/` and the configuration. **Never** restore the journal from a backup.
3. Create the declaration in the data directory (key ID from `omunta guardian info` or from the key file):

   ```bash
   cat > "$DATA/signer.fence" <<EOT
   {"key_id": "<guardian-key-id>", "old_instance": "permanently-stopped", "by": "<operator>", "at": "$(date -u +%FT%TZ)"}
   EOT
   chmod 600 "$DATA/signer.fence"
   ```

4. Start the daemon. It queries a fresh quorum, fetches five regions, rebuilds the ledger in isolation, checks it,
   restarts itself, catches up on the rest and opens the gate. `heal.job.state` goes through `fetching` and
   `staged` to `swapped` and then `done`.
5. After opening, a floor for register votes and `resume_quarantine` seconds without coin votes apply.

If `gate.state` stays at `observer`, the reason is in `gate.problems`. Then do not intervene manually; use the
replacement path instead.

## Key or journal lost (case 3)

The node stays an observer, and that is intended. Return only with a new key via the replacement path of the profile
in use. Under `v24-open` and `v24-objective` these are service qualification, application, election and handover.
Destroy the old key afterwards.

## What not to do

- Do not restore a journal from backups and do not create an empty journal.
- Do not create `signer.init` by hand for a key that has already been used. The daemon refuses this anyway as soon
  as the key appears in the certified history.
- Do not set thresholds, budget or interval differently on individual nodes.
- `heal/index.db` may be deleted, the bundles under `heal/bundles/` not without reason.

## Local probe

```bash
export PYTHONPATH="$PWD/src"
export LD_LIBRARY_PATH=...   # only if the system OpenSSL is older than 3.5 (ML-DSA)
python tools/heal/process_probe.py --pairs 0-1 --cases 1,2,3,4,5,6,7 --out research/heal/process/run
python tools/heal/process_probe.py --all-pairs --cases 1,2,3,4,5,6,7 --first-only 3,4,6 --out research/heal/process/all
```

The probe starts 29 local processes on 127.0.0.1 and contacts no outside machines.
