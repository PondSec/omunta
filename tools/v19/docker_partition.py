"""Private five-node Docker partition test. Requires the built omunta:0.19 image."""
import json
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NODES = ["full0", "r0-g0", "r0-g1", "r0-g2", "r0-g3"]
STATUS = """import urllib.request,json
s=json.load(urllib.request.urlopen('http://127.0.0.1:8645/v1/status', timeout=3))
print(json.dumps([s["step"],s["head"],s["peers_connected"]]))"""


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, cwd=ROOT).strip()


def status(container):
    return json.loads(docker("exec", container, "python", "-c", STATUS))


def synced(containers, minimum):
    deadline = time.monotonic() + 75
    with ThreadPoolExecutor(5) as pool:
        while time.monotonic() < deadline:
            time.sleep(2)
            states = list(pool.map(status, containers))
            if (len({head for _, head, _ in states}) == 1 and
                    all(step >= minimum and peers >= 3 for step, _, peers in states)):
                return states[0][:2]
    raise RuntimeError(f"nodes did not converge: {states}")


def main():
    project = "omunta-" + uuid.uuid4().hex[:12]
    compose = ["compose", "-p", project, "-f", "docker-compose.yml"]
    try:
        docker(*compose, "up", "-d", "--no-build", "--wait", "--wait-timeout", "90", *NODES)
        containers = [docker(*compose, "ps", "-q", name) for name in NODES]
        start = synced(containers, 2)
        for cid in containers[-1:-3:-1]:
            docker("network", "disconnect", project + "_p2p", cid)
            time.sleep(14 if cid == containers[-1] else 6)
            if cid == containers[-1]:
                single = status(containers[0])[0]
                if single <= start[0]:
                    raise RuntimeError("no progress with three guardians")
        frozen = status(containers[0])[:2]
        time.sleep(14)
        if status(containers[0])[:2] != frozen:
            raise RuntimeError("head changed below quorum")
        for name, cid in zip(NODES[-2:], containers[-2:]):
            docker("network", "connect", "--alias", name, project + "_p2p", cid)
        end = synced(containers, frozen[0] + 2)
        print(json.dumps(dict(start=start, one_offline=single, two_offline=frozen, recovered=end)))
    finally:
        docker(*compose, "down", "-v", "--timeout", "8")


if __name__ == "__main__":
    main()
