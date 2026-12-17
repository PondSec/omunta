"""Pre-registered sanction experiments for v0.25 (isolated local test networks).

Every trial runs real node logic (``NodeLogic``: ML-DSA-65 signatures,
SQLite ledgers, persistent signer journals) in the deterministic
discrete-event simulator ``omunta.sim.SimNet`` with a ``v25-secure``
accelerated genesis, disposable keys and worthless test coins. Nothing
leaves the process; no real network is touched.

Groups (42 pre-defined trials each, seeds fixed in the plan):

  A  normal operation        proof handed to a random node at once
  B  restart / persistence   the receiving node and one other guardian
                             crash after the proof arrived and restart
                             from their SQLite files
  C  guardian change         the offender's mandate ends by a certified
                             OCGP handover (a new member takes its seat);
                             the proof for a vote from its mandate arrives
                             after the handover
  D  delayed delivery        the proof is withheld for a seeded delay
                             inside the evidence window and the network
                             has 5 % loss and 50-500 ms latency

The synthetic proof is two COMMIT votes for the same registry step with
different values, both signed with the offender's real test key. Success
requires all eight criteria of docs/v25/STATISTICAL_METHODS.md; any trial
that does not finish counts as a failure (never as a success).

    python tools/v25/sanction_trials.py plan   --out research/v25/sanction-plan.json
    python tools/v25/sanction_trials.py run    --plan research/v25/sanction-plan.json \
                                               --out research/v25/sanction-trials.jsonl [--jobs 4]
    python tools/v25/sanction_trials.py report --plan … --trials … --out research/v25/sanction-report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from omunta import devnet, sim  # noqa: E402
from omunta.core import evidence as ev, params as P, pq  # noqa: E402
from omunta.core.codec import H, Reject  # noqa: E402
from omunta.core.registry import REGISTRY, Registry  # noqa: E402
from omunta.ledger import Ledger  # noqa: E402
from omunta.node.logic import NodeLogic  # noqa: E402

GROUPS = ("A-normal", "B-restart", "C-handover", "D-delay")
PER_GROUP = 42
CONFIG = {"sizes": [4], "round_seconds": 1, "obligation_rounds": 6, "evidence_window": 6, "lock_rounds": 18,
          "base_timeout": 1.0, "latency": [0.01, 0.05], "full_nodes": 1, "min_effective_loss": "4/5",
          "admissions_per_election": 1, "rotation_k": 1}
# Series 1 (seeds 25000+) ran with two harness defects in group C (see
# research/v25/SANCTION_EXPERIMENTS.md); it is kept and reported unchanged.
SERIES = "s2"
SEED_BASE = {"s1": 25_000, "s2": 26_000}
CRITERIA = ("proof_valid", "validated_by_all", "final_before_deadline", "reserve_accounted",
            "effective_loss", "supply_conserved", "no_uninvolved_sanction", "restart_reproducible")


def config_hash(group: str) -> str:
    return hashlib.sha256(json.dumps([CONFIG, group], sort_keys=True).encode()).hexdigest()[:16]


def git_revision() -> str:
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


# ----------------------------------------------------------------- network
class Lab:
    def __init__(self, seed: int, tmp: str, *, loss=0.0, latency=None, with_member=False):
        c = CONFIG
        self.params = P.cooperative(c["round_seconds"], profile="v25-secure", obligation_rounds=c["obligation_rounds"],
                                    evidence_window=c["evidence_window"], lock_rounds=c["lock_rounds"],
                                    qualification_min_rounds=0, qualification_min_tasks=0,
                                    admissions_per_election=c["admissions_per_election"], rotation_k=c["rotation_k"])
        random.seed(seed)       # devnet key generation uses os.urandom; seeds drive scheduling only
        self.ops = devnet.make_operators(list(c["sizes"]))
        roster = [dict(service_key=pq.public_key(pq.new_seed()), payout_key=pq.public_key(pq.new_seed()))
                  for _ in range(c["full_nodes"])]
        self.genesis = devnet.make_genesis(self.ops, params=self.params, start_unix=1000, full_rewards=roster)
        self.net = sim.SimNet(seed=seed, start=1000.0, loss=loss, latency=tuple(latency or c["latency"]))
        self.tmp = tmp
        self.seeds = {o.seat: o.guardian_seed for o in self.ops}
        self.seeds["observer"] = None
        self.member = None
        if with_member:
            g, p, n = pq.new_seed(), pq.new_seed(), pq.new_seed()
            self.member = {"seeds": {"guardian": g, "payout": p, "p2p": n},
                           "keys": {"guardian": pq.public_key(g), "payout": pq.public_key(p), "p2p": pq.public_key(n)},
                           "cid": pq.key_id(pq.public_key(g))}
            self.seeds["member"] = g
        for name, seed in self.seeds.items():
            self.net.add(name, self.make(name, seed))

    def make(self, name, seed):
        return NodeLogic(self.genesis, db_path=os.path.join(self.tmp, f"{name}.ledger"), guardian_seed=seed,
                         signer_path=os.path.join(self.tmp, f"{name}.signer") if seed else ":memory:",
                         clock=self.net.clock, base_timeout=CONFIG["base_timeout"], name=name)

    def restart(self, name):
        old = self.net.nodes[name]
        old.ledger.close()
        if old.signer:
            old.signer.close()
        self.net.restart(name, self.make(name, self.seeds[name]))

    def close(self):
        for node in self.net.nodes.values():
            try:
                node.ledger.close()
                if node.signer:
                    node.signer.close()
            except Exception:  # noqa: BLE001
                pass

    def led(self, name="observer"):
        return self.net.nodes[name].ledger

    def until(self, check, seconds):
        limit = self.net.t + seconds
        while not check() and self.net.t < limit:
            self.net.run(self.net.t + 0.25)
        return check()

    # ------------------------------------------------------------ admission
    def admit_member(self):
        from omunta.ocgp import messages as OM
        led = self.led()
        s = led.reg.s
        body = {"credential": None, "region": "r0", "keys": self.member["keys"], "endpoint": None,
                "label": "member", "registry_head": s["head"], "epoch": s["ocgp"]["election"],
                "expires": s["rounds"] + 10, "service": None, "disclosure": None}
        m = OM.application(led.chain, body)
        sigs = {k: pq.sign(self.member["seeds"][k], m) for k in ("guardian", "payout", "p2p")}
        h = OM.application_hash(led.chain, body)
        self.net.submit("observer", {"t": "change", "change": {"kind": "apply", "application": body, "sigs": sigs}})
        guardians = [o.seat for o in self.ops]
        if not self.until(lambda: all(h in self.led(n).reg.s["ocgp"]["apps"] for n in guardians), 30):
            return False
        for seat in guardians[:3]:
            msg = self.net.nodes[seat].endorse(h, self.member["cid"], "accept", "ok")
            self.net.route(seat, [("all", msg)])
        return self.until(lambda: self.member["cid"] in self.led().reg.s["ocgp"]["members"], 30)


def make_proof(led, offender):
    """Conflicting COMMIT votes of ``offender`` for the latest certified step."""
    rec = led.records[led.reg.step - 1]
    qc = rec["qc"]
    vote = {k: qc[k] for k in ev.VOTE_FIELDS.split()}
    vote["phase"] = "commit"
    other = dict(vote, value=H(["synthetic-conflict", vote["value"]]))
    return ev.make(offender.guardian_key, vote, pq.sign(offender.guardian_seed, ev.message(vote)),
                   other, pq.sign(offender.guardian_seed, ev.message(other)))


def replay_audit(genesis, led) -> tuple[bool, str]:
    """Independent replay of the observer's certified history."""
    from omunta.audit.reserve import ReserveAccounts
    reg = Registry(genesis)
    auditor = ReserveAccounts(genesis)
    try:
        for i in range(led.reg.step):
            rec = led.records[i]
            from omunta.core.registry import step_value
            eff = reg.apply(rec["body"], step_value(rec["body"]), rec["ready"])
            auditor.apply(rec["body"], eff)
            auditor.compare(reg.s)
        if reg.state_root() != led.reg.state_root():
            return False, "replayed state root differs"
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


# ------------------------------------------------------------------- trial
def run_trial(spec: dict) -> dict:
    group, seed = spec["group"], spec["seed"]
    rng = random.Random(seed)
    t0 = time.perf_counter()
    out = {"id": spec["id"], "group": group, "seed": seed, "config": config_hash(group), "status": "aborted",
           "criteria": {k: False for k in CRITERIA}, "notes": []}
    tmp = tempfile.mkdtemp(prefix="v25-trial-")
    lab = None
    try:
        loss, latency = (0.05, [0.05, 0.5]) if group == "D-delay" else (0.0, None)
        lab = Lab(seed, tmp, loss=loss, latency=latency, with_member=(group == "C-handover"))
        L, W = CONFIG["obligation_rounds"], CONFIG["evidence_window"]
        offender = lab.ops[0] if group == "C-handover" else lab.ops[rng.randrange(len(lab.ops))]
        out["offender_seat"] = offender.seat
        warm = rng.randrange(L, 3 * L)
        if not lab.until(lambda: lab.led().reg.s["rounds"] >= warm, warm * 4 + 30):
            out["notes"].append("warm-up did not reach the round")
            return out
        if group == "C-handover":
            if not lab.admit_member():
                out["notes"].append("member admission failed")
                return out
            # vote signed during the offender's mandate, proof only after its mandate ended.
            # Series 1 took the vote at round 19 and assumed the handover at the
            # first election; when the admission missed the snapshot cutoff the
            # handover came one election later, after the vote's deadline.
            # Series 2 waits until a plan that replaces the offender exists.
            def planned():
                plan = lab.led().reg.s["ocgp"]["plan"]
                return plan is not None and any(c[1] == offender.op_id for c in plan["changes"])
            if not lab.until(planned, 160):
                out["notes"].append("no plan replacing the offender")
                return out
            proof = make_proof(lab.led(), offender)
            r_vote = lab.led().reg.s["rounds"]
            if not lab.until(lambda: lab.led().reg.s["ops"][offender.op_id]["status"] == "member", 200):
                out["notes"].append("handover did not happen")
                return out
            out["handover_round"] = lab.led().reg.s["rounds"]
        else:
            proof = make_proof(lab.led(), offender)
            r_vote = lab.led().reg.s["rounds"]
        led = lab.led()
        s = led.reg.s
        epoch_vote = r_vote // L
        # the obligation that backs the vote's signing epoch
        backing = [ob for ob in s["reserve"]["open"].values()
                   if ob["op"] == offender.op_id and ob["epoch"] == epoch_vote]
        deadline = (epoch_vote + 1) * L + W
        intended = sum(ob["amount"] for ob in s["reserve"]["open"].values() if ob["op"] == offender.op_id)
        out.update(vote_round=r_vote, deadline=deadline, intended_loss=intended,
                   backing_amount=sum(ob["amount"] for ob in backing), locked_at_proof=s["ops"][offender.op_id]["locked"])
        try:
            info = ev.verify(proof, led.chain)
            out["criteria"]["proof_valid"] = info["kind"] == "conflicting-commit"
        except Reject as e:
            out["notes"].append(f"proof invalid: {e}")
        receiver = rng.choice(sorted(lab.net.nodes))
        delay = 0.0
        if group == "D-delay":
            slack = deadline - lab.led().reg.s["rounds"]
            delay = rng.uniform(0, max(0, slack - 4)) * CONFIG["round_seconds"]
            lab.net.run(lab.net.t + delay)
        out.update(receiver=receiver, delay_seconds=round(delay, 3), submit_round=lab.led().reg.s["rounds"])
        lab.net.submit(receiver, {"t": "evidence", "proof": proof})
        if group == "B-restart":
            lab.net.run(lab.net.t + rng.uniform(0.05, 0.6))
            others = [o.seat for o in lab.ops if o.seat not in (receiver,)]
            second = rng.choice(others)
            lab.net.crash(receiver)
            lab.net.crash(second)
            lab.net.run(lab.net.t + rng.uniform(0.5, 2.5))
            lab.restart(receiver)
            lab.restart(second)
            out["restarted"] = [receiver, second]
        names = sorted(lab.net.nodes)

        def convicted():
            return all(lab.led(n).reg.s["ops"][offender.op_id]["status"] == "banned" for n in names)
        # series 1 bug: this horizon could be <= 0 and the network got no time at all
        horizon = max(30, (deadline - lab.led().reg.s["rounds"] + 4) * CONFIG["round_seconds"] * 3 + 20)
        lab.until(convicted, horizon)
        led = lab.led()
        s = led.reg.s
        out["criteria"]["validated_by_all"] = convicted()
        # conviction round from the closed obligations (confiscated, never released)
        closed = [ob for ob in s["reserve"]["recent"] if ob["op"] == offender.op_id]
        conf = [ob for ob in closed if ob["status"] == "confiscated"]
        rel_backing = [ob for ob in closed if ob["status"] == "released" and ob["epoch"] == epoch_vote]
        conv_round = conf[0]["closed"] if conf else None
        out["conviction_round"] = conv_round
        out["criteria"]["final_before_deadline"] = bool(conf) and conv_round <= deadline and not rel_backing
        o = s["ops"][offender.op_id]
        conf_amount = sum(ob["amount"] for ob in conf)
        ok_audit, why = replay_audit(lab.genesis, led)
        if not ok_audit:
            out["notes"].append("audit: " + why)
        accounted = (ok_audit and o["locked"] == 0 and s["pool"] + sum(x["recycled"] for x in s["ops"].values())
                     >= o["penalty"] and o["penalty"] >= conf_amount and conf_amount >= out["backing_amount"])
        out["criteria"]["reserve_accounted"] = bool(accounted)
        out["confiscated_obligations"] = conf_amount
        out["penalty"] = o["penalty"]
        # effective loss: confiscated minus what other identities of the attacker
        # receive back from recycling (the attacker holds one seat here: 0)
        recaptured = 0
        if intended > 0:
            v = Fraction(min(intended, o["penalty"] - recaptured), intended)
            out["v"] = [v.numerator, v.denominator]
            out["criteria"]["effective_loss"] = v >= Fraction(CONFIG["min_effective_loss"])
        else:
            out["notes"].append("no bound reserve at proof time; loss not demonstrable")
        out["criteria"]["supply_conserved"] = all(lab.led(n).supply()["conserved"] for n in names) and all(
            (lab.led(n).reg.check_invariants() is None) for n in names)
        banned = {n: sorted(op for op, x in lab.led(n).reg.s["ops"].items() if x["status"] == "banned") for n in names}
        out["criteria"]["no_uninvolved_sanction"] = all(b == [offender.op_id] for b in banned.values())
        root = led.reg.state_root()
        step = led.reg.step
        led.close()
        again = Ledger(lab.genesis, os.path.join(tmp, "observer.ledger"))
        try:
            out["criteria"]["restart_reproducible"] = again.reg.step == step and again.reg.state_root() == root
        finally:
            again.close()
        lab.net.nodes["observer"].ledger = again  # closed; keeps lab.close() harmless
        out["fingerprint"] = root
        out["status"] = "complete"
        out["success"] = all(out["criteria"].values())
        return out
    except Exception as e:  # noqa: BLE001
        out["notes"].append(f"exception {type(e).__name__}: {e}")
        out["traceback"] = traceback.format_exc()[-2000:]
        return out
    finally:
        out.setdefault("success", False)
        out["wall_seconds"] = round(time.perf_counter() - t0, 3)
        if lab is not None:
            out["sim_seconds"] = round(lab.net.t - 1000.0, 3)
            lab.close()


# -------------------------------------------------------------- plan/run
def make_plan() -> dict:
    trials = []
    for gi, group in enumerate(GROUPS):
        for i in range(PER_GROUP):
            trials.append({"id": f"{SERIES}-{group[0]}{i + 1:02d}", "group": group,
                           "seed": SEED_BASE[SERIES] + 1_000 * gi + i})
    plan = {"version": "0.25", "series": SERIES, "groups": list(GROUPS), "per_group": PER_GROUP, "config": CONFIG,
            "criteria": list(CRITERIA), "alpha_total": "0.05", "correction": "bonferroni",
            "trials": trials, "git_revision": git_revision()}
    plan["hash"] = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return plan


def cmd_plan(a):
    plan = make_plan()
    with open(a.out, "w") as f:
        json.dump(plan, f, indent=1)
    print(a.out, plan["hash"])


def cmd_run(a):
    plan = json.load(open(a.plan))
    todo = [t for t in plan["trials"] if not a.only or t["group"] in a.only.split(",")]
    if a.limit:
        todo = todo[: a.limit]
    done = set()
    if os.path.exists(a.out) and a.resume:
        done = {json.loads(line)["id"] for line in open(a.out)}
    todo = [t for t in todo if t["id"] not in done]
    rev = git_revision()
    with open(a.out, "a") as f, ProcessPoolExecutor(a.jobs) as pool:
        for r in pool.map(run_trial, todo):
            r["git_revision"] = rev
            r["plan"] = plan["hash"]
            f.write(json.dumps(r, sort_keys=True) + "\n")
            f.flush()
            print(r["id"], r["status"], r["success"], r["wall_seconds"], r["notes"][:1], flush=True)


def cmd_report(a):
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from omunta.econ import stats as S
    plan = json.load(open(a.plan))
    rows = [json.loads(line) for line in open(a.trials)]
    by_id = {}
    for r in rows:
        by_id[r["id"]] = r          # last write wins only if re-run explicitly
    groups = {}
    vs = []
    audit = S.independence_audit([{"id": r["id"], "group": r["group"], "seed": r["seed"], "config": r["config"],
                                   "fingerprint": r.get("fingerprint")} for r in by_id.values()])
    kept = {t["id"] for t in audit["kept"]}
    for t in plan["trials"]:
        g = groups.setdefault(t["group"], {"planned": 0, "valid": 0, "successes": 0, "failures": 0, "aborted": 0,
                                           "missing": 0, "criteria_failed": {}})
        g["planned"] += 1
        r = by_id.get(t["id"])
        if r is None:
            g["missing"] += 1
            continue
        if t["id"] not in kept:
            continue
        g["valid"] += 1                   # pre-registered and executed: counts, success or not
        if r["status"] != "complete":
            g["aborted"] += 1
        if r.get("success"):
            g["successes"] += 1
            if r.get("v"):
                vs.append(Fraction(*r["v"]))
        else:
            g["failures"] += 1
            for k, ok in r["criteria"].items():
                if not ok:
                    g["criteria_failed"][k] = g["criteria_failed"].get(k, 0) + 1
    counts = {k: (v["successes"], v["valid"]) for k, v in groups.items()}
    b = S.group_bounds(counts, plan["alpha_total"])
    times = [r["wall_seconds"] for r in by_id.values()]
    report = {"version": "0.25", "scope": "lab-sim", "chain": None, "plan": plan["hash"],
              "git_revision": sorted({r.get("git_revision") for r in by_id.values()}),
              "planned_per_group": plan["per_group"], "alpha_total": plan["alpha_total"],
              "groups": groups, "independence": {"duplicates": audit["duplicates"],
                                                 "identical_traces": audit["identical_traces"],
                                                 "distinct_seeds": audit["distinct_seeds"]},
              "bounds": {k: {"lower": S.decimal(v["lower"]), "upper": S.decimal(v["upper"], up=True),
                             "point": None if v["point"] is None else S.decimal(v["point"])}
                         for k, v in b["groups"].items()},
              "combined_lower": S.decimal(b["combined_lower"]),
              "combined_lower_exact": [b["combined_lower"].numerator, b["combined_lower"].denominator],
              "v_observed": None if not vs else {"mean": [sum(vs).numerator * 1, sum(vs).denominator * len(vs)],
                                                 "min": [min(vs).numerator, min(vs).denominator],
                                                 "n": len(vs)},
              "model": {"P": "9/10", "V": "4/5", "source": "research requirement planning values (assumption)"},
              "period": {"wall_seconds_total": round(sum(times), 1), "trials": len(by_id)},
              "data_quality": "isolated deterministic simulation (SimNet) with real node logic and signatures; "
                              "one process, simulated latency/loss; not a field measurement",
              "config": plan["config"]}
    with open(a.out, "w") as f:
        json.dump(report, f, indent=1, sort_keys=True)
    print(json.dumps({k: report[k] for k in ("groups", "bounds", "combined_lower", "v_observed")}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("run")
    p.add_argument("--plan", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--only")
    p.add_argument("--limit", type=int)
    p.add_argument("--resume", action="store_true")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("report")
    p.add_argument("--plan", required=True)
    p.add_argument("--trials", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_report)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
