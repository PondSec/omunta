"""Private buyer-side experiment. No escrow or public registration authority.

The buyer selects a provider and pins an authenticated missing byte range.
The provider can delegate. The buyer can refuse to pay. Settlement uses one
existing coin and an ordinary owner signature, with no new consensus rules.
"""
import sqlite3

from ..core import coins, pq
from ..core.codec import H, decode, encode, fields, hexstr, integer, require, sha3

DOMAIN = 'OMUNTA/v0.21/customer-recovery'


def order(chain, head, offset, length, digest, provider, destination, price, expires):
    require(all(hexstr(x,32) for x in (chain,head,digest,destination)) and pq.valid_public(provider)
            and integer(offset) and integer(length,1,65536) and integer(offset+length)
            and integer(price,1) and integer(expires),
            'order fields')
    return dict(chain=chain,head=head,offset=offset,length=length,digest=digest,provider=provider,
                destination=destination,price=price,expires=expires)


def deliver(request, data, service_seed):
    require(type(data) is bytes and len(data)==request['length'], 'delivery length')
    return dict(data=data.hex(),sig=pq.sign(service_seed,[DOMAIN,request,sha3(data)]))


class Buyer:
    def __init__(self, path):
        self.db = sqlite3.connect(path,isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS orders(demand TEXT PRIMARY KEY, funding TEXT UNIQUE, '
                        'request BLOB, tx BLOB)')

        # Rebuild the derived range index for databases made before range checks.
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('CREATE TABLE IF NOT EXISTS ranges(demand TEXT PRIMARY KEY, chain TEXT, '
                            'head TEXT, start INTEGER, stop INTEGER)')
            self.db.execute('CREATE INDEX IF NOT EXISTS by_head ON ranges(chain,head,start)')
            for demand, raw in self.db.execute('SELECT demand, request FROM orders '
                                                'WHERE demand NOT IN (SELECT demand FROM ranges)'):
                self._reserve(demand, order(**decode(raw)))

    def _reserve(self, demand, request):
        start = request['offset']
        stop = start + request['length']
        context = request['chain'], request['head']
        duplicate = self.db.execute('SELECT 1 FROM ranges WHERE chain=? AND head=? AND start<? AND stop>?',
                                    (*context, stop, start)).fetchone()
        require(not duplicate, 'overlapping byte range')
        self.db.execute('INSERT INTO ranges VALUES(?,?,?,?,?)', (demand, *context, start, stop))

    def purchase(self, request, coin, reply, step, seed):
        """For locally approved orders and a locally verified chain, step and unspent input only."""
        require(request == order(**request) and integer(step,0,request['expires']), 'expired order')
        require(fields(reply,'data sig') and hexstr(reply['data'],request['length']), 'reply')
        digest = sha3(bytes.fromhex(reply['data']))
        require(digest == request['digest'] and pq.verify(request['provider'],[DOMAIN,request,digest],reply['sig']),
                'unauthenticated recovery')
        chain = request['chain']
        demand = H([DOMAIN, chain, request['head'], request['offset'], request['length'],digest])
        require(coin['owner']==pq.key_id(pq.public_key(seed)) and coin['amount']>=request['price'], 'funding')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            old = self.db.execute('SELECT request,tx FROM orders WHERE demand=? OR funding=?',
                                  (demand,coin['id'])).fetchone()
            if old:
                require(decode(old[0])==request and decode(old[1])['inputs']==[coin], 'already ordered or paid')
                return decode(old[1])
            self._reserve(demand, request)
            outs = [dict(owner=request['destination'],amount=request['price'],memo=None)]
            if coin['amount']>request['price']:
                outs.append(dict(owner=coin['owner'],amount=coin['amount']-request['price'],memo=None))
            tx = coins.sign_tx(coins.make_tx(chain,[coin],outs,0,demand[:32]),{coin['owner']:seed})
            coins.check_tx(tx,chain)
            self.db.execute('INSERT INTO orders VALUES(?,?,?,?)',(demand,coin['id'],encode(request),encode(tx)))
            return tx
