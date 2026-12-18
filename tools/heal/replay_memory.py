"""Measure reopen cost on one disposable ledger with real ML-DSA payments."""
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


def create_fixture(root: Path, count: int) -> None:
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


def measure(root: Path) -> dict:
    genesis = json.loads((root / "genesis.json").read_text())
    path = root / "ledger.sqlite"
    if not path.is_file():
        raise FileNotFoundError(path)
    start = time.perf_counter()
    with closing(Ledger(genesis, str(path))) as ledger:
        elapsed = time.perf_counter() - start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return {
            "replay_seconds": round(elapsed, 6),
            "rss_kib": peak // 1024 if sys.platform == "darwin" else peak,
            "coins": len(ledger.spent),
            "prefix": ledger.coin_prefixes[-1],
            "head": ledger.reg.head,
            "conserved": ledger.supply()["conserved"],
            "ledger_bytes": path.stat().st_size,
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "pq": pq.info(),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--create", type=int, metavar="PAYMENTS")
    args = parser.parse_args()
    if args.create is not None:
        if args.create <= 0:
            parser.error("--create requires a positive payment count")
        create_fixture(args.directory, args.create)
    else:
        print(json.dumps(measure(args.directory), sort_keys=True))


if __name__ == "__main__":
    main()
