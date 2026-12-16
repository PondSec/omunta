"""Local, restart-safe scheduling of existing registry claims."""
from ..core import messages as M, params as P, pq
from ..core.codec import decode, encode, fields, hexstr, integer, require
from ..wallet import address

DOMAIN = 'OMUNTA/v0.20/payout-policy'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS payout_policy(op TEXT PRIMARY KEY, policy BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS payout_claims(op TEXT, nonce INTEGER, claim BLOB NOT NULL,
    after_step INTEGER NOT NULL, created INTEGER NOT NULL, status TEXT NOT NULL, final_step INTEGER,
    PRIMARY KEY(op,nonce));
CREATE TABLE IF NOT EXISTS payout_state(op TEXT PRIMARY KEY, maturity INTEGER);
'''


def recipient(text):
    require(type(text) is str and text.startswith(address.PREFIX) and len(text) == 75,
            'a checksummed OMT address is required')
    return address.parse(text)


def sign_policy(chain, op, wallet, revision, seed):
    require(hexstr(chain, 32) and hexstr(op, 32) and integer(revision, 1), 'payout policy identity or revision')
    recipient(wallet)
    body = {'chain': chain, 'operator': op, 'address': wallet, 'version': 1, 'nonce': revision}
    return dict(body, sig=pq.sign(seed, [DOMAIN, body]))


def single_claim(chain, op, wallet, nonce, amount):
    require(hexstr(chain, 32) and hexstr(op, 32) and integer(nonce), 'claim identity or nonce')
    atoms = P.parse_amount(amount)
    require(atoms > 0, 'claim amount')
    return [{'owner': recipient(wallet), 'amount': atoms}]


def sign_single(chain, op, wallet, nonce, amount, seed):
    outputs = single_claim(chain, op, wallet, nonce, amount)
    return dict(chain=chain, operator=op, address=wallet, nonce=nonce, amount=P.fmt(outputs[0]['amount']),
                sig=pq.sign(seed, M.claim(chain, op, nonce, outputs)))


class Scheduler:
    def __init__(self, ledger, config, seed=None, offline_op=None):
        self.offline_op = offline_op if seed is None else None
        self.ledger = ledger
        self.db = ledger.db
        self.config = config
        self.seed = seed
        self.payout_key = None if seed is None else pq.public_key(seed)
        self.minimum = P.parse_amount(config['minimum_payout'])
        require(integer(config['payout_interval_hours'], 1, 24 * 365), 'payout interval hours')
        require(type(config['auto_claim']) is bool and type(config['claim_on_maturity']) is bool, 'payout flags')
        self.interval = config['payout_interval_hours'] * 3600
        self.target = config['payout_address']
        if self.target:
            recipient(self.target)
        self.db.executescript(SCHEMA)
        self.last_retry = -60
        self.error = None

    def install(self, policy):
        require(fields(policy, 'chain operator address version nonce sig'), 'payout policy fields')
        op = policy['operator']
        account = self.ledger.reg.s['ops'].get(op)
        require(account and policy['chain'] == self.ledger.chain and type(policy['version']) is int
                and policy['version'] == 1 and integer(policy['nonce'], 1), 'payout policy context')
        recipient(policy['address'])
        body = {k: v for k, v in policy.items() if k != 'sig'}
        require(pq.verify(account['payout'], [DOMAIN, body], policy['sig']), 'unauthorized payout policy')
        with self.ledger.mu:
            previous = self.db.execute('SELECT policy FROM payout_policy WHERE op=?', (op,)).fetchone()
            revision = decode(previous[0])['nonce'] if previous else 0
            require(policy['nonce'] == revision + 1, 'payout policy nonce')
            pending = self.db.execute("SELECT 1 FROM payout_claims WHERE op=? AND status='pending'", (op,)).fetchone()
            require(not pending, 'reconcile the pending claim before changing its destination')
            self.db.execute('INSERT OR REPLACE INTO payout_policy VALUES (?,?)', (op, encode(policy)))
        return {'operator': op, 'address': policy['address'], 'policy_nonce': policy['nonce']}

    def operator(self):
        if self.payout_key is None:
            return self.offline_op if self.offline_op in self.ledger.reg.s["ops"] else None
        return next((op for op, o in self.ledger.reg.s['ops'].items() if o['payout'] == self.payout_key), None)

    def import_single(self, data, now):
        require(fields(data, 'chain operator address nonce amount sig'), 'signed claim fields')
        op, nonce = self.operator(), data['nonce']
        require(op and self.offline_op == op and not self.ledger.halted and self.ledger.params.v20,
                'requires an offline payout operator and running ledger')
        require(data['operator'] == op and data['chain'] == self.ledger.chain and
                data['address'] == self.target, 'claim context')
        outputs = single_claim(self.ledger.chain, op, self.target, nonce, data['amount'])
        require(data['amount'] == P.fmt(outputs[0]['amount']), 'use canonical amount')
        with self.ledger.mu:
            account = self.ledger.reg.s['ops'][op]
            require(nonce == account['claim_nonce'] and outputs[0]['amount'] <= account['available'],
                    'stale nonce or insufficient credit')
            require(pq.verify(account['payout'], M.claim(self.ledger.chain, op, nonce, outputs), data['sig']),
                    'invalid offline authorization')
            pending = self.db.execute("SELECT 1 FROM payout_claims WHERE op=? AND status='pending'", (op,))
            require(not pending.fetchone(), 'pending claim')
            claim = dict(op=op, nonce=nonce, outputs=outputs, sig=data['sig'])
            self.db.execute("INSERT INTO payout_claims VALUES(?,?,?,?,?,'pending',NULL)",
                            (op, nonce, encode(claim), self.ledger.reg.step, int(now)))
            self.last_retry = now
            return claim

    def _confirm(self, op, nonce, claim, after_step):
        for index in range(after_step, len(self.ledger.records)):
            record = self.ledger.records[index]
            for certified in record['body']['claims']:
                if certified['op'] == op and certified['nonce'] == nonce:
                    status = 'confirmed' if certified['outputs'] == claim['outputs'] else 'superseded'
                    self.db.execute('UPDATE payout_claims SET status=?,final_step=? WHERE op=? AND nonce=?',
                                    (status, record['body']['step'], op, nonce))
                    return
        self.error = 'certified nonce advanced without a matching local registry record'

    def tick(self, now, manual=False):
        self.error = None
        if not self.ledger.params.v20:
            return None
        op = self.operator()
        enabled = (manual or self.config['auto_claim']) and not self.ledger.halted
        if op is None:
            if enabled:
                self.error = 'authorized online payout key unavailable'
            return None
        account = self.ledger.reg.s['ops'][op]
        nonce = account['claim_nonce']
        pending = self.db.execute("SELECT nonce,claim,after_step FROM payout_claims WHERE op=? AND status='pending'",
                                  (op,)).fetchone()
        if pending:
            pending_nonce, raw, after_step = pending
            claim = decode(raw)
            if pending_nonce < nonce:
                self._confirm(op, pending_nonce, claim, after_step)
            elif (enabled or self.offline_op) and not self.ledger.halted and not manual and (
                    pending_nonce == nonce and now - self.last_retry >= 60):
                self.last_retry = now
                return claim
            return None
        if not enabled:
            return None
        if self.seed is None:
            self.error = 'offline signature required'
            return None
        policy = self.db.execute('SELECT policy FROM payout_policy WHERE op=?', (op,)).fetchone()
        if not policy or not self.target or decode(policy[0])['address'] != self.target:
            self.error = 'configured destination awaits an authorized policy'
            return None
        latest = self.db.execute('SELECT MAX(created) FROM payout_claims WHERE op=?', (op,)).fetchone()[0]
        previous = self.db.execute('SELECT maturity FROM payout_state WHERE op=?', (op,)).fetchone()
        current_round = self.ledger.reg.s['rounds']
        due = previous and previous[0] is not None and current_round > previous[0]
        has_matured = bool(due and self.config['claim_on_maturity'])
        next_maturity = min((int(k) for k in account['maturities']), default=None)
        enough = account['available'] >= (1 if manual else self.minimum)
        scheduled = manual or latest is None or now >= latest + self.interval
        if (not has_matured or enough) and (not previous or previous[0] != next_maturity):
            self.db.execute('INSERT OR REPLACE INTO payout_state VALUES (?,?)', (op, next_maturity))
        if not enough or not (scheduled or has_matured):
            return None
        out = [{'owner': recipient(self.target), 'amount': account['available']}]
        claim = {'op': op, 'nonce': nonce, 'outputs': out,
                 'sig': pq.sign(self.seed, M.claim(self.ledger.chain, op, nonce, out))}
        self.db.execute("INSERT INTO payout_claims VALUES(?,?,?,?,?,'pending',NULL)",
                        (op, nonce, encode(claim), self.ledger.reg.step, int(now)))
        self.last_retry = now
        return claim

    def status(self):
        op = self.operator()
        rows = self.db.execute('SELECT nonce, created, status, final_step FROM payout_claims WHERE op=? '
                               'ORDER BY nonce DESC LIMIT 20', (op,))
        entries = [dict(nonce=n, submitted=t, status=s, registry_step=k) for n, t, s, k in rows]
        return {'offline': bool(self.offline_op), 'enabled': self.config['auto_claim'], 'address': self.target, 'operator': op,
                'minimum_payout': P.fmt(self.minimum), 'claim_on_maturity': self.config['claim_on_maturity'],
                'next_scheduled': entries[0]['submitted'] + self.interval if entries else None,
                'history': entries, 'error': self.error}
