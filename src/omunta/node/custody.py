"""One-hop fragment delivery and quorum acknowledgments for isolated labs."""
from ..core import custody as C, pq, rewards
from ..core.codec import H, fields, hexstr, integer, require


JOURNAL = 512

REASONS = {
    "paid": ("Lieferung zertifiziert und vergütet", "delivery certified and paid"),
    "not-sent": ("Keine eigene Lieferung: Node war offline, nicht synchron oder der Dienst ist aus",
                 "no local delivery: node offline, not in sync or service disabled"),
    "no-acknowledgment": ("Lieferung gesendet, aber keine Empfangsbestätigung: Guardians nicht erreichbar",
                          "delivery sent but no acknowledgment: guardians unreachable"),
    "too-few-acknowledgments": ("Zu wenige Empfangsbestätigungen für ein Quorum",
                                "too few acknowledgments for a quorum"),
    "receipt-not-included": ("Quittung vollständig, aber nicht in die zertifizierte Runde aufgenommen (zu spät oder vom Leader ausgelassen)",
                             "receipt complete but not included in the certified round (late or left out by the leader)"),
}


def diagnose(events, journal, op, limit=64):
    """Explain the last assigned rounds of `op`. No accusation: every reason is a local observation."""
    rows = []
    for e in reversed(events):
        rnd = e.get("type") == "registry" and (e.get("effects") or {}).get("round")
        if not rnd or op not in rnd.get("full_assigned", ()):
            continue
        if op in rnd["full_delivered"]:
            reason = "paid"
        else:
            j = journal.get(rnd["slot"])
            reason = ("not-sent" if not j else "receipt-not-included" if j["receipt"]
                      else "too-few-acknowledgments" if j["acks"] else "no-acknowledgment")
        rows.append({"step": e["step"], "slot": rnd["slot"], "reason": reason,
                     "de": REASONS[reason][0], "en": REASONS[reason][1]})
        if len(rows) >= limit:
            break
    counts = {}
    for r in rows:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    return {"operator": op, "observed_rounds": len(rows), "counts": counts, "rounds": rows,
            "note": "only rounds certified since this process started; older rounds are unknown, not failed"}


class Worker:
    def __init__(self, ledger, seed=None):
        self.ledger = ledger
        self.enabled = True
        self.seed = seed
        self.op = pq.key_id(pq.public_key(seed)) if seed else None
        self.current = None
        self.answers = {}
        self.last_send = None
        self.received = {}
        self.journal = {}       # slot -> local delivery attempt, for the reward diagnosis

    def assignment(self, now):
        led = self.ledger
        reg = led.reg
        require(led.params.custody and not led.halted and reg.step, 'inactive custody')
        slot = max(led.slot(now), reg.s['last_slot'] + 1)
        return reg.full_assignment(reg.s, slot)

    def send(self, now):
        led = self.ledger
        if not self.enabled or not self.seed or not led.reg.step or led.halted or not led.params.custody:
            return []
        a = self.assignment(now)
        if self.op not in a['tasks'] or (a['slot'], self.op) in led.full_receipts:
            return []
        task = a['tasks'][self.op]
        key = (task['id'], a['slot'])
        if self.current == key and now - self.last_send < 3:
            return []
        if self.current != key:
            self.answers.clear()
        self.current, self.last_send = key, now
        j = self.journal.setdefault(a['slot'], {'task': task['id'], 'sent': 0, 'acks': 0, 'receipt': False})
        j['sent'] += 1
        if len(self.journal) > JOURNAL:
            for k in sorted(self.journal)[:-JOURNAL]:
                del self.journal[k]
        data = C.split(led.records[-1]['body'], len(a['tasks']))[task['index']]
        sig = pq.sign(self.seed, C.message(a, self.op, task['digest']))
        return [('all', dict(t='fragment', op=self.op, slot=a['slot'], data=data.hex(), sig=sig))]

    def receive(self, msg, now, seat, seed):
        led = self.ledger
        require(seed and seat in led.config().eligible and fields(msg, 't op slot data sig')
                and integer(msg['slot']) and hexstr(msg['op'], 32) and type(msg['data']) is str
                and len(msg['data']) <= 2*C.MAX_FRAGMENT and hexstr(msg['data']), 'fragment fields')
        a = self.assignment(now)
        op = msg['op']
        require(msg['slot'] == a['slot'] and op in a['tasks'], 'fragment context')
        m = C.message(a, op, H([C.DOMAIN, msg['data']]))
        roster = led.reg.pool(led.reg.s)
        require(op in roster and pq.verify(roster[op], m, msg['sig']), 'fragment signature')
        key = H(m)
        if self.received.get(op, (None,))[0] != key:
            self.received[op] = (key, pq.sign(seed, [rewards.DOMAIN, 'received', key]))
        return [('reply', dict(t='fragment_ack', seat=seat, digest=key, sig=self.received[op][1]))]

    def collect(self, msg, now):
        led = self.ledger
        cfg = led.config()
        require(self.enabled and self.seed and fields(msg, 't seat digest sig') and msg['seat'] in cfg.eligible, 'ack fields')
        a = self.assignment(now)
        task = a['tasks'][self.op]
        require(self.current == (task['id'], a['slot']) and (a['slot'], self.op) not in led.full_receipts,
                'expired or complete')
        m = C.message(a, self.op, task['digest'])
        key = H(m)
        seat = msg['seat']
        require(key == msg['digest'] and seat not in self.answers and
                pq.verify(cfg.key_of[seat], [rewards.DOMAIN, 'received', key], msg['sig']), 'invalid ack')
        self.answers[seat] = msg['sig']
        if a['slot'] in self.journal:
            self.journal[a['slot']]['acks'] = len(self.answers)
        if not cfg.geometry.satisfied(set(self.answers)):
            return []
        receipt = dict(op=self.op, content=task['digest'], signature=pq.sign(self.seed, m),
                       acknowledgments=[[k, self.answers[k]] for k in sorted(self.answers)])
        envelope = dict(slot=a['slot'], receipt=receipt)
        if a['slot'] in self.journal:
            self.journal[a['slot']]['receipt'] = True
        if led.submit_delivery(envelope, now):
            return [('all', dict(t='full_delivery', delivery=envelope))]
        return []
