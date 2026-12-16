#!/usr/bin/env python3
"""Measure actual dual-quorum ML-DSA certificate build and check costs."""
import argparse
import json
from pathlib import Path
import time

from omunta import devnet
from omunta.core import params, pq
from omunta.core.certs import check_qc
from omunta.core.codec import encode
from omunta.core.registry import REGISTRY, Registry


def measure(size):
    groups, rem = divmod(size, 4)
    regions = [4] * groups + ([rem] if rem else [])
    start = time.perf_counter()
    operators = devnet.make_operators(regions)
    registry = Registry(devnet.make_genesis(operators, params=params.experiment(), start_unix=1000))
    genesis_cost = time.perf_counter() - start
    cfg = registry.config()
    seats = set(cfg.eligible)
    for seat in sorted(seats):
        if cfg.geometry.satisfied(seats - {seat}):
            seats.remove(seat)
    start = time.perf_counter()
    qc = devnet.sign_qc(cfg, {o.seat: o.guardian_seed for o in operators}, chain=registry.chain,
                        obj=REGISTRY, step=0, parent=registry.head, view=0, phase='commit',
                        value='11' * 32, seats=seats)
    sign_cost = time.perf_counter() - start
    start = time.perf_counter()
    check_qc(qc, cfg, chain=registry.chain, obj=REGISTRY, step=0, parent=registry.head, phase='commit')
    verify_cost = time.perf_counter() - start
    return {'guardians': size, 'regions': regions, 'signed_by': len(seats), 'wire_bytes': len(encode(qc)),
            'genesis_seconds': round(genesis_cost, 6), 'sign_seconds': round(sign_cost, 6),
            'cold_verify_seconds': round(verify_cost, 6)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    data = {'crypto': pq.info(), 'scope': 'one native certificate per geometry; no peer network',
            'measurements': [measure(n) for n in (4, 7, 10, 16, 25, 32, 64)]}
    a.output.write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps(data))


if __name__ == '__main__':
    main()
