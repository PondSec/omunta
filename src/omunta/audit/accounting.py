"""Independent integer reference accounting for certified static-seat v21 histories.

The caller supplies authenticated records. This implementation deliberately has no
dependency on registry credit logic, allocation helpers or the reward calculator.
"""
from collections import Counter
from ..core import pq, coins
from ..core.codec import require
from ..core.params import AQ7_BATCH_PROFILE, POCC_PROFILES


def divide(value, count, offset):
    parts = [value // count] * count
    for i in range(value % count):
        parts[(offset+i) % count] += 1
    return parts


class Accounts:
    def __init__(self, genesis):
        self.p = genesis['params']
        require(self.p['profile'] in ('v21-custody', 'v23-cooperative', 'v24-open', 'v24-objective', 'v25-secure', 'v26-decentralized', 'v28-q7', 'v32-adaptive-q7', 'v32-service-rotation', AQ7_BATCH_PROFILE, *POCC_PROFILES), 'requires a custody profile')
        self.seats = [seat for region in genesis['geometry'] for seat in region['seats']]
        self.ids = {d['seat']: pq.key_id(d['guardian_key']) for d in genesis['operators']}
        self.full = sorted(pq.key_id(d['service_key']) for d in genesis['full_rewards'])
        self.balances = {op: Counter() for op in list(self.ids.values())+self.full}
        self.locks = {op: Counter() for op in self.balances}
        self.banned = set()
        self.pending_fees = Counter()
        self.recycle = Counter()
        self.tranches = []
        self.pool = self.round = self.step = self.scheduled = self.fees = 0

    def credit(self, op, kind, value):
        b = self.balances[op]
        b[kind] += value
        b['earned'] += value
        delta = b['earned']*46//100 - (b['earned']-value)*46//100
        b['locked'] += delta
        b['available'] += value-delta
        if delta:
            self.locks[op][str(((self.round+51840+287)//288)*288)] += delta

    def evidence_operator(self, key):
        return pq.key_id(key)

    def apply(self, body):
        require(body['step'] == self.step and body['change'] is None, 'gap or unsupported seat change')
        n = len(self.seats)
        for proof in body['evidence']:
            op = self.evidence_operator(proof['key'])
            require(op not in self.banned, 'duplicate sanction')
            self.banned.add(op)
            b = self.balances[op]
            self.pool += b['locked']
            self.tranches.append((self.round, divide(b['locked'], n, self.round)))
            b['penalty'], b['locked'] = b['locked'], 0
            self.locks[op].clear()
        if body['round']:
            self.issue(body['round'])
        for proof in body['fees']:
            fee = proof['tx']['fee']
            self.fees += fee
            self.pending_fees.update(dict(zip(self.seats, divide(fee, n, int(coins.tx_id(proof['tx'])[:8],16)))))
        for claim in body['claims']:
            b = self.balances[claim['op']]
            total = sum(v['amount'] for v in claim['outputs'])
            require(b['available'] >= total and b['claim_nonce'] == claim['nonce'], 'claim mismatch')
            b['available'] -= total
            b['claimed'] += total
            b['claim_nonce'] += 1
        self.step += 1

    def issue(self, rnd):
        r, slot, n = self.round, rnd['slot'], len(self.seats)
        for op, buckets in self.locks.items():
            value = buckets.pop(str(r), 0)
            self.balances[op]['available'] += value
            self.balances[op]['locked'] -= value
        for start, quotas in self.tranches:
            age = r-start
            if age < 105120:
                for seat, q in zip(self.seats, quotas):
                    self.recycle[seat] += (age+1)*q//105120 - age*q//105120
        count = min(self.p['full_task_limit'], len(self.full)) if self.step else 0
        selected = sorted(self.full[(r*count+i)%len(self.full)] for i in range(count))
        amount = 2000000000 >> min(32, slot//420420)
        self.scheduled += amount
        mass = n*self.p['guardian_weight']
        g = max(amount*mass//(mass+count), (amount*self.p['guardian_floor_percent']+99)//100)
        if self.p['reward_model'] == 'fixed-70-30':
            g = amount*7//10
        if self.p['reward_model'] == 'split-cursor':
            g = amount*self.p['guardian_floor_percent']//100
        serving = {entry[0] for entry in rnd['service']}
        for seat, share, cap in zip(self.seats, divide(g,n,slot), divide(2000000000,n,r)):
            op = self.ids[seat]
            if seat in serving and op not in self.banned:
                self.credit(op, 'minted', share)
                self.credit(op, 'fees', self.pending_fees.pop(seat,0))
                paid = min(self.recycle[seat], cap)
                self.credit(op, 'recycled', paid)
                self.pool -= paid
                self.recycle[seat] -= paid
        if count:
            delivered = self.delivered_operators(rnd)
            offset = slot
            if self.p['reward_model'] in ('weighted-cursor', 'split-cursor'):
                period = next(i for i in range(1, len(self.full)+1) if i*count % len(self.full) == 0)
                offset = (r // period) * (amount-g)
            for op, value in zip(selected, divide(amount-g,count,offset)):
                if op in delivered:
                    self.credit(op, 'minted', value)
        self.round += 1

    def delivered_operators(self, rnd):
        receipts = rnd['full_service']
        if self.p['profile'] == AQ7_BATCH_PROFILE and isinstance(receipts, dict):
            receipts = receipts['receipts']
        return {receipt['op'] for receipt in receipts}

    def compare(self, state):
        issued = sum(b['minted'] for b in self.balances.values())
        for field, value in dict(step=self.step, rounds=self.round, scheduled=self.scheduled,
                                 issued=issued, unissued=self.scheduled-issued, pool=self.pool,
                                 absorbed_fees=self.fees).items():
            require(state[field] == value, 'aggregate mismatch '+field)
        for op, b in self.balances.items():
            other = state['ops'][op]
            for k in 'available locked earned claimed claim_nonce penalty minted fees recycled'.split():
                require(b[k] == other[k], 'account mismatch '+k)
            require(dict(self.locks[op]) == other['maturities'], 'maturity mismatch')
        for seat in self.seats:
            require(state['seats'][seat]['fee_ready'] == self.pending_fees[seat] and
                    state['seats'][seat]['recycle_ready'] == self.recycle[seat], 'backlog mismatch')
