"""Audit a frozen certified prefix of a pinned loopback testnet."""
import argparse
import json
from urllib.request import urlopen
from c3t.audit.accounting import Accounts
from c3t.core.codec import decode, require, MAX_WIRE
from c3t.ledger import Ledger

p = argparse.ArgumentParser()
p.add_argument('fingerprint')
p.add_argument('--api', default='http://127.0.0.1:8745/v1/')
a = p.parse_args()


def get(path):
    with urlopen(a.api+path, timeout=15) as f:
        return decode(f.read(MAX_WIRE+1))


genesis = get('genesis')['genesis']
ledger = Ledger(genesis)
require(ledger.chain == a.fingerprint, 'genesis mismatch')
accountant = Accounts(genesis)
end = get('registry/steps?limit=1')['total']
while accountant.step < end:
    page = get('registry/records?from='+str(accountant.step))
    require(page['records'] and not page['blocked'], 'incomplete data')
    for rec in page['records'][:end-accountant.step]:
        ledger._apply_registry(rec)
        accountant.apply(rec['body'])
        accountant.compare(ledger.reg.s)
print(json.dumps(dict(head=ledger.reg.head, verified_steps=end, rounds=accountant.round,
                      accounts=len(accountant.balances), fees=accountant.fees, pool=accountant.pool,
                      claimed=ledger.reg.s['claimed'], issued=ledger.reg.s['issued'])))
