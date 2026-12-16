# v0.21 private lab

Follow the [native installation guide](docs/v21/OPERATOR_GUIDE.md) or
the [Proxmox lab guide](docs/v21/PROXMOX.md). Use a new directory and the
separate v21 Compose project. Keep existing fingerprints and volumes intact.

# Testnet guide – Omunta v0.19 reference

For the v0.20 Proxmox laboratory, see [the laboratory guide](docs/v20/LAB.md).

Three ways to run a network, from quickest to most realistic. Test units have
no intended monetary value.

## 1. Docker devnet on one machine

```sh
docker compose up -d --build          # 4 guardians, 1 full node, wallet, explorer
docker compose ps                     # all services should become "healthy"
docker compose exec -T wallet cat /var/lib/omunta/wallet-ui.token
```

* Wallet: open `http://127.0.0.1:8650/#token=…` using the value from the
  protected wallet token file.
* Explorer: <http://127.0.0.1:8660>, node API: <http://127.0.0.1:8645/v1/status>.
* Profile: accelerated-test, 2 s rounds. The genesis starts about 20 s after
  the init container ran.

Claim a guardian's available credit into your wallet address:

```sh
docker compose exec r0-g0 omunta guardian claim --keys /var/lib/omunta/keys \
    --api http://127.0.0.1:8645 --to omt…
```

Useful: `docker compose exec full0 omunta node status --data-dir /var/lib/omunta`,
`docker compose stop r0-g3` (fault injection), `docker compose down -v`
(delete everything including keys).

16 guardians in 4 regions: `docker compose -f docker/compose.16-guardians.yml up -d --build`
(8 s rounds by default; needs about 4 CPU cores and 3 GB RAM).

Regenerate compose files after changing the generator:
`python tools/v19/gen_compose.py --sizes 4 > docker-compose.yml`.

Behind a TLS-intercepting proxy, pass its CA as a build secret:
`docker build --secret id=pipca,src=ca.crt -f docker/Dockerfile .`.

## 2. Local processes without Docker

```sh
pip install -e '.[test]'
omunta devnet init --dir ./devnet --sizes 4 --accelerated
for n in r0-g0 r0-g1 r0-g2 r0-g3 full0; do omuntad -c devnet/$n/node.toml > devnet/$n.log 2>&1 & done
omunta net status --api http://127.0.0.1:18649
omunta-wallet --data-dir ./w --node http://127.0.0.1:18649 --network "$(omunta genesis verify devnet/full0/genesis.json | python -c 'import json,sys;print(json.load(sys.stdin)["fingerprint"])')"
omunta-explorer --node http://127.0.0.1:18649
```

Ports: P2P 19645+i, API 18645+i (i = node index; full0 is index 4).
The end-to-end acceptance run does all of this automatically:
`python tools/v19/e2e_acceptance.py`.

## 3. Multi-host testnet (one operator per machine)

Each operator, on their own machine:

```sh
omunta keygen --dir ./node/keys                     # guardian, payout, p2p keys (0600)
omunta genesis declare --keys ./node/keys --network omunta-test-1 \
    --seat r0-g0 --region r0 --label "Alice" --endpoint alice.example.org:9645 \
    > alice.declaration.json
```

Exchange only the public `*.declaration.json` files (they contain public keys
and proofs of possession). Agree on seat names, regions, start time and nonce.
Then **every operator** assembles and verifies independently:

```sh
omunta genesis assemble --network omunta-test-1 --profile testnet \
    --start <unix time> --nonce <64 hex agreed together> -o genesis.json *.declaration.json
omunta genesis verify genesis.json      # prints the fingerprint
```

Compare the fingerprint by voice or in person. All must be identical.
Create `./node/node.toml`:

```toml
[node]
data_dir = "/var/lib/omunta"
genesis = "genesis.json"
fingerprint = "<verified fingerprint>"
name = "alice"

[p2p]
listen_host = "0.0.0.0"
listen_port = 9645
advertise_host = "alice.example.org"
advertise_port = 9645

[api]
listen_host = "0.0.0.0"     # inside the container; compose publishes it on 127.0.0.1 only
listen_port = 8645
```

Copy `genesis.json` into `./node/`, make sure `./node` is owned by uid 10001
(`sudo chown -R 10001:10001 node`), open TCP 9645, and start:

```sh
OMUNTA_GENESIS_FINGERPRINT=<fingerprint> docker compose -f docker/compose.guardian.yml up -d
```

Guardian endpoints from genesis are dialed automatically. Full nodes use the
same setup without a `guardian.key` and with `bootstrap = ["host:9645", …]`.

## 4. Operations

* **Status:** `omunta node status --data-dir <dir>` (admin socket),
  `curl 127.0.0.1:8645/v1/status`.
* **Claims:** `omunta guardian claim --keys <dir>/keys --to <address> [--amount X]`.
* **Retire:** `omunta guardian retire --keys …` (the reserve stays locked for the
  liability tail).
* **Apply for a vacant seat:** `omunta guardian apply --keys … --seat … --region … --label …`.
* **Safety halt:** if `/v1/status` shows `halted`, two valid certificates
  conflict. Stop, do not delete data, and compare `/v1/registry/step/<k>` with
  other operators.
* **Never** restore `signer.sqlite3` from backup and never run the same
  guardian key twice.
* **Upgrades:** stop the node (SIGTERM), replace the image or package, start.
  The data directory format is versioned by the protocol tag.
