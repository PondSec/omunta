#!/usr/bin/env python3
"""Generate the Docker Compose files of the local devnet.

    python tools/v19/gen_compose.py --sizes 4 > docker-compose.yml
    python tools/v19/gen_compose.py --sizes 4,4,4,4 --full-nodes 2 --context .. > docker/compose.16-guardians.yml

Every node container mounts only its own subdirectory of the ``devnet`` volume
(``volume.subpath``), runs as uid 10001 with a read-only root filesystem, no
capabilities and no-new-privileges. Guardians sit on an internal P2P network
without internet access; only the wallet UI and the explorer are published,
and only on the host's 127.0.0.1.
"""
from __future__ import annotations

import argparse
import sys

import yaml

HARDEN = {
    "read_only": True,
    "cap_drop": ["ALL"],
    "security_opt": ["no-new-privileges:true"],
    "user": "10001:10001",
    "init": True,
    "tmpfs": ["/tmp:size=64m,mode=1777"],
    "pids_limit": 256,
    "logging": {"driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}},
}


def health(url):
    return {"test": ["CMD", "python", "-c", f"import urllib.request; urllib.request.urlopen('{url}', timeout=3)"],
            "interval": "15s", "timeout": "4s", "retries": 4, "start_period": "30s"}


def sub(name, target, ro=False):
    return {"type": "volume", "source": "devnet", "target": target, "read_only": ro, "volume": {"subpath": name}}


def build(sizes, full_nodes, accelerated, context=".", round_seconds=2, *, profile=None, wallets=1):
    seats = [f"r{i}-g{j}" for i, n in enumerate(sizes) for j in range(n)]
    image = "c3t-cash:0.19"
    services = {
        "devnet-init": {
            "build": {"context": context, "dockerfile": "docker/Dockerfile"},
            "image": image, "entrypoint": ["c3t-devnet-init"], "restart": "no",
            "environment": {"C3T_SIZES": ",".join(map(str, sizes)), "C3T_FULL_NODES": str(full_nodes),
                            "C3T_ACCELERATED": "1" if accelerated else "", "C3T_ROUND_SECONDS": f"${{C3T_ROUND_SECONDS:-{round_seconds}}}",
                            "C3T_START_DELAY": "20"},
            "volumes": [{"type": "volume", "source": "devnet", "target": "/devnet"}],
            "network_mode": "none", **HARDEN,
        }
    }
    dep = {"devnet-init": {"condition": "service_completed_successfully"}}
    if profile:
        image = "c3t-cash:0.20-lab"
        services["devnet-init"]["image"] = image
        services["devnet-init"]["environment"].update(C3T_PROFILE=profile, C3T_NETWORK="c3t-v20-compose-lab")
    if profile == "v21-custody":
        image = "c3t-cash:0.21-lab"
        services["devnet-init"]["image"] = image
        services["devnet-init"]["environment"]["C3T_NETWORK"] = "c3t-v21-custody-lab"
    node_common = {"image": image, "restart": "unless-stopped", "depends_on": dep,
                   "command": ["-c", "/var/lib/c3t/node.toml"], "stop_grace_period": "20s",
                   "mem_limit": "512m", "cpus": 1.0, "healthcheck": health("http://127.0.0.1:8645/healthz"), **HARDEN}
    local_proxy = {"NO_PROXY": "full0,127.0.0.1,localhost", "no_proxy": "full0,127.0.0.1,localhost"}
    for s in seats:
        services[s] = {**node_common, "hostname": s, "volumes": [sub(s, "/var/lib/c3t")], "networks": ["p2p"]}
    for j in range(full_nodes):
        n = f"full{j}"
        services[n] = {**node_common, "hostname": n, "volumes": [sub(n, "/var/lib/c3t")], "networks": ["p2p", "api"]}
        if profile:
            services[n].update(mem_limit="192m", cpus=0.5)
        if j == 0:
            # Published ports need a non-internal network; guardians stay on internal networks only.
            services[n]["networks"] = ["p2p", "api", "frontend"]
            services[n]["ports"] = ["127.0.0.1:${C3T_API_PORT:-8645}:8645"]
    services["wallet"] = {
        "image": image, "restart": "unless-stopped", "depends_on": {"full0": {"condition": "service_started"}},
        "entrypoint": ["sh", "-c", 'exec c3t-wallet --data-dir /var/lib/c3t --node http://full0:8645 '
                                   '--network "$$(cat /etc/c3t/fingerprint)" --bind 0.0.0.0 --unsafe-bind '
                                   '--port 8650 --public-port "$${C3T_WALLET_PORT:-8650}"'],
        "environment": {**local_proxy, "C3T_WALLET_PORT": "${C3T_WALLET_PORT:-8650}"},
        "volumes": [sub("wallet", "/var/lib/c3t"), sub("shared", "/etc/c3t", ro=True)],
        "networks": ["api", "frontend"], "ports": ["127.0.0.1:${C3T_WALLET_PORT:-8650}:8650"],
        "mem_limit": "256m", "cpus": 0.5, "healthcheck": health("http://127.0.0.1:8650/"), **HARDEN,
    }
    services["explorer"] = {
        "image": image, "restart": "unless-stopped", "depends_on": {"full0": {"condition": "service_started"}},
        "entrypoint": ["c3t-explorer", "--node", "http://full0:8645", "--bind", "0.0.0.0", "--port", "8660"],
        "environment": local_proxy,
        "networks": ["api", "frontend"], "ports": ["127.0.0.1:${C3T_EXPLORER_PORT:-8660}:8660"],
        "mem_limit": "128m", "cpus": 0.5, "healthcheck": health("http://127.0.0.1:8660/"), **HARDEN,
    }
    if wallets == 2:
        first = services["wallet"]
        second = dict(first, volumes=[sub("wallet-b", "/var/lib/c3t"), sub("shared", "/etc/c3t", ro=True)],
                      ports=["127.0.0.1:${C3T_WALLET_B_PORT:-8651}:8650"],
                      environment={**local_proxy, "C3T_WALLET_PORT": "${C3T_WALLET_B_PORT:-8651}"})
        services["wallet-b"] = second
    return {
        "name": "c3t-v21-lab" if profile == "v21-custody" else "c3t-v20-lab" if profile else "c3t-devnet" if len(seats) <= 4 else f"c3t-devnet-{len(seats)}",
        "services": services,
        "networks": {"p2p": {"internal": True}, "api": {"internal": True}, "frontend": {}},
        "volumes": {"devnet": {}},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="4")
    ap.add_argument("--full-nodes", type=int, default=1)
    ap.add_argument("--context", default=".", help="build context relative to the compose file")
    ap.add_argument("--round-seconds", type=int,
                    help="accelerated round length (default 2 s up to 4 guardians, 8 s above: "
                         "ML-DSA verification of 16 guardians on one small machine needs the headroom)")
    ap.add_argument("--testnet-timing", action="store_true", help="use normative 300 s rounds instead of accelerated")
    ap.add_argument("--profile", choices=["v20-conservative", "v20-experiment", "v21-custody"])
    ap.add_argument("--wallets", type=int, choices=[1, 2], default=1)
    a = ap.parse_args()
    sizes = [int(x) for x in a.sizes.split(",")]
    rs = a.round_seconds or (2 if sum(sizes) <= 4 else 8)
    doc = build(sizes, a.full_nodes, not a.testnet_timing, a.context, rs, profile=a.profile, wallets=a.wallets)
    ctx = "" if a.context == "." else f" --context {a.context}"
    extra = f" --profile {a.profile} --wallets {a.wallets} --round-seconds {rs}" if a.profile else ""
    head = (f"# GENERATED by tools/v19/gen_compose.py --sizes {a.sizes} --full-nodes {a.full_nodes}{ctx}{extra} – do not edit by hand.\n"
            "# Local C3T lab with INSECURE development keys generated inside the volume at first start.\n"
            "# Usage: docker compose up -d --build   (wallet: http://127.0.0.1:8650, explorer: http://127.0.0.1:8660)\n")
    sys.stdout.write(head + yaml.safe_dump(doc, sort_keys=False, width=140))


if __name__ == "__main__":
    main()
