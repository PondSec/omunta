"""WAN-003. Explicit local enrolment for v32-adaptive-q7. No consensus overrides."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile

from omunta import keys as K
from omunta.core import pq
from omunta.core.codec import decode, hexstr, require
from omunta.ocgp import messages as OM
from omunta.ocgp.launch_age import member_rounds
from omunta.node.payout import DOMAIN, Scheduler, sign_policy


def prepare(root, chain, service, region):
    """Run once as the node user. Never replace an existing identity or journal."""
    root = Path(root)
    keys = root / "keys"
    dest = root / "candidacy"
    require(hexstr(chain, 32) and hexstr(service, 32), "check genesis and local service ID")
    require(region in {f"r{i}" for i in range(7)}, "unknown region")
    require(pq.key_id(K.public_of(keys / "service.key", "service")) == service, "wrong service")
    transport = pq.key_id(K.public_of(keys / "p2p.key", "p2p"))
    require(not (keys / "guardian.key").exists() and not (root / "signer.sqlite3").exists(),
            "existing guardian or journal")
    if os.path.lexists(dest):
        raise FileExistsError("candidate identity already exists")
    # Publish only a complete identity. Interrupted staging never enables a signer.
    staging = Path(tempfile.mkdtemp(dir=root, prefix=".candidate-"))
    intent = dict(chain=chain, service=service, region=region, p2p=transport)
    for kind in ("payout", "guardian"):
        intent[kind] = pq.key_id(K.write_key(staging / (kind + ".key"), kind, pq.new_seed()))
    with (staging / "intent.json").open("x") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(intent, f)
        f.flush()
        os.fsync(f.fileno())
    staging.rename(dest)
    return intent


def load(root, chain, service, transport):
    dest = Path(root) / "candidacy"
    if not os.path.lexists(dest):
        return None
    st = dest.lstat()
    require(stat.S_ISDIR(st.st_mode) and not st.st_mode & 0o077 and st.st_uid == os.geteuid(),
            "unsafe candidacy directory")
    K._check_private(dest / "intent.json")
    intent = json.loads((dest / "intent.json").read_text())
    require(service and chain == intent["chain"] and intent["region"] in {f"r{i}" for i in range(7)},
            "wrong candidacy context")
    seeds = dict(service=service, p2p=transport)
    for kind in ("guardian", "payout"):
        seeds[kind] = K.read_key(dest / (kind + ".key"), kind)
    require(len(set(seeds.values())) == 4, "candidate key reuse")
    for kind, seed in seeds.items():
        require(pq.key_id(pq.public_key(seed)) == intent[kind], "candidate identity changed")
    return Candidate(intent, seeds)


class Candidate:
    def __init__(self, intent, seeds):
        self.intent = intent
        self.seeds = seeds
        self.cid = intent["guardian"]
        self.next_try = 0
        self.sent = None
        self.phase = "prepared"
        self.pay = None

    def application(self, reg):
        s = reg.s
        body = dict(credential=None, region=self.intent["region"],
                    keys={k: pq.public_key(self.seeds[k]) for k in ("guardian", "payout", "p2p")},
                    endpoint=None, label="candidate-" + self.cid[:12], registry_head=s["head"],
                    epoch=s["ocgp"]["election"], expires=s["rounds"] + reg.params.application_ttl,
                    service=self.intent["service"], disclosure=None)
        msg = OM.application(reg.chain, body)
        return dict(kind="apply", application=body,
                    sigs={k: pq.sign(v, msg) for k, v in self.seeds.items()})

    def view(self, reg):
        s = reg.s
        m = s["ocgp"]["members"].get(self.cid)
        rec = reg.ocgp.service_record(s, self.intent["service"])
        return dict(phase=self.phase, region=self.intent["region"], delivered=rec["delivered"],
                    assigned=rec["assigned"], percent=reg.params.qualification_percent,
                    tasks=reg.params.qualification_min_tasks,
                    age=s["rounds"] - m["admitted"] if m else None,
                    required=member_rounds(reg.chain, reg.params, s["rounds"]))

    def rewards(self, daemon, now):
        # Only mirror a verified service policy once. Never replace a guardian policy.
        service = daemon.payout
        led = service.ledger
        if not service.config["auto_claim"] or not service.target:
            return
        if self.pay is None:
            self.pay = Scheduler(led, service.config.copy(), self.seeds["payout"])
        if self.pay.operator() != self.cid:
            return

        def policy(op):
            return led.db.execute("SELECT policy FROM payout_policy WHERE op=?", (op,)).fetchone()

        if not policy(self.cid):
            row = policy(self.intent["service"])
            if not row:
                return
            body = decode(row[0])
            sig = body.pop("sig")
            if (body["chain"] != led.chain or body["operator"] != self.intent["service"]
                    or body["address"] != service.target or not pq.verify(
                        led.reg.s["ops"][body["operator"]]["payout"], [DOMAIN, body], sig)):
                return
            self.pay.install(sign_policy(led.chain, self.cid, service.target, 1, self.seeds["payout"]))
        self.pay.target = service.target
        self.pay.interval, self.pay.minimum = service.interval, service.minimum
        self.pay.config.update(service.config)
        claim = self.pay.tick(now)
        if claim:
            daemon.route(daemon.node.handle({"t": "claim", "claim": claim}, now))

    def tick(self, daemon, now):
        if now < self.next_try:
            return
        self.next_try = now + 5
        node = daemon.node
        led = node.ledger
        reg = led.reg
        s = reg.s
        o = s["ocgp"]
        op = self.intent["service"]
        self.phase = "waiting"
        if (led.halted or led.sealed_pending or not daemon.p2p.conns or not node.signer
                or node.signer.locked is not None or node.signer.paused or node.worker.op != op
                or not 0 <= led.slot(now) - s["last_slot"] <= 1):
            return
        daemon.p2p.role = node.role()
        if self.cid in s["ops"]:
            self.phase = s["ops"][self.cid]["status"]
            if self.phase == "member" and reg.ocgp.qualified(s, self.cid):
                self.phase = "qualified"
            self.rewards(daemon, now)
            return
        if any(a.get("service") == op for a in o["apps"].values()):
            self.phase = "awaiting-quorum"
            return
        if any(m.get("service_op") == op for m in o["members"].values()):
            self.phase = "already-linked"
            return
        if any(d["cred"] == self.cid and d["outcome"] == "declined" for d in o["decisions"]):
            self.phase = "declined"
            return
        opts = daemon.operator.settings
        if not opts["opt_in"] or not opts["participate"]:
            self.phase = "disabled"
            return
        if (s["ops"].get(op, {}).get("status") != "full-reward" or o["freeze"] is not None
                or o["plan"] is not None):
            return
        if self.sent != s["head"]:
            change = self.application(reg)
            led.submit_change(change)
            daemon.route([("all", {"t": "change", "change": change})])
            self.sent = s["head"]
        self.phase = "submitted"
        self.next_try = now + 30


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("data-dir", "chain", "service", "region"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    print("Prepared", prepare(args.data_dir, args.chain, args.service, args.region)["guardian"])
