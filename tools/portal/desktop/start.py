"""Entrypoint for either independent testnet service."""
import ipaddress
import os
from pathlib import Path
import platform
import runpy
import shutil
import sys
import time
import socket
import urllib.request

import join

ARM = {
    "87e9ce85beb6b328ba370cc6e6aea483c92617b4c95b1d33a49297eb662bfb04": "https://files.pythonhosted.org/packages/71/37/6202e488cc1eb625ea110c292c6bda92823176e023f427d8d5660ce8d632/cryptography-50.0.2-cp311-abi3-manylinux_2_34_aarch64.whl",
    "f16c709686a78c727bbbf059f92b0bf41c6fc60deec706d2dc19f529175a6125": "https://files.pythonhosted.org/packages/37/6f/3b5ce4c3b2192d250f04908f2bfd91ef34552ec8f7716a5d4abdb8d67bb2/cffi-2.1.1-cp313-cp313-manylinux2014_aarch64.manylinux_2_17_aarch64.whl",
}


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class ReadRetries:
    """Retry only reads. A timed-out POST may have reached the seed."""
    def __init__(self, opener):
        self.opener = opener

    def open(self, url, data=None, timeout=15):
        read = isinstance(url, str) and data is None
        for attempt in range(4):
            try:
                return self.opener.open(url, data, timeout=35)
            except OSError as exc:
                if not read or attempt == 3 or getattr(exc, "code", 500) < 500:
                    raise
                time.sleep(2 ** attempt)


def main(mode):
    os.umask(0o077)
    if os.getuid() == 0:
        os.chown("/data", 10001, 10001)
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    wallet = Path("/data/wallet")
    if mode == "link":
        for _ in range(300):
            try:
                with socket.create_connection(("localhost", 8650), timeout=1):
                    token = (wallet/"wallet-ui.token").read_text().strip()
                    if token:
                        print("http://localhost:8650/#token=" + token)
                        return
            except OSError:
                pass
            time.sleep(1)
        raise SystemExit("Wallet unavailable. Check docker compose logs wallet")
    if mode not in ("wallet", "node", "observe"):
        raise SystemExit("Unknown service")
    if platform.machine() == "aarch64":
        join.WHEELS = {**ARM, **{k:v for k,v in join.WHEELS.items() if "py3-none-any" in v}}
    if not join.ROOT.exists():
        join.install(wallet=mode == "wallet")
        # Reload imports after the staging directory was atomically renamed.
        os.execv(sys.executable, [sys.executable, "-Bs", __file__, mode])
    if mode != "wallet":
        join.run(mode == "node")
        return
    verified = wallet/"wallet-verified"
    verified.mkdir(parents=True, exist_ok=True)
    if not (verified/"genesis.json").exists():
        shutil.copyfile(join.ROOT/"genesis.json", verified/"genesis.tmp")
        (verified/"genesis.tmp").replace(verified/"genesis.json")
    os.environ["OMUNTA_RESEARCH_SEAL_REFS"] = join.CHAIN
    sys.path.insert(0, str(join.ROOT/"lib"))
    opener = urllib.request.build_opener(Direct)
    opener.addheaders = [("User-Agent", "Omunta-Testnet/1")]
    urllib.request.install_opener(ReadRetries(opener))
    sys.argv = ["wallet", "--node", "https://omunta.org/testnet/api", "--network", join.CHAIN,
                "--data-dir", str(wallet), "--bind", str(ipaddress.IPv4Address(0)),
                "--unsafe-bind", "--port", "8650"]
    runpy.run_module("omunta.wallet.server", run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1])
