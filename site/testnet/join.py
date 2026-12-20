#!/usr/bin/env python3
"""Omunta research testnet. Run as a regular Debian 13 user, never as root."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile

CHAIN = "626d4b8364b810add815398e659ab94516892a5ffa6103d5593d10a52538635b"
REV = "913ba422f09099ca61c26757a1c4cd1cdeacadab"
GENESIS = "a047db9ae42d53d0ad63a0c7631f266bfc94c386ce5f96aeffebf020545e1eee"
SOURCE = "c681fb32e6b7f386f9f53667e347882af7c455780ed5f316c5487b7d28b6f6f2"
ROOT = Path.home() / ".omunta-testnet"
API = "http://localhost:18645"
SEEDS = [
    "testseed0.omunta.org:19645/bc1abd06465c451f594b61a565c8d011cfe6f4bb8704890fde241460449b8d52",
    "testseed1.omunta.org:19645/40747e33b350802d389dbb18e627586afc67ceae132a7e6ebaa9db3aa25fce0a",
    "testseed2.omunta.org:19645/275f6c820da382d7cf3b097431319643186ac4f16cc448d341ba9fe65c84548b",
]
WHEELS = {
    "a931079504ecc49efed7744c476a5c343a92fabf66dec2db95edb1b2fdc770e2": "https://files.pythonhosted.org/packages/95/95/86342356ff5953b3fb06f7ef7c5bee212d45e770abc7218d451b9148313c/cffi-2.1.1-cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "9dab55f57c74c3cad24c323bacbbd04be4705ba6eb0d92e920b1fc4837ed5079": "https://files.pythonhosted.org/packages/d3/69/2c833a049475e0a3444e94c7d0aca0aa51d166374a449b09e92ac98138de/cryptography-50.0.2-cp311-abi3-manylinux_2_34_x86_64.whl",
    "a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e": "https://files.pythonhosted.org/packages/b6/ae/315bbeee126a769cbde43cf4908acb4b40408d8bf8bbf334dd7368d8dadf/pycparser-3.12-py3-none-any.whl",
}


def fetch(url, dest, digest):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Omunta-Testnet/1"}), timeout=90) as r, dest.open("xb") as f:
        shutil.copyfileobj(r, f)
    with dest.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise SystemExit("Checksum mismatch: " + dest.name)


def contacts(g, key_id):
    import ipaddress
    host = SEEDS[0].split(":")[0]
    addr = socket.gethostbyname(host)
    if not ipaddress.ip_address(addr).is_global:
        raise SystemExit("Bootstrap DNS is not public")
    endpoints = {}
    for a in g["operators"]:
        region = int(a["region"].removeprefix("r"))
        offset = a["endpoint"]["port"] - 19650
        if not (0 <= region < 7 and 0 <= offset < 4):
            raise SystemExit("Unexpected genesis mapping")
        port = 19700 + 4 * region + offset
        endpoints[port] = key_id(a["p2p_key"])
    if len(set(endpoints.values())) != 28:
        raise SystemExit("Guardian keys missing")
    # Keep both groups within the client address book limit. Never dial private genesis hosts.
    return SEEDS + [f"{host if p < 19715 else addr}:{p}/{k}" for p, k in sorted(endpoints.items())]


def install(wallet=False):
    if ROOT.exists() or ROOT.is_symlink():
        raise SystemExit("Existing directory preserved. Use --status or --run.")
    with socket.socket() as probe:
        probe.bind((socket.gethostbyname("localhost"), 18645))
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
        base = Path(tmp)
        stage = base / "node"
        stage.mkdir()
        lib = stage / "lib"
        lib.mkdir()
        print("Checking core, dependencies and genesis…", flush=True)
        fetch("https://omunta.org/testnet/genesis.json", stage/"genesis.json", GENESIS)
        fetch("https://codeload.github.com/PondSec/omunta/tar.gz/"+REV, base/"source", SOURCE)
        prefix = "omunta-"+REV+"/src/"
        with tarfile.open(base/"source") as t:
            for m in t:
                if m.isfile() and m.name.startswith(prefix+"omunta/"):
                    m.name = m.name[len(prefix):]
                    t.extract(m, lib, filter="data")
        for digest, url in WHEELS.items():
            dest = base / digest
            fetch(url, dest, digest)
            with zipfile.ZipFile(dest) as z:
                z.extractall(lib)
        sys.path.insert(0, str(lib))
        from omunta.node.daemon import load_genesis
        from omunta.core.pq import key_id
        g = load_genesis(str(stage/"genesis.json"), CHAIN)
        if wallet:
            stage.rename(ROOT)
            return
        invites = contacts(g, key_id)
        (stage/"node.toml").write_text(f"""[node]
name = "testnet-full"
data_dir = {json.dumps(str(ROOT))}
genesis = "genesis.json"
fingerprint = "{CHAIN}"
[api]
listen_port = 18645
[p2p]
listen = false
allow_private = false
connect_guardians = false
bootstrap = []
outbound_target = 31
invites = {json.dumps(invites)}
""")
        (stage/"keys").mkdir()
        cli(stage, "service", "keygen", "--dir", "keys")
        shutil.copyfile(__file__, stage/"join.py")
        (stage/"observer-install").write_text(REV)
        stage.rename(ROOT)


def env(path):
    return dict(PATH="/usr/bin:/bin", PYTHONPATH=str(path/"lib"),
                OMUNTA_RESEARCH_SEAL_REFS=CHAIN, NO_PROXY="localhost")


def cli(path, *args):
    return json.loads(subprocess.check_output([sys.executable, "-BsP", "-m", "omunta.cli", *args],
                                              cwd=path, env=env(path), timeout=45))


def get(key):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(API+"/v1/"+key, timeout=8) as r:
        return json.load(r)


def synced(s):
    return (s["genesis_fingerprint"] == CHAIN and s["supply"]["conserved"] and not s["halted"]
            and not s["ocgp_transport_blocker"] and s["peers_connected"] >= 3
            and 0 <= s["slot_now"] - s["registry"]["last_slot"] <= 1 and s["step"] > 397)


def run(join):
    proc = subprocess.Popen([sys.executable, "-BsP", "-m", "omunta.node.daemon", "-c", "node.toml"],
                            cwd=ROOT, env=env(ROOT))
    try:
        while proc.poll() is None:
            time.sleep(10)
            if proc.poll() is not None:
                break
            try:
                s = get("status")
                print("Peers", s["peers_connected"], "Step", s["step"], "Ready", synced(s), flush=True)
                if synced(s):
                    if join and not (ROOT/"registered").exists():
                        pool = get("service")
                        sys.path.insert(0,str(ROOT/"lib"))
                        from omunta.cli import _admin
                        local = _admin(str(ROOT), "status")
                        if local["fingerprint"] != CHAIN or local["head"] != s["head"]:
                            continue
                        if not pool["local_operator"] or pool["chain"] != CHAIN:
                            raise SystemExit("Missing service key")
                        if pool["local_operator"] not in pool["active"] + pool["queue"]:
                            if sum(p["role"]=="guardian" for p in get("peers")["connected"]) < 3:
                                continue
                            print("Submitting service registration", flush=True)
                            cli(ROOT, "service", "register", "--keys", "keys", "--api", API,
                                "--chain", CHAIN, "--confirm-chain", CHAIN, "--label", "testnet-full")
                            time.sleep(45)
                            continue
                        (ROOT/"registered").touch()
                    break
            except (OSError, subprocess.SubprocessError) as err:
                print(type(err).__name__, flush=True)
        raise SystemExit(proc.wait())
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()


def main():
    os.umask(0o077)
    if os.getuid()==0 or sys.version_info[:2]!=(3,13) or platform.system()!="Linux" or platform.machine()!="x86_64":
        raise SystemExit("Use a non-root account on Debian 13 x86-64 with Python 3.13.")
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    for action in ("observe", "join", "run", "status"):
        group.add_argument("--"+action, action="store_true")
    group.add_argument("--guardian", choices=["r"+str(i) for i in range(7)])
    a = parser.parse_args()
    if a.observe:
        install()
        run(False)
    elif a.join:
        unit = Path.home()/".config/systemd/user/omunta-testnet.service"
        if unit.exists() or unit.is_symlink():
            raise SystemExit("Existing unit preserved")
        subprocess.run(["systemctl","--user","show-environment"],check=True,stdout=subprocess.DEVNULL)
        if ROOT.exists():
            marker = ROOT/"observer-install"
            if (ROOT.is_symlink() or not marker.is_file() or marker.read_text() != REV
                or (ROOT/"join-requested").exists() or (ROOT/"join.py").read_bytes() != Path(__file__).read_bytes()
                or not all((ROOT/"keys"/(k+".key")).is_file() for k in ("service","payout","p2p"))):
                raise SystemExit("Unrecognised or existing installation preserved")
            with socket.socket() as probe:
                probe.bind((socket.gethostbyname("localhost"), 18645))
        else:
            install()
        (ROOT/"join-requested").touch()
        unit.parent.mkdir(parents=True,exist_ok=True)
        with unit.open("x") as f:
            f.write("""[Unit]
Description=Omunta research testnet
[Service]
WorkingDirectory=%h/.omunta-testnet
ExecStart=/usr/bin/python3 -I %h/.omunta-testnet/join.py --run
Restart=on-failure
RestartSec=30
NoNewPrivileges=yes
UMask=0077
[Install]
WantedBy=default.target
""")
        subprocess.run(["systemctl","--user","daemon-reload"],check=True)
        subprocess.run(["systemctl","--user","enable","--now",unit.name],check=True)
        print("Started. Check with python3 -I ~/.omunta-testnet/join.py --status")
    elif a.run:
        run((ROOT/"join-requested").is_file())
    else:
        sys.path.insert(0,str(ROOT/"lib"))
        from omunta.cli import _admin
        s = get("status")
        pool = get("service")
        if a.guardian:
            if not synced(s) or pool["local_operator"] not in pool["active"]:
                raise SystemExit("Wait for sync and active service")
            result = _admin(str(ROOT),"prepare_candidate",intent=dict(
                chain=CHAIN,service=pool["local_operator"],region=a.guardian))
            if not result.get("restart_required"):
                raise SystemExit("Candidate not prepared. Check eligibility and existing application.")
            print("Back up the whole node directory while stopped, then start the service.")
        else:
            local = _admin(str(ROOT),"status")
            print("Ready",synced(s),"Round",pool["rounds"],"Peers",s["peers_connected"],
                  "Active service",pool["local_operator"] in pool["active"],
                  "Candidate",local.get("candidacy",{}).get("phase","off"))


if __name__ == "__main__":
    main()
