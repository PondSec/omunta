#!/usr/bin/env python3
"""Build release artifacts: sdist, wheel, CycloneDX SBOM and SHA256SUMS.

    python tools/v19/release.py --out release-artifacts

Nothing is uploaded or published. The output directory is git-ignored.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from importlib import metadata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def component(name, version, license_=None, purl=None, kind="library", hashes=None, desc=None):
    c = {"type": kind, "name": name, "version": version}
    if purl:
        c["purl"] = purl
    if license_:
        c["licenses"] = [{"license": {"id": license_}}] if " " not in license_ else [{"expression": license_}]
    if hashes:
        c["hashes"] = [{"alg": "SHA-256", "content": h} for h in hashes]
    if desc:
        c["description"] = desc
    return c


def dist_version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="release-artifacts")
    ap.add_argument("--from-build", action="store_true", help="inventory an already built wheel and sdist")
    a = ap.parse_args()
    out = os.path.join(ROOT, a.out)
    if a.from_build:
        files = os.listdir(out)
        if sum(f.endswith(".whl") for f in files) != 1 or sum(f.endswith(".tar.gz") for f in files) != 1:
            raise SystemExit("use a directory with exactly one wheel and sdist for this source revision")
    else:
        os.makedirs(out)
        subprocess.run([sys.executable, "-m", "build", "--sdist", "--wheel", "--outdir", out, ROOT], check=True)

    sys.path.insert(0, os.path.join(ROOT, "src"))
    from omunta import __version__
    from omunta.core import pq

    vendored = os.path.join(ROOT, "src/omunta/wallet/static/vendor/qrcode.js")
    comps = [
        component("cryptography", dist_version("cryptography") or "unknown", "Apache-2.0 OR BSD-3-Clause",
                  f"pkg:pypi/cryptography@{dist_version('cryptography')}", desc="ML-DSA/ML-KEM provider (pyca backend), AES-GCM, scrypt, HKDF"),
        component("cffi", dist_version("cffi") or "unknown", "MIT", f"pkg:pypi/cffi@{dist_version('cffi')}"),
        component("pycparser", dist_version("pycparser") or "unknown", "BSD-3-Clause", f"pkg:pypi/pycparser@{dist_version('pycparser')}"),
        component("qrcode-generator", "1.4.4", "MIT", "pkg:npm/qrcode-generator@1.4.4", hashes=[sha256(vendored)],
                  desc="vendored, unmodified, wallet UI"),
        component("OpenSSL", pq.info()["openssl"].split()[1], "Apache-2.0", kind="library",
                  desc="native ML-DSA-65 / ML-KEM-768 (system libcrypto in the Docker image: Debian trixie OpenSSL 3.5)"),
        component("python", sys.version.split()[0], "PSF-2.0", kind="platform"),
        component("python:3.13-slim-trixie", "docker", None, "pkg:docker/library/python@3.13-slim-trixie",
                  kind="container", desc="base image of docker/Dockerfile"),
    ]
    sbom = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
        "metadata": {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     "component": component("omunta", __version__, None, f"pkg:pypi/omunta@{__version__}",
                                            kind="application",
                                            desc="Omunta research private testnet; license not yet chosen"),
                     "properties": [{"name": "omunta:license", "value": "undecided (see LICENSE-DECISION.md)"}]},
        "components": comps,
    }
    with open(os.path.join(out, f"omunta-{__version__}.cdx.json"), "w") as f:
        json.dump(sbom, f, indent=2)
    files = sorted(x for x in os.listdir(out) if x != "SHA256SUMS")
    with open(os.path.join(out, "SHA256SUMS"), "w") as f:
        for x in files:
            f.write(f"{sha256(os.path.join(out, x))}  {x}\n")
    print(open(os.path.join(out, "SHA256SUMS")).read(), end="")


if __name__ == "__main__":
    main()
