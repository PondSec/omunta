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
                "candidate": self.daemon.candidate.view(reg) if getattr(self.daemon, "candidate", None) else None,
                "credential": credential,
                "mandate_since": member["mandate_since"] if member else None,
                "overdue": member["overdue"] if member else None,
                "recent_decisions": state["decisions"][-5:],
                "pending_coin_dependencies": len(led.sealed_pending),
            }
        return dict(node=self.daemon.status(), duty=duty, resources=self.resources(), settings=self.settings, payout=self.pay.status(),
                    operator=op, balance=balance, qualification=q, sanctions=len(reg.s['convictions']),
                    pending_proofs=len(led.mem_evidence), pending_receipts=len(led.full_receipts), governance=governance,
                    open=self.open_view(), consensus=self.consensus_view())

    def consensus_view(self):
        """v0.32 Consensus & Decentralization (labels per value, no security percentage)."""
        from ..v32 import consensus_view as CV
        led = self.daemon.node.ledger
        try:
            return CV.view(led.reg, led.config())
        except Exception as e:          # diagnostics must never break the operator page
            return {"error": str(e)}

    # ------------------------------------------------------------ v0.24
    def open_view(self):
        """Service pool, term, handover and application state (v24 profiles)."""
        node = self.daemon.node
        led = node.ledger
        reg = led.reg
        if reg.ocgp is None:
            return None
        from ..ocgp.service import account_view
        s = reg.s
        o = s['ocgp']
        p = led.params
        cfg = led.config()
        seat = node.seat()
        cred = node.op()
        member = o['members'].get(cred) if cred else None
        fz = o['freeze']
        wanted = led.ocgp_wanted()
        ready = {v: len(x) for v, x in (wanted or {}).get('ready', {}).items()}
        svc_op = node.worker.op
        svc = account_view(led, svc_op) if svc_op else None
        apps = []
        for key, row in sorted(o['apps'].items()):
            votes = [e for (ver, target, decision), entries in led.endorsements.items() if target == key
                     for e in entries.values()]
            apps.append({'id': key, 'cred': row['cred'], 'region': row['region'], 'label': row['label'],
                         'expires': row['expires'], 'service': row.get('service'),
                         'accepts': sum(1 for e in votes if e['decision'] == 'accept'),
                         'mine': any(e['seat'] == seat for e in votes)})
        return {
            'profile': p.profile, 'open_service': p.open_service, 'objective_admission': p.objective_admission,
            'pool': reg.service.summary(s) if reg.service is not None else None,
            'service': svc,
            'can_register_service': bool(p.open_service and node.worker.seed and self.pay.seed and svc is None),
            'can_rejoin_service': bool(svc and svc.get('rejoin_enabled') and svc['status'] == 'service-exited'
                                        and node.worker.seed and self.pay.seed),
            'can_exit_service': bool(svc and svc['status'] != 'service-exited'),
            'term': None if member is None else {
                'status': s['ops'][cred]['status'], 'seat': seat, 'mandate_since': member['mandate_since'],
                'overdue': member['overdue'], 'max_overdue': p.max_overdue_elections,
                'cooldown_until': member.get('cooldown_until'), 'service_op': member.get('service_op')},
            'handover': {
                'plan': None if o['plan'] is None else {'election': o['plan']['election'],
                                                        'changes': len(o['plan']['changes'])},
                'frozen': fz is not None, 'sealed': bool(fz and fz['sealed']),
                'reports': len(led.freeze_reports), 'eligible': len(cfg.eligible),
                'reports_satisfy_quorum': bool(fz and cfg.geometry.satisfied(set(led.freeze_reports))),
                'ready': ready, 'collecting': wanted is not None,
                'blocker': led.ocgp_transport_blocker, 'halt': o['halt'],
                # v0.28: concrete wait reason (read-only, decides nothing)
                'wait': self._transition_wait(led)},
            'applications': apps, 'can_endorse': seat in cfg.eligible and not p.objective_admission,
            'can_apply': node.guardian_seed is not None and member is None and self.pay.seed is not None
                         and not getattr(self.daemon, "candidate", None),
            'can_prepare': bool(p.profile == "v32-adaptive-q7" and svc and svc["status"] == "full-reward"
                                and not node.guardian_seed and not svc["qualification"]["linked_credentials"]
                                and not (Path(self.daemon.dir) / "candidacy").exists()),
        }

    @staticmethod
    def _transition_wait(led):
        from ..core.registry import step_value
        from ..ocgp.transition import transition_wait
        fz = led.reg.s['ocgp']['freeze']
        reports = [] if fz is None else [seat for seat, r in led.freeze_reports.items() if r['step'] == fz['step']]
        ready = set()
        for body, _ in led.pending_ready_bodies():
            ready |= set(led.ready_sigs.get(step_value(body), {}))
        try:
            return transition_wait(led.reg, freeze_reports=reports, ready_signers=ready)
        except Exception as e:  # noqa: BLE001 - never break the status page
            return {'phase': 'unknown', 'reason': str(e)}

    def register_service(self, label, *, rejoin=False):
        from ..cli import service_registration
        node = self.daemon.node
        led = node.ledger
        require(led.params.open_service, 'open service profile required')
        require(node.worker.seed and self.pay.seed, 'service and payout keys must be on this node')
        require(type(label) is str and label.isascii() and 0 < len(label) <= 64, 'label')
        msg = service_registration({'service': node.worker.seed, 'payout': self.pay.seed}, led.chain,
                                   led.reg.step, led.reg.head, led.reg.s['rounds'] + 10, label, rejoin=rejoin)
        led.submit_change(msg['change'])
        self.daemon.route([('all', msg)])
        return {'submitted': msg['change']['kind'], 'op': node.worker.op}

    def exit_service(self):
        from ..core import pq
        from ..ocgp import service as SV
        node = self.daemon.node
        led = node.ledger
        require(node.worker.seed, 'service key must be on this node')
        op = node.worker.op
        step = led.reg.step
        ch = {'kind': 'service_exit', 'op': op, 'step': step,
              'sig': pq.sign(node.worker.seed, SV.exit_message(led.chain, op, step))}
        led.submit_change(ch)
        self.daemon.route([('all', {'t': 'change', 'change': ch})])
        return {'submitted': 'service_exit', 'op': op}

    def endorse(self, data):
        require(fields(data, 'target credential decision reason'), 'endorsement fields')
        msg = self.daemon.node.endorse(data['target'], data['credential'], data['decision'], data['reason'])
        self.daemon.route([('all', msg)])
        return {'status': 'locally-endorsed', 'seat': msg['endorsement']['seat']}

    def prepare_candidate(self, data):
        from .candidacy import prepare
        node = self.daemon.node
        require(fields(data, "chain service region") and data["chain"] == node.chain
                and data["service"] == node.worker.op, "confirm local service and chain")
        require(node.ledger.params.profile == "v32-adaptive-q7" and not node.guardian_seed
                and not self.daemon.cfg["node"]["guardian_key"] and not node.ledger.halted
                and self.settings["participate"] and self.open_view()["can_prepare"],
                "active dedicated service node required")
        require(data["region"] in dict(node.ledger.reg.geometry.regions), "unknown region")
        require(not any(a.get("service") == node.worker.op for a in node.ledger.reg.s["ocgp"]["apps"].values()),
                "application pending")
        intent = prepare(self.daemon.dir, node.chain, node.worker.op, data["region"])
        self.configure(dict(self.settings, opt_in=True))
        return {"credential": intent["guardian"], "restart_required": True}

    def apply(self, data):
        """Guardian application signed with this node's guardian, payout and
        p2p keys. A service record is linked only with the service key from a
        separate local key directory on this machine (never uploaded)."""
        from .. import keys as K
        from ..core import pq
        from ..ocgp import messages as OM
        require(fields(data, 'region label service_keys'), 'application fields')
        node = self.daemon.node
        led = node.ledger
        s = led.reg.s
        require(led.reg.ocgp is not None, 'cooperative profile required')
        require(node.guardian_seed is not None and self.pay.seed is not None, 'guardian and payout keys required')
        require(type(data['label']) is str and data['label'].isascii() and 0 < len(data['label']) <= 64, 'label')
        require(data['region'] in [r for r, _ in led.reg.geometry.regions], 'region')
        seeds = {'guardian': node.guardian_seed, 'payout': self.pay.seed, 'p2p': self.daemon.p2p_seed}
        service = service_seed = None
        if data['service_keys']:
            path = data['service_keys']
            require(type(path) is str and os.path.isabs(path) and os.path.isdir(path), 'service key directory')
            service_seed = K.read_key(os.path.join(path, 'service.key'), 'service')
            service = pq.key_id(pq.public_key(service_seed))
        body = {'credential': None, 'region': data['region'], 'keys': {k: pq.public_key(v) for k, v in seeds.items()},
                'endpoint': None, 'label': data['label'], 'registry_head': led.reg.head,
                'epoch': s['ocgp']['election'], 'expires': s['rounds'] + 10, 'service': service, 'disclosure': None}
        message = OM.application(led.chain, body)
        sigs = {k: pq.sign(v, message) for k, v in seeds.items()}
        if service_seed is not None:
            sigs['service'] = pq.sign(service_seed, message)
        msg = {'t': 'change', 'change': {'kind': 'apply', 'application': body, 'sigs': sigs}}
        led.submit_change(msg['change'])
        self.daemon.route([('all', msg)])
        return {'submitted': 'apply', 'credential': pq.key_id(body['keys']['guardian'])}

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

        @router.post('/api/service/register')
        async def service_register(req):
            return jsonr(self.register_service(decode(req.body)))

        @router.post('/api/service/rejoin')
        async def service_rejoin(req):
            require(decode(req.body) == 'rejoin', 'confirm rejoin')
            return jsonr(self.register_service('rejoin', rejoin=True))

        @router.post('/api/service/exit')
        async def service_exit(req):
            require(decode(req.body) == 'exit', 'confirm exit')
            return jsonr(self.exit_service())

        @router.post('/api/candidacy')
        async def candidacy(req):
            return jsonr(self.prepare_candidate(decode(req.body)))

        @router.post('/api/endorse')
        async def endorse(req):
            return jsonr(self.endorse(decode(req.body)))

        @router.post('/api/apply')
        async def apply(req):
            return jsonr(self.apply(decode(req.body)))

        return await serve(router, '127.0.0.1', port, guard=guard,
                           fallback=static_handler(str(Path(__file__).parent/'static')))
