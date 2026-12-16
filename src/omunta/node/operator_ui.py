"""Optional admin interface. The listening address is always loopback."""
import hmac
import os
from pathlib import Path
import secrets
import sys
import tempfile
import time

from ..core import custody, params
from ..core.codec import decode, encode, fields, integer, require
from ..http import HTTPError, Router, jsonr, serve, static_handler
from .payout import recipient


class Operator:
    def __init__(self, daemon):
        self.daemon = daemon
        self.ledger = daemon.node.ledger
        self.db = self.ledger.db
        self.pay = daemon.payout
        self.db.execute('CREATE TABLE IF NOT EXISTS operator_settings(id INTEGER PRIMARY KEY, data BLOB)')
        self.settings = dict(participate=True, opt_in=False, **self.pay.config)
        stored = self.db.execute('SELECT data FROM operator_settings WHERE id=1').fetchone()
        if stored:
            self.configure(decode(stored[0]), save=False)

    def configure(self, data, save=True):
        require(fields(data, 'participate opt_in auto_claim minimum_payout payout_interval_hours '
                       'claim_on_maturity payout_address'), 'settings')
        require(all(type(data[k]) is bool for k in ('participate','opt_in','auto_claim','claim_on_maturity'))
                and integer(data['payout_interval_hours'], 1, 8760), 'flags or interval')
        minimum = params.parse_amount(data['minimum_payout'])
        target = data['payout_address']
        require(type(target) is str, 'address')
        if target:
            recipient(target)
        if data['auto_claim'] and save:
            require(self.pay.seed is not None, 'offline key cannot sign scheduled claims')
            require(target and self.pay.operator(), 'missing payout operator or destination')
        if save:
            self.db.execute('INSERT OR REPLACE INTO operator_settings VALUES(1,?)', (encode(data),))
        self.settings = data.copy()
        self.pay.config.update({k:data[k] for k in self.pay.config})
        self.pay.target = target
        self.pay.minimum = minimum
        self.pay.interval = data['payout_interval_hours']*3600
        self.daemon.node.worker.enabled = data['participate']

    def resources(self):
        # Private operator view only. Exclude keys and do not enumerate arbitrary files.
        peak = None
        try:
            import resource
            raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            peak = raw // 1024 if sys.platform == 'darwin' else raw
        except (ImportError, OSError):
            pass
        size = 0
        for db in ('ledger.sqlite3', 'signer.sqlite3'):
            for suffix in ('', '-wal', '-shm'):
                try:
                    size += (Path(self.daemon.dir) / (db + suffix)).stat().st_size
                except FileNotFoundError:
                    pass
        return dict(peak_kib=peak, database_bytes=size, cpu_seconds=int(time.process_time()))

    def status(self):
        node = self.daemon.node
        led = node.ledger
        reg = led.reg
        op = node.worker.op or self.pay.operator()
        account = reg.s['ops'].get(op)
        q = custody.qualification(account, reg.s['rounds']) if account and 'assigned' in account else None
        if q and self.settings['opt_in']:
            q['missing'].remove('operator_opt_in')
        balance = None
        if account:
            balance = {k:params.fmt(account[k]) for k in ('earned','locked','available','claimed')}
            balance['nonce'] = account['claim_nonce']
            balance['next_release'] = min((int(k)-reg.s['rounds']+1 for k in account['maturities']), default=None)
        duty = None
        if led.params.custody and reg.step and not led.halted:
            assignment = node.worker.assignment(led.clock())
            task = assignment['tasks'].get(op)
            if task:
                duty = dict(slot=assignment['slot'], id=task['id'],
                            receipt=(assignment['slot'], op) in led.full_receipts)
        governance = None
        if reg.ocgp is not None:
            state = reg.s["ocgp"]
            credential = node.op()
            member = state["members"].get(credential)
            governance = {
                "credential": credential,
                "mandate_since": member["mandate_since"] if member else None,
                "overdue": member["overdue"] if member else None,
                "recent_decisions": state["decisions"][-5:],
                "pending_coin_dependencies": len(led.sealed_pending),
            }
        return dict(node=self.daemon.status(), duty=duty, resources=self.resources(), settings=self.settings, payout=self.pay.status(),
                    operator=op, balance=balance, qualification=q, sanctions=len(reg.s['convictions']),
                    pending_proofs=len(led.mem_evidence), pending_receipts=len(led.full_receipts), governance=governance)

    async def start(self, port):
        token = secrets.token_urlsafe(32)
        with tempfile.NamedTemporaryFile(dir=self.daemon.dir, delete=False) as f:
            f.write((token+'\n').encode())
        os.replace(f.name, Path(self.daemon.dir)/'operator.token')
        hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}

        def guard(req):
            if req.headers.get('host') not in hosts:
                raise HTTPError(421, 'host')
            if req.path.startswith('/api/'):
                if not hmac.compare_digest(req.headers.get('x-omunta-token','').encode(), token.encode()):
                    raise HTTPError(401, 'session')
                if req.method != 'GET' and (req.headers.get('origin') != 'http://'+req.headers['host']
                                             or req.headers.get('content-type') != 'application/json'):
                    raise HTTPError(403, 'origin')

        router = Router()

        @router.get('/api/state')
        async def state(req):
            return jsonr(self.status())

        @router.post('/api/settings')
        async def settings(req):
            self.configure(decode(req.body))
            return jsonr(self.status())

        @router.post('/api/policy')
        async def install(req):
            policy = decode(req.body)
            require(policy['operator'] == self.pay.operator(), 'wrong operator')
            return jsonr(self.pay.install(policy))

        @router.post('/api/offline')
        async def offline(req):
            c = self.pay.import_single(decode(req.body), time.time())
            self.daemon.route(self.daemon.node.handle(dict(t='claim', claim=c)))
            return jsonr(dict(pending=c['nonce']))

        @router.post('/api/claim')
        async def claim(req):
            target = decode(req.body)
            require(target and target == self.pay.target, 'confirm destination')
            c = self.pay.tick(time.time(), manual=True)
            require(c, self.pay.error or 'pending claim or insufficient credit')
            self.daemon.route(self.daemon.node.handle(dict(t='claim', claim=c)))
            return jsonr(dict(pending=c['nonce']))

        return await serve(router, '127.0.0.1', port, guard=guard,
                           fallback=static_handler(str(Path(__file__).parent/'static')))
