# Proxmox laboratory

Use one Linux VM on the i5-9500 host with about 10–12 GiB RAM and up to 6 vCPU. The Compose file defines 4 Guardians, 28 Full Nodes, 2 wallets and a read-only explorer. Its 15-second rounds and locally generated development keys represent a single accelerated operator. Per-container memory and CPU settings are capacity ceilings. A short cloud run cannot establish the host or Raspberry Pi minimum. Docker Compose needs `volume.subpath` support.

## Install and start

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -c constraints-dev.txt -e '.[test,research]'
python -m pytest -q tests/v19 tests/v20

docker compose -f docker/compose.v20-lab.yml up -d --build
docker compose -f docker/compose.v20-lab.yml ps
curl -fsS http://127.0.0.1:8645/v1/status
c3t rewards status --api http://127.0.0.1:8645
```

On an environment with intercepted TLS, use its trusted CA bundle via the existing BuildKit secret.

```sh
docker build --secret id=pipca,src=/etc/ssl/certs/ca-certificates.crt \
  -f docker/Dockerfile -t c3t-cash:0.20-lab .
docker compose -f docker/compose.v20-lab.yml up -d --no-build
```

## Wallets, payment and proof inspection

Forward only the loopback ports from your Mac. Use the VM host name appropriate to your SSH configuration.

```sh
ssh -N -L 8645:127.0.0.1:8645 -L 8650:127.0.0.1:8650 \
  -L 8651:127.0.0.1:8651 -L 8660:127.0.0.1:8660 user@vm
```

Read each protected session token in the VM for the corresponding URL fragment. Treat these values as local authentication credentials. A Wallet restart issues a new token.

```sh
docker compose -f docker/compose.v20-lab.yml exec -T wallet cat /var/lib/c3t/wallet-ui.token
docker compose -f docker/compose.v20-lab.yml exec -T wallet-b cat /var/lib/c3t/wallet-ui.token
```

Open `http://127.0.0.1:8650/#token=…` and `http://127.0.0.1:8651/#token=…` on your Mac. Create separate wallets and keep each recovery code offline. Copy A's receiving address from **Receive**.

```sh
docker compose -f docker/compose.v20-lab.yml exec -T r0-g0 \
  c3t guardian claim --keys /var/lib/c3t/keys --to "$WALLET_A" --amount 5
```

Wait for the claim balance in A. In **Send**, enter B's address or upload its QR image, review the amount and confirm. Check the transaction's finality in the Wallet or Explorer at `http://127.0.0.1:8660`. The proof page distinguishes locally verified proofs and certified convictions.

```sh
curl -fsS http://127.0.0.1:8645/v1/evidence
curl -fsS http://127.0.0.1:8645/v1/supply
docker compose -f docker/compose.v20-lab.yml restart full0 wallet-b
docker compose -f docker/compose.v20-lab.yml stop
docker compose -f docker/compose.v20-lab.yml start
```

The named volume persists data, keys and genesis across these commands. On resume wait for a certified step and obtain current Wallet tokens. The lab test script uses disposable test passwords with a fresh lab. It can exercise the whole payment path and a targeted restart using Chromium.

```sh
python -m pip install playwright
python tools/v20/browser_lab.py --chromium /usr/bin/chromium --output /tmp/browser-lab.json
python tools/v20/soak.py --minutes 10080 --interval 60 --output /tmp/lab-seven-days.jsonl
```

## Weighted experiment with real certified credits

Run `python tools/v20/weighted_lab.py --output /tmp/weighted-lab.json` in the installed environment. The harness launches four Guardians and one Full Node. It uses locally controlled test keys to attest a scoped delivery, waits until the Full Node observes its certified 54/46 credit, submits its claim and checks conservation. The service attestations are test fixtures and make no claim of independent delivery or hardware.

Create a separate weighted genesis with `c3t devnet init --dir /path/to/weighted-lab --profile v20-weighted-experiment --round-seconds 15 --guardian-weight 20 --guardian-floor 40 --full-task-limit 4 --full-reward-roster roster.json`. The JSON roster is a list of objects with public `service_key` and `payout_key` fields. Genesis pins those keys and the selected weights. The local binary also supports `--reward-model fixed-70-30` for an experimental control with a separate fingerprint. Fetch the assignment with `c3t rewards status`, submit a fully signed delivery with `c3t rewards submit-delivery delivery.json` and inspect the resulting certified budget and operator reserve in the dashboard.
