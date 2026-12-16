"""Audit a frozen certified prefix of a pinned loopback testnet."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

from omunta.audit.accounting import Accounts
from omunta.core.codec import decode, require, MAX_WIRE
from omunta.ledger import Ledger


def audit(get, fingerprint, ledger, end):
    accountant = Accounts(ledger.reg.genesis)
    require(ledger.chain == fingerprint, 'genesis mismatch')
    daily = {}
    assigned, delivered = Counter(), Counter()
    while accountant.step < end:
        page = get('registry/records?from='+str(accountant.step))
        require(page['records'] and not page['blocked'], 'incomplete data')
        for rec in page['records'][:end-accountant.step]:
            ledger._apply_registry(rec)
            body = rec['body']
            if body['round']:
                r = accountant.round
                day = r//288
                daily.pop(day-181, None)
                buckets = daily.setdefault(day, {op: [0, 0] for op in accountant.full})
                width = min(len(buckets), accountant.p['full_task_limit']) if accountant.step else 0
                for i in range(width):
                    op = accountant.full[(r*width+i) % len(buckets)]
                    buckets[op][0] += 1
                    assigned[op] += 1
                for receipt in body['round']['full_service']:
                    op = receipt['op']
                    buckets[op][1] += 1
                    delivered[op] += 1
            accountant.apply(body)
            accountant.compare(ledger.reg.s)
            for op in accountant.full:
                account = ledger.reg.s['ops'][op]
                require((assigned[op], delivered[op]) == (account['assigned'], account['service']),
                        'assignment or delivery mismatch')
    return dict(head=ledger.reg.head, verified_steps=end, rounds=accountant.round,
                accounts=len(accountant.balances), fees=accountant.fees, pool=accountant.pool,
                claimed=ledger.reg.s['claimed'], issued=ledger.reg.s['issued'],
                assigned=dict(assigned), delivered=dict(delivered), availability=None,
                daily_assigned_delivered=daily)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('fingerprint')
    parser.add_argument('--api', default='http://127.0.0.1:8745/v1/')
    parser.add_argument('--steps', type=int)
    parser.add_argument('--head')
    args = parser.parse_args()

    def get(path):
        with urlopen(args.api+path, timeout=15) as response:
            return decode(response.read(MAX_WIRE+1))

    total = get('registry/steps?limit=1')['total']
    end = args.steps if args.steps is not None else total
    require(0 < end <= total, 'prefix unavailable')
    with tempfile.TemporaryDirectory() as directory:
        ledger = Ledger(get('genesis')['genesis'], str(Path(directory, 'verified.sqlite3')))
        try:
            result = audit(get, args.fingerprint, ledger, end)
            require(args.head is None or result['head'] == args.head, 'unexpected certified head')
            print(json.dumps(result))
        finally:
            ledger.close()


if __name__ == '__main__':
    main()
