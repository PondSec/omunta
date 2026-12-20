"""One-hop fragment delivery and quorum acknowledgments for isolated labs."""
from ..core import custody as C, pq, rewards
from ..core.codec import H, fields, hexstr, integer, require
from ..core.params import AQ7_BATCH_PROFILE
from ..core.registry import REGISTRY
from ..consensus.engine import leader
from ..v32 import delivery_batch


JOURNAL = 512
FRAGMENT_RETRY_SECONDS = 3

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
        self.batch_context = None
        self.batch_receipts = {}
        self.batch = None
        self.batch_ack = None
        self.batch_sent_at = float("-inf")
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
        grouped = led.params.profile == AQ7_BATCH_PROFILE
        batch = led.delivery_batches.get(a["slot"]) if grouped else None
        if batch and any(row["op"] == self.op for row in batch["receipts"]):
            if a["slot"] in self.journal:
                self.journal[a["slot"]].update(receipt=True, acks=len(batch["acknowledgments"]))
            return []
        task = a['tasks'][self.op]
        key = (task['id'], a['slot'])
        retry = self.current == key
        if retry and now - self.last_send < FRAGMENT_RETRY_SECONDS:
            return []
        if not retry:
            self.answers.clear()
        self.current, self.last_send = key, now
        j = self.journal.get(a['slot'])
        if j is None or j['task'] != task['id']:
            # A different certified parent can replace the task within this slot.
            j = {'task': task['id'], 'sent': 0, 'acks': 0, 'receipt': False}
            self.journal[a['slot']] = j
        j['sent'] += 1
        if len(self.journal) > JOURNAL:
            for k in sorted(self.journal)[:-JOURNAL]:
                del self.journal[k]
        data = C.split(led.records[-1]['body'], len(a['tasks']))[task['index']]
        sig = pq.sign(self.seed, C.message(a, self.op, task['digest']))
        fragment = dict(t='fragment', op=self.op, slot=a['slot'], data=data.hex(), sig=sig)
        if grouped:
            due = led.genesis["start_unix"] + a["slot"] * led.params.round_seconds
            fragment["request_ack"] = retry or due - now <= min(FRAGMENT_RETRY_SECONDS, led.params.round_seconds / 4)
        return [('all', fragment)]

    def receive(self, msg, now, seat, seed):
        led = self.ledger
        grouped = led.params.profile == AQ7_BATCH_PROFILE
        shaped = fields(msg, 't op slot data sig') or (grouped and fields(msg, 't op slot data sig request_ack')
                                                       and type(msg['request_ack']) is bool)
        require(seed and seat in led.config().eligible and shaped
                and integer(msg['slot']) and hexstr(msg['op'], 32) and type(msg['data']) is str
                and len(msg['data']) <= 2*C.MAX_FRAGMENT and hexstr(msg['data']), 'fragment fields')
        a = self.assignment(now)
        op = msg['op']
        require(msg['slot'] == a['slot'] and op in a['tasks'], 'fragment context')
        m = C.message(a, op, H([C.DOMAIN, msg['data']]))
        roster = led.reg.pool(led.reg.s)
        require(op in roster and pq.verify(roster[op], m, msg['sig']), 'fragment signature')
        if grouped:
            self._batch_scope(a)
            self.batch_receipts.setdefault(op, {"op": op, "content": a["tasks"][op]["digest"],
                                                "signature": msg["sig"]})
            if not msg.get("request_ack", True):
                return []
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

    def _batch_scope(self, assignment):
        context = H(assignment)
        if context != self.batch_context:
            self.batch_context = context
            self.batch_receipts.clear()
            self.batch = None
            self.batch_ack = None
            self.batch_sent_at = float("-inf")

    def _batch_assignment(self, now, seat, signer):
        if (self.ledger.params.profile != AQ7_BATCH_PROFILE or signer is None or signer.locked is not None
                or signer.paused is not None or not self.ledger.reg.step or self.ledger.halted):
            return None
        cfg = self.ledger.config()
        if seat not in cfg.eligible:
            return None
        assignment = self.assignment(now)
        self._batch_scope(assignment)
        return assignment, cfg

    def offer_batch(self, now, seat, signer):
        if not self.batch_receipts:
            return []
        active = self._batch_assignment(now, seat, signer)
        if active is None or not self.batch_receipts:
            return []
        assignment, cfg = active
        if leader(cfg, REGISTRY, assignment["step"], 0) != seat:
            return []
        if self.batch is None or len(self.batch.receipts) < len(self.batch_receipts):
            rows = [self.batch_receipts[op] for op in sorted(self.batch_receipts)]
            roster = self.ledger.reg.pool(self.ledger.reg.s)
            self.batch = delivery_batch.Collector(self.ledger.chain, cfg, assignment, roster, rows)
            self.batch.add(seat, signer.sign_delivery_batch(self.batch.message))
            self.batch_sent_at = float("-inf")
        if self.batch.closed or now - self.batch_sent_at < 2:
            return []
        self.batch_sent_at = now
        return [("guardians", {"t": "delivery_batch_offer", "slot": assignment["slot"], "seat": seat,
                               "receipts": self.batch.receipts, "sig": self.batch.acknowledgments[seat]})]

    def acknowledge_batch(self, msg, now, seat, signer):
        active = self._batch_assignment(now, seat, signer)
        if active is None:
            return []
        assignment, cfg = active
        collector = leader(cfg, REGISTRY, assignment["step"], 0)
        require(fields(msg, "t slot seat receipts sig") and integer(msg["slot"], assignment["slot"], assignment["slot"])
                and msg["seat"] == collector, "delivery batch offer context")
        roster = self.ledger.reg.pool(self.ledger.reg.s)
        statement = delivery_batch.registry_statement(self.ledger.chain, cfg, assignment, roster, msg["receipts"])
        require(pq.verify(cfg.key_of[collector], statement, msg["sig"]), "delivery batch offer signature")
        require(all(self.batch_receipts.get(r["op"], {}).get("content") == r["content"] for r in msg["receipts"]),
                "delivery batch contains a fragment not observed here")
        digest = H(statement)
        if self.batch_ack is None or self.batch_ack[0] != digest:
            self.batch_ack = digest, signer.sign_delivery_batch(statement)
        return [("reply", {"t": "delivery_batch_ack", "slot": assignment["slot"], "digest": digest,
                           "seat": seat, "sig": self.batch_ack[1]})]

    def collect_batch(self, msg, now, seat, signer):
        active = self._batch_assignment(now, seat, signer)
        if active is None or self.batch is None:
            return []
        assignment, _ = active
        require(fields(msg, "t slot digest seat sig") and integer(msg["slot"], assignment["slot"], assignment["slot"])
                and msg["digest"] == self.batch.digest, "delivery batch acknowledgment context")
        proof = self.batch.add(msg["seat"], msg["sig"])
        if proof is not None:
            delivery = {"slot": assignment["slot"], "batch": proof}
            if self.ledger.submit_delivery(delivery, now):
                return [("all", {"t": "full_delivery", "delivery": delivery})]
        return []
