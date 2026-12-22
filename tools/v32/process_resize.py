"""Q7-003a: disposable AQ7 network, signed admission prefix then live daemon handover.

Run from the checkout with python tools/v32/process_resize.py. No external peers.
"""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

from process_aq7 import Net, ROOT, loopback_addresses
from omunta import devnet, keys, snapshot
from omunta.consensus.signer import Signer
from omunta.core import genesis, params, pq
from omunta.core.registry import REGISTRY, step_value
from omunta.ledger import Ledger

sys.path.insert(0, str(Path(ROOT) / "tests/v23"))
from ocgp_world import World


def prepare(root, base):
    world = World((4,) * 7, full=0, tasks=1, profile=params.AQ7_LIVE_PROFILE,
                  cohort_rounds=1, admissions_per_election=16)
    world.genesis = devnet.make_genesis(world.ops, params=world.params, start_unix=int(time.time()) - 219 * 15)
    led = Ledger(world.genesis)
    world.chain, world.reg = led.chain, led.reg
    signers = {}
    seeds = {}
    for operator in world.ops:
        directory = root / operator.seat
        directory.mkdir()
        seeds[operator.seat] = (operator.guardian_seed, operator.p2p_seed)
        signers[operator.seat] = Signer(str(directory / "signer.sqlite3"), operator.guardian_seed, led.chain)

    def commit(body, ready=None):
        cfg = led.config()
        qc = dict(chain=led.chain, obj=REGISTRY, step=body["step"], parent=body["parent"],
                  version=cfg.version, config=cfg.digest, view=0, phase="commit", value=step_value(body))
        qc["sigs"] = [[seat, signer.vote(qc)] for seat, signer in sorted(signers.items())]
        return led._apply_registry(dict(body=body, ready=ready, qc=qc))

    world.apply = commit
    candidates = {}
    try:
        for i in range(84):
            applicant = world.new_applicant(f"r{i % 7}")
            cid = applicant["cid"]
            candidates[cid] = applicant["seeds"]
            change, digest = world.application(applicant)
            world.step(change)
            world.step(dict(kind="admit", app=digest, endorsements=world.endorse(digest, cid)))
        world.until_round(220)
        assert led.reg.resize_phase() == "freeze"
        for seat, _, cid in led.reg.s["ocgp"]["plan"]["changes"]:
            seeds[seat] = candidates[cid]["guardian"], candidates[cid]["p2p"]
        assert len(seeds) == 56
        snap = snapshot.export(led, compact=True)
        msg = snapshot.attestation_message(led.chain, led.reg.step, led.reg.head, *snapshot._digests(snap))
        snap["attestations"] = [[seat, pq.sign(seeds[seat][0], msg)] for seat in sorted(signers)]
        checkpoint = root / "checkpoint.sqlite3"
        Ledger(world.genesis, str(checkpoint), snapshot=snap).close()
    finally:
        for signer in signers.values():
            signer.close()
        led.close()

    with (root / "genesis.json").open("wb") as stream:
        genesis.write_file(world.genesis, stream)
    layout = devnet.layout([8] * 7)
    ips, ports = loopback_addresses(layout, [], base)
    addresses = []
    for _, seat in layout:
        directory = root / seat
        directory.mkdir(exist_ok=True)
        shutil.copyfile(checkpoint, directory / "ledger.sqlite3")
        for kind, seed in zip(("guardian", "p2p"), seeds[seat]):
            keys.write_key(str(directory / "keys" / (kind + ".key")), kind, seed)
        if seat in signers:
            (directory / "keys/signer.init").unlink()
        host, (port, api) = ips[seat], ports[seat]
        # One dial per pair. All links use the regular authenticated transport.
        (directory / "node.toml").write_text(f'''[node]
data_dir = "{directory}"
genesis = "{root / 'genesis.json'}"
fingerprint = "{world.chain}"
name = "{seat}"
[p2p]
listen_host = "{host}"
source_host = "{host}"
listen_port = {port}
allow_loopback = true
allow_private = true
connect_guardians = false
bootstrap = {json.dumps(addresses)}
relay_fanout = 1
[api]
listen_host = "127.0.0.1"
listen_port = {api}
''')
        addresses.append(f"{host}:{port}")
    return [seat for _, seat in layout], ports, snap["step"]


class ResizeNetwork(Net):
    def __init__(self, root, base):
        self.root, self.procs, self.engine_stats = str(root), {}, {}
        self.nodes, self.ports, self.initial = prepare(root, base)

    def height(self, seat):
        db = Path(self.root) / seat / "ledger.sqlite3"
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            return connection.execute("SELECT MAX(step) FROM registry").fetchone()[0] + 1
        finally:
            connection.close()


def run(root, base, timeout):
    net = ResizeNetwork(root, base)
    started = time.monotonic()
    victim = "r0-g0"
    crashed = False
    last = None
    try:
        for seat in net.nodes:
            net.start(seat)
        while time.monotonic() - started < timeout:
            failed = [s for s, p in net.procs.items() if p.poll() is not None]
            if failed:
                raise RuntimeError(f"exited daemons: {failed}")
            progress = [net.height(s) - net.initial for s in net.nodes]
            if (min(progress), max(progress)) != last:
                last = min(progress), max(progress)
                print("certified steps since checkpoint", last, flush=True)
            if not crashed and net.initial < net.height(victim) < net.initial + 3:
                process = net.procs.pop(victim)
                process.kill()
                process.wait()
                net.start(victim)
                crashed = True
                print("restarted", victim, flush=True)
            if min(progress) >= 4:
                assert crashed
                break
            time.sleep(0.5)
        else:
            raise TimeoutError("no post-handover commit on every daemon")
    finally:
        net.stop(*list(net.procs))

    with (root / "genesis.json").open("rb") as stream:
        g = genesis.read_file(stream)
    heads = set()
    for seat in net.nodes:
        led = Ledger(g, str(root / seat / "ledger.sqlite3"))
        try:
            assert led.config().geometry.n == 56 and led.config(0).geometry.n == 28
            assert led.supply()["conserved"] and not led.halted
            heads.add(tuple(led.records[i]["qc"]["value"] for i in range(net.initial, net.initial + 4)))
        finally:
            led.close()
    assert len(heads) == 1
    print(json.dumps(dict(processes=len(net.nodes), steps=4, replay=True, crashed=victim,
                          initial=net.initial, seconds=round(time.monotonic() - started, 1))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=int, default=34000)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="live-aq7-") as directory:
        run(Path(directory), args.base, args.timeout)
