# Starting an isolated Q7 test network (profile `v28-q7`)

*English version of [TESTNETZ.md](TESTNETZ.md). If the two differ, the German file is the reference.*

Only for a **newly created private test network**. Existing networks are not migrated; their profile (and thus their
quorum rule) is in their genesis and stays unchanged. All keys below are locally generated disposable test keys, not
independent operators. No mainnet release.

## 1. Environment

```bash
python3 -m venv .venv-q7
.venv-q7/bin/pip install -c constraints-dev.txt -e '.[test]'
export PYTHONPATH="$PWD/src"
# ML-DSA/ML-KEM: pyca/cryptography 50 or system OpenSSL >= 3.5.
# The historical legacy test part needs OpenSSL 3.5 (LD_LIBRARY_PATH).
```

## 2. Genesis and node directories

Q7 requires exactly seven regions with four seats each:

```bash
.venv-q7/bin/python -m omunta.cli devnet init --dir /tmp/q7net \
    --sizes 4,4,4,4,4,4,4 --profile v28-q7 --round-seconds 15 \
    --full-nodes 1 --p2p-base 29645 --api-base 28645
```

The genesis rejects any other split ("quorum rule q7 needs exactly 7 regions with 4 seats each"). The fingerprint in
the output is the chain ID; the profile `v28-q7` is included in it. Check:

```bash
.venv-q7/bin/python -m omunta.cli genesis verify /tmp/q7net/r0-g0/genesis.json
```

All other parameters match `v26-decentralized` (emission, 54/46 split available/reserve, admission, cohort cap,
election policy). For lab runs without a service history there is
`--qualification-min-rounds 0 --qualification-min-tasks 0`; they are pinned in the genesis and do not belong in a
network with real qualification.

## 3. Starting

One process per node with its own data directory:

```bash
for d in /tmp/q7net/*/; do
  .venv-q7/bin/python -m omunta.node.daemon -c "$d/node.toml" > "$d/node.log" 2>&1 &
done
```

With many nodes on one machine (anti-eclipse limit `max_per_ip`) give each node its own loopback address;
`tools/v28/process_q7.py` shows this in full (28 guardians, 1 full node, TLS P2P).

## 4. Checking

```bash
curl -s http://127.0.0.1:28645/v1/quorum   # quorum_rule q7, min_blocking_keys 8, combined_min_conflict_keys 10
curl -s http://127.0.0.1:28645/v1/status   # step, version, halted
```

With Q7 the explorer shows the rule instead of regional thresholds. The guardian's operator UI shows the reason for
waiting under "handover" (`wait`: no-plan, await-freeze, await-seal, await-ready, with missing votes or
"quorum-capacity-missing").

## 5. Reproducible tests

```bash
# Q7 tests (about 20 min, including 2 network runs from genesis of about 8 min each)
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/v28
# full regression as in the final report
PYTHONPATH=src LD_LIBRARY_PATH=/opt/openssl35/lib python -m pytest -q -p no:cacheprovider tests
# scenario matrix on the network simulator (seeds as in the report)
PYTHONPATH=src python tools/v28/netlab.py --jobs 3 v28-q7:17:222 v26-decentralized:17:222 ...
# 28 real processes
PYTHONPATH=src python tools/v28/process_q7.py --profile v28-q7 --out /tmp/process-q7.json
```

## 6. What this test network is not

No WAN test, no long-running test, no independent operators, no Sybil defence. A network that has already lost its
quorum is not healed automatically: it waits until a quorum of the responsible configuration is reachable again.
There is no emergency election and no lifting of a block after a timeout.
