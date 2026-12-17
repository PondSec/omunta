"""v0.28 Q7 network scenarios on real NodeLogic (ML-DSA signers, SQLite
ledgers, one database and one signer journal per node) over the seeded
discrete-event SimNet. 28 guardians (7 x 4), one successor candidate, one
observer. Everything starts at genesis: the candidate applies and is
admitted over the network, the payment inputs come from a certified claim,
no history is pre-loaded.

Test parameters (genesis-pinned, inside their allowed ranges, documented in
docs/v028/TESTNETZ.md): 15 s rounds, qualification minima 0 and
``cohort_rounds=1``. With the production default of 2016 rounds a candidate
admitted in the first cohort window shares cohort 0 with the genesis seats
and the v26 cohort cap (unchanged) never lets it replace a genesis seat.

These runs show *actual consensus progress* (or its absence) in a single
simulation process. Times are virtual seconds.
"""
from __future__ import annotations

import time

from ocgp_world import World
from omunta import sim
from omunta.audit.cooperative import CooperativeAccounts
from omunta.core import coins, messages, pq
from omunta.core.registry import step_value
from omunta.ledger import Ledger
from omunta.node.logic import NodeLogic
from omunta.ocgp.transition import capacity_diagnosis, transition_wait

SEATS = [f"r{r}-g{i}" for r in range(7) for i in range(4)]


def pattern(spec: str) -> list:
    """'2220000' -> g0..g(k-1) of region i, or an explicit comma list."""
    if "," in spec or "-" in spec:
        return [x for x in spec.split(",") if x]
    return [f"r{i}-g{j}" for i, x in enumerate(spec) for j in range(int(x))]


SCENARIOS = {
    # name: (down seats, expected to change configuration under q7)
    "222": (pattern("2220000"), True),
    "2221": (pattern("2221000"), True),
    "44": (pattern("4400000"), True),
    "441": (pattern("4410000"), True),
    "332": (pattern("3320000"), False),
    "2222": (pattern("2222000"), False),
    "clean": ([], True),
}

# successor failure: r0-g0 (replaced by the candidate) stays up in the old
# configuration, so a missing successor leaves the new configuration at
# (1,2,2,3,4,4,4) = 20 signers, score 7: READY impossible until it returns.
SUCCESSOR_DOWN = pattern("r0-g1,r0-g2,r1-g0,r1-g1,r2-g0,r2-g1,r3-g0")


class NetLab:
    def __init__(self, profile, seed, tmp, *, round_seconds=15):
        self.t0 = time.time()
        self.tmp = tmp
        self.seed = seed
        self.w = World((4,) * 7, full=0, profile=profile, cohort_rounds=1) if profile != "v25-secure" else \
            World((4,) * 7, full=0, profile=profile)
        self.app = self.w.new_applicant("r0")
        self.secrets = {op.seat: op.guardian_seed for op in self.w.ops}
        self.secrets.update(new=self.app["seeds"]["guardian"], reader=None)
        self.net = sim.SimNet(seed=seed, start=1000)
        for name in self.secrets:
            self.net.add(name, self.create(name))
        self.log = []

    def create(self, name):
        return NodeLogic(self.w.genesis, db_path=str(self.tmp / (name + ".ledger")), guardian_seed=self.secrets[name],
                         signer_path=str(self.tmp / (name + ".signer")), clock=self.net.clock, base_timeout=1, name=name)

    # ----------------------------------------------------------- helpers
    @property
    def obs(self):
        return self.net.nodes["reader"].ledger

    def live(self):
        return [n for k, n in self.net.nodes.items() if k not in self.net.crashed]

    def close_node(self, n):
        n.ledger.close()
        if n.signer:
            n.signer.close()

    def restart(self, name):
        self.close_node(self.net.nodes[name])
        self.net.restart(name, self.create(name))

    def until(self, check, limit):
        end = self.net.t + limit
        while not check() and self.net.t < end:
            self.net.run(self.net.t + 0.25)
        return check()

    def note(self, what):
        self.log.append({"event": what, "t": round(self.net.t - 1000, 2), "step": self.obs.reg.step,
                         "rounds": self.obs.reg.s["rounds"], "version": self.obs.config().version,
                         "wall_s": round(time.time() - self.t0, 1)})

    def close(self):
        for n in self.net.nodes.values():
            try:
                self.close_node(n)
            except Exception:  # noqa: BLE001 - already closed
                pass

    # ----------------------------------------------------------- phases
    def admit_candidate(self):
        assert self.until(lambda: all(n.ledger.reg.step >= 1 for n in self.live()), 60), "no first step"
        self.w.reg = self.obs.reg
        change, app = self.w.application(self.app)
        self.net.submit("reader", {"t": "change", "change": change})
        assert self.until(lambda: all(app in self.net.nodes[s].ledger.reg.s["ocgp"]["apps"] for s in SEATS), 60)
        for s in SEATS:
            self.net.route(s, [("all", self.net.nodes[s].endorse(app, self.app["cid"], "accept", "ok"))])
        assert self.until(lambda: self.app["cid"] in self.obs.reg.s["ocgp"]["members"], 60), "candidate not admitted"
        self.note("candidate admitted")

    def open_payment(self):
        key = pq.new_seed()
        self.owner = pq.key_id(pq.public_key(key))
        founder = self.w.ops[-1]
        outputs = [dict(amount=100, owner=self.owner)] * 2
        claim = dict(op=founder.op_id, nonce=0, outputs=outputs,
                     sig=pq.sign(founder.payout_seed, messages.claim(self.w.chain, founder.op_id, 0, outputs)))
        self.net.submit("reader", dict(t="claim", claim=claim))
        assert self.until(lambda: len(self.obs.coins) == 2, 120), "claim not certified"
        self.inputs = sorted(self.obs.coins.values(), key=lambda c: c["id"])
        self.pending = self.inputs[1]["id"]
        self.payment = coins.sign_tx(coins.make_tx(self.w.chain, self.inputs, [dict(owner=self.owner, amount=199, memo=None)],
                                                   1, "02" * 16), {self.owner: key})
        self.tid = coins.tx_id(self.payment)

        def delay(src, dst, msg):
            # keep the second input open while the destination is in version 0
            if self.net.nodes[dst].ledger.config().version == 0:
                for k in ("vote", "qc"):
                    m = msg.get(k, {})
                    if m.get("obj") == self.pending and m.get("phase") == "commit":
                        return None
            return msg
        self.net.filters.append(delay)
        assert self.until(lambda: self.obs.reg.s["rounds"] >= 19, 400), "round 19 not reached"
        self.net.submit("reader", dict(t="tx", tx=self.payment))
        assert self.until(lambda: self.inputs[0]["id"] in self.obs.spent, 60)
        assert self.pending not in self.obs.spent and self.tid not in self.obs.completed
        self.note("payment open")

    def unique_history(self):
        """Every height has one registry value across all ledgers; one
        successor configuration per version."""
        values, configs = {}, {}
        for name, n in self.net.nodes.items():
            led = n.ledger
            for k in range(led.history_from or 0, led.reg.step):
                rec = led.records[k]
                values.setdefault(k, set()).add(step_value(rec["body"]))
            for c in led.reg.configs:
                configs.setdefault(c.version, set()).add(c.digest)
        return all(len(v) == 1 for v in values.values()) and all(len(v) == 1 for v in configs.values())

    def audit(self):
        audit = CooperativeAccounts(self.w.genesis)
        archive = Ledger(self.w.genesis)
        try:
            for rec in self.obs.records:
                effects = archive._apply_registry(rec)
                audit.apply(rec["body"], effects)
                audit.compare(archive.reg.s)
            return archive.reg.state_root() == self.obs.reg.state_root()
        finally:
            archive.close()


def run(profile, seed, scenario, tmp, *, limit=100):
    lab = NetLab(profile, seed, tmp)
    net = lab.net
    res = {"profile": profile, "seed": seed, "scenario": scenario}
    try:
        lab.admit_candidate()
        lab.open_payment()
        start = net.t
        if scenario == "split":
            a = SEATS[:14]
            b = SEATS[14:] + ["new", "reader"]
            held = []

            def hold(src, dst, msg):          # capture cross-partition traffic for late delivery
                if (src in a) != (dst in a):
                    held.append((src, dst, msg))
                    return None
                return msg
            net.filters.insert(0, hold)
            step0 = {k: n.ledger.reg.step for k, n in net.nodes.items()}
            net.run(net.t + 26)
            res["split_progress"] = {k: n.ledger.reg.step - step0[k] for k, n in net.nodes.items()}
            res["split_capacity_a"] = capacity_diagnosis(lab.obs.config(), a)["capacity"]
            res["split_capacity_b"] = capacity_diagnosis(lab.obs.config(), [s for s in b if s in SEATS])["capacity"]
            assert all(v == 0 for v in res["split_progress"].values()), res["split_progress"]
            assert lab.obs.config().version == 0 and lab.tid not in lab.obs.completed
            net.filters.remove(hold)
            for src, dst, msg in held:        # late delivery after reconnection
                net._send(src, dst, msg)
            res["late_messages"] = len(held)
            lab.note("healed")
            down = pattern("2220000")
        elif scenario in ("succ-before", "succ-after"):
            down = SUCCESSOR_DOWN
        else:
            down = SCENARIOS[scenario][0]
        for x in down:
            net.crash(x)
        res["down"] = len(down)
        if scenario == "succ-before":
            net.crash("new")
        if scenario == "succ-after":
            assert lab.until(lambda: lab.obs.reg.s["ocgp"]["freeze"] is not None, limit), "no freeze"
            net.crash("new")
            lab.note("successor crashed after freeze")
        if scenario.startswith("succ"):
            ok = lab.until(lambda: lab.obs.reg.s["ocgp"]["freeze"] is not None
                           and lab.obs.reg.s["ocgp"]["freeze"]["sealed"], limit)
            assert ok, "seal not reached without the successor"
            net.run(net.t + 30)
            wait = transition_wait(lab.obs.reg, ready_signers=set().union(
                *[set(v) for v in lab.obs.ready_sigs.values()]) if lab.obs.ready_sigs else set())
            res["waiting"] = {"version": lab.obs.config().version, "phase": wait["phase"], "reason": wait["reason"]}
            assert lab.obs.config().version == 0 and wait["phase"] == "await-ready", wait
            lab.note("waiting for successor")
            lab.restart("new")
            lab.note("successor returned")
        first = lab.until(lambda: lab.obs.config().version == 1, limit)
        res.update(advanced=first, t_version1=round(net.t - start, 2) if first else None,
                   version=lab.obs.config().version, rounds=lab.obs.reg.s["rounds"])
        live_seats = [s for s in SEATS if s not in net.crashed]
        res["capacity_old"] = capacity_diagnosis(lab.obs.reg.config(0), live_seats)["capacity"]
        if not first:
            # safe wait: no configuration change anywhere, payment still open, balances intact
            res["wait"] = transition_wait(lab.obs.reg, reachable=live_seats)
            res["unique"] = lab.unique_history()
            res["conserved"] = all(n.ledger.supply()["conserved"] for n in lab.live())
            res["paid"] = lab.tid in lab.obs.completed
            assert all(n.ledger.config().version == 0 for n in lab.live())
            return res
        assert lab.obs.reg.s["ocgp"]["carry"][lab.pending]["value"] == lab.tid
        assert lab.until(lambda: all(lab.tid in n.ledger.completed and n.ledger.config().version == 1
                                     for n in lab.live()), 80), "payment not completed everywhere"
        assert lab.until(lambda: lab.obs.reg.s["rounds"] >= 21, 80)
        newseat = net.nodes["new"].seat()
        res.update(newseat=newseat, paid=True, unique=lab.unique_history(),
                   conserved=all(n.ledger.supply()["conserved"] for n in lab.live()),
                   carried_v1=all(n.ledger.spent[lab.pending]["qc"]["version"] == 1 for n in lab.live()),
                   completed_once=all(sum(1 for t in n.ledger.completed if t == lab.tid) == 1 for n in lab.live()),
                   audited=lab.audit())
        lab.restart("reader")
        assert lab.tid in lab.obs.completed and lab.obs.supply()["conserved"] and not lab.obs.halted
        if newseat in down:
            # the former holder of the replaced seat comes back with its old key and catches up
            lab.restart(newseat)
            assert lab.until(lambda: net.nodes[newseat].ledger.config().version == 1
                             and lab.tid in net.nodes[newseat].ledger.completed, 60)
            res["old_holder_seat_after_return"] = net.nodes[newseat].seat()
        lab.note("done")
        return res
    finally:
        res["log"] = lab.log
        res["wall_seconds"] = round(time.time() - lab.t0, 1)
        res["messages"] = net.delivered
        lab.close()
