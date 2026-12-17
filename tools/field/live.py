"""Private, disposable local TLS devnet. Run from the repository root."""

import subprocess, json, sys, tempfile, time, os, signal
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v19"))
from e2e_acceptance import Net, Wallet, claim


def run(root, regions):
    t = time.monotonic()

    def log(**kw):
        print(
            json.dumps(dict(elapsed=round(time.monotonic() - t, 2), **kw)), flush=True
        )

    net = Net(root)
    out = json.loads(
        net.cli(
            "devnet",
            "init",
            "--dir",
            net.dir,
            "--sizes",
            ",".join(["4"] * regions),
            "--accelerated",
            "--delay",
            "12",
            "--round-seconds",
            "8",
            "--p2p-base",
            str(net.p2p),
            "--api-base",
            str(net.api),
        ).stdout
    )
    net.names = out["nodes"]
    for name in net.names:
        f = Path(net.dir) / name / "node.toml"
        f.write_text(
            f.read_text()
            .replace("[node]", "[node]\nadmin_socket = false")
            .replace("[p2p]", "[p2p]\nallow_loopback = true\nmax_per_ip = 40")
        )
    net.fp = out["fingerprint"]
    c = SimpleNamespace(net=net)
    lost = [
        n
        for n in net.names
        if n.startswith(("r0-", "r1-") if regions >= 7 else ("r0-",))
    ]
    try:
        for name in net.names:
            net.start(name)
        log(started=len(net.names), regions=regions)
        a, b = Wallet(net, "a"), Wallet(net, "b")
        for w in [a, b]:
            w.run("create")

        def common(phase):
            nodes = list(net.procs)
            st = [net.status(n) for n in nodes]
            k = min(x["step"] for x in st)
            assert k > 0 and all(net.get(n, "/v1/supply")["conserved"] for n in nodes)
            values = {
                net.get(n, f"/v1/registry/step/{k-1}")["record"]["qc"]["value"]
                for n in nodes
            }
            assert len(values) == 1
            log(
                phase=phase,
                live=len(nodes),
                common_step=k,
                min_peers=min(x["peers_connected"] for x in st),
                conserved=True,
                common_value=values.pop(),
            )

        for i in range(24):
            time.sleep(4)
            st = net.status("full0")
            log(step=st["step"], peers=st["peers_connected"])
            if st["step"] >= 2:
                break
        assert net.step() >= 2
        common("ready")
        assert claim(c, "r3-g1", a.address(), "0.1")["accepted"]
        net.wait(lambda: a.balance()[0] == 10000000, 100, what="credit")
        for n in lost:
            net.kill(n)
        log(stopped=lost)

        def pay(w, dest, amount):
            output = w.run(
                "send", "--to", dest.address(), "--amount", amount, "--yes"
            ).stdout
            tx = json.loads(output.split("\n", 1)[1])["txid"]
            net.wait(
                lambda: any(
                    x.get("txid") == tx and x["status"] == "finalized"
                    for x in json.loads(w.run("history").stdout)
                ),
                100,
                every=2,
                what="wallet finality",
            )
            log(finalized=tx, live=len(net.procs))

        before = net.step()
        pay(a, b, "0.04")
        net.wait(lambda: net.step() > before, 110, what="outage progress")
        common("outage")
        net.wait(lambda: b.balance()[0] >= 3000000, 60)
        target = net.step()
        for n in lost:
            net.start(n)
        pay(b, a, "0.01")
        net.wait(lambda: all(net.step(n) > target for n in lost), 120, what="rejoin")
        common("returned")
        log(result="PASS")
    except Exception as e:
        log(
            result="incomplete",
            reason=str(e)[:200],
            exited=[n for n, p in net.procs.items() if p.poll() is not None],
        )
        for n in ["full0", "r3-g1"]:
            p = Path(root) / (n + ".log")
            if p.exists():
                print(p.read_text()[-450:], file=sys.stderr)
        raise
    finally:
        for p in net.procs.values():
            if p.poll() is None:
                p.terminate()
        for p in net.procs.values():
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    with tempfile.TemporaryDirectory() as root:
        run(root, int(sys.argv[1]) if len(sys.argv) > 1 else 7)
