"""Measure reopen and snapshot import on a disposable ledger with real ML-DSA payments."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import platform
import resource
import sqlite3
import sys
import time

from omunta.core import pq
from omunta.core.coins import output_coins
from omunta.ledger import Ledger


def create_fixture(root: Path, count: int, *, include_snapshot: bool) -> None:
    root.mkdir(mode=0o700)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "v20"))
    from test_stabilization import Chain

    chain = Chain(db_path=str(root / "ledger.sqlite"))
    with closing(chain.ledger):
        coin = chain.fund(2)[0]
        for nonce in range(count):
            record = chain.decision(coin, nonce)
            chain.ledger._apply_coin(record)
            coin, = output_coins(record["tx"])
        (root / "genesis.json").write_text(json.dumps(chain.genesis))
        if include_snapshot:
            prepare_snapshot(root, chain.ledger, chain.ops)


def prepare_snapshot(root: Path, ledger: Ledger, operators) -> None:
    from omunta import snapshot
    from omunta.heal import manifest

    snap = snapshot.export(ledger)
    attestations = sorted(snapshot.attest(snap, op.seat, op.guardian_seed) for op in operators)
    (root / "config.json").write_text(json.dumps(ledger.config().wire()))
    (root / "body.json").write_text(json.dumps(manifest.local_facts(ledger, None, 0)))
    (root / "attestations.json").write_text(json.dumps(attestations))
    (root / "snapshot.json").write_bytes(manifest.snapshot_bytes(snap))


def peak_rss_kib() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak // 1024 if sys.platform == "darwin" else peak


def measure(root: Path) -> dict:
    genesis = json.loads((root / "genesis.json").read_text())
    path = root / "ledger.sqlite"
    if not path.is_file():
        raise FileNotFoundError(path)
    start = time.perf_counter()
    with closing(Ledger(genesis, str(path))) as ledger:
        elapsed = time.perf_counter() - start
        return {
            "replay_seconds": round(elapsed, 6),
            "rss_kib": peak_rss_kib(),
            "coins": len(ledger.spent),
            "prefix": ledger.coin_prefixes[-1],
            "head": ledger.reg.head,
            "conserved": ledger.supply()["conserved"],
            "ledger_bytes": path.stat().st_size,
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "pq": pq.info(),
        }


def measure_staging(root: Path, target: Path) -> dict:
    from omunta.heal.node import stage_restore
    from omunta.snapshot import config_from_wire

    genesis, config, body, attestations = (
        json.loads((root / name).read_text())
        for name in ("genesis.json", "config.json", "body.json", "attestations.json")
    )
    cfg = config_from_wire(config)
    source = root / "snapshot.json"
    start = time.perf_counter()
    facts = stage_restore(genesis, cfg, body, source, target, attestations)
    return facts | {
        "seconds": round(time.perf_counter() - start, 6),
        "rss_kib": peak_rss_kib(),
        "snapshot_bytes": source.stat().st_size,
        "ledger_bytes": target.stat().st_size,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--create", type=int, metavar="PAYMENTS")
    mode.add_argument("--stage", type=Path, metavar="NEW_DATABASE")
    parser.add_argument("--include-snapshot", action="store_true")
    args = parser.parse_args()
    if args.include_snapshot and args.create is None:
        parser.error("--include-snapshot requires --create")
    if args.create is not None:
        if args.create <= 0:
            parser.error("--create requires a positive payment count")
        create_fixture(args.directory, args.create, include_snapshot=args.include_snapshot)
    elif args.stage is not None:
        print(json.dumps(measure_staging(args.directory, args.stage), sort_keys=True))
    else:
        print(json.dumps(measure(args.directory), sort_keys=True))


if __name__ == "__main__":
    main()
