"""Integrated consensus engine (HotStuff-style, dual-floor, multi-instance).

One engine drives many independent *instances* ``(object, step)``: the
serialized registry steps and the one-shot coin objects. Per instance and
view:

    NEW-VIEW (view > 0) -> PROPOSE -> PREPARE votes -> prepare QC
    -> PRECOMMIT votes -> precommit QC (lock) -> COMMIT votes -> commit QC

* Every certificate uses the dual-floor predicate of the signers' config.
* Leaders rotate deterministically per (object, step, view); any honest node
  can become leader after a timeout, so no coordinator is trusted or needed.
* Timeouts only increase the view. They never change any threshold.
* COMMIT votes are broadcast to all guardians, so any node can assemble the
  commit certificate even if the leader disappears ("hidden certificates").
* The signer refuses any second vote in (instance, view, phase) and any second
  COMMIT value in an instance, across views (commit-once); see signer.py.
* Conflicting votes observed from the same key are turned into fraud proofs.

The engine is a deterministic state machine: inputs are messages and clock
ticks, outputs are messages. It performs no I/O; ``node`` wires it to P2P and
``sim`` to a simulated network.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..core import evidence as ev, messages as M, pq
from ..core.certs import MAX_VIEW, ConfigView, check_qc, check_sigs, qc_message
from ..core.codec import H, Reject, fields, hexstr, integer, require
from ..core.quorum import AQ7
from ..core.registry import REGISTRY
from .signer import Signer, SignOnceViolation

MAX_BUFFER_PER_INSTANCE = 64
MAX_BUFFER = 8192
MAX_VIEW_JUMP = 1024
DEFAULT_ROUTING = "v24"   # node-local dissemination policy; "v23" keeps the old all-to-all pattern


def leader(cfg: ConfigView, obj: str, step: int, view: int) -> str:
    elig = [s for s in cfg.geometry.seats if s in cfg.eligible]
    require(elig, "no eligible seats")
    return elig[int(H([M.PROTOCOL, "leader", obj, step, view]), 16) % len(elig)]


def collectors(cfg: ConfigView, obj: str, step: int, view: int, redundancy: int = 2,
               next_leader: str | None = None) -> list:
    """v0.24 commit-vote collectors: the view leader, optionally the next
    registry leader (it needs the votes as service evidence) and
    ``redundancy`` further seats in a deterministic per-instance order.

    Collectors carry no extra power: a commit certificate is valid only with
    the unchanged dual-floor quorum of signatures, whoever assembles it.
    If every collector fails, the instance times out and the next view
    re-certifies the locked value (commit-once permits the same value)."""
    elig = [s for s in cfg.geometry.seats if s in cfg.eligible]
    require(elig, "no eligible seats")
    out = [leader(cfg, obj, step, view)]
    if next_leader is not None and next_leader in cfg.eligible and next_leader not in out:
        out.append(next_leader)
    order = sorted(elig, key=lambda s: H([M.PROTOCOL, "collector", obj, step, view, s]))
    for s in order:
        if len(out) >= 1 + (next_leader is not None) + redundancy:
            break
        if s not in out:
            out.append(s)
    return out


def high_ref(qc):
    return None if qc is None else {"view": qc["view"], "value": qc["value"]}


@dataclass
class Ctx:
    """What the host (ledger) knows about an active instance."""
    obj: str
    step: int
    parent: str
    cfg: ConfigView
    kind: str  # "registry" | "coin"


@dataclass
class Inst:
    ctx: Ctx
    view: int = 0
    deadline: float = 0.0
    locked: dict | None = None
    high: dict | None = None
    high_body: object = None
    proposals: dict = field(default_factory=dict)       # view -> (body, ready, value)
    votes: dict = field(default_factory=dict)           # (view, phase, value) -> {seat: sig}
    newviews: dict = field(default_factory=dict)        # view -> {seat: (ref, sig, high, body)}
    qcs_sent: set = field(default_factory=set)
    proposed: set = field(default_factory=set)
    decided: bool = False
    peer_commit: bool = False          # v0.24: a commit certificate arrived from the network
    backup_due: float = 0.0            # v0.24: delayed broadcast of a backup collector
    backup_msg: dict | None = None
    started: bool = False
    sent: list = field(default_factory=list)     # v0.24: own messages of the current view
    sent_view: int = -1
    resend_at: float = float("inf")
    resends: int = 0
    waited_view: int = -1
    grace_view: int = -1


RESEND_MAX = 16
RESEND_ROUNDS = 3  # resends per view, at 1/4, 2/4 and 3/4 of the view timeout


class Engine:
    def __init__(self, host, signer: Signer | None, *, base_timeout: float = 4.0, clock=time.time):
        self.host = host
        self.signer = signer
        self.chain = host.chain
        self.base_timeout = base_timeout
        self.clock = clock
        self.inst: dict = {}
        self.buffer: dict = {}
        self.early_registry_commits: dict[tuple[str, int], dict[str, dict]] = {}
        self.buffered = 0
        self.seen_votes: dict = {}    # (obj, step, key, view, phase) -> vote record
        self.seen_commits: dict = {}  # (obj, step, key) -> vote record
        self.commit_votes: dict = {}  # (obj, step) -> {seat: [view, sig, value]}
        self.reported: set = set()
        self.stats = {"decided": 0, "views": 0, "rejected": 0, "evidence": 0,
                      "future_buffer_peak": 0, "future_buffer_dropped": 0}
        # v0.24 dissemination policy (transport only; no signed data changes).
        # "v23": commit votes and certificates to every guardian (O(n^2) QCs).
        # "v24": commit votes to deterministic collectors, one certificate per
        # collector, no re-broadcast of received certificates by the engine,
        # light NEW-VIEW copies for view synchronisation.
        self.routing = DEFAULT_ROUTING
        self.redundancy = 2
        # Optional local pacing. Never used to reject a proposal, vote or QC.
        self.coin_window = 0
        self.scheduled_coins = set()

    # ----------------------------------------------------------- utilities
    def me(self, cfg: ConfigView):
        if self.signer is None:
            return None
        seat = cfg.seat_of_key.get(self.signer.public)
        return seat if seat in cfg.eligible else None

    def _collectors(self, ctx: Ctx, view: int) -> list:
        nxt = None
        if ctx.kind == "registry":
            try:
                nxt = leader(ctx.cfg, ctx.obj, ctx.step + 1, 0)
            except Reject:
                nxt = None
        return collectors(ctx.cfg, ctx.obj, ctx.step, view, self.redundancy, nxt)

    def backup_delay(self) -> float:
        return max(0.25, self.base_timeout / 4)

    def timeout(self, view: int) -> float:
        return self.base_timeout * (2 ** min(view, 4))

    def _vote_fields(self, ctx: Ctx, view: int, phase: str, value: str) -> dict:
        return {"chain": self.chain, "obj": ctx.obj, "step": ctx.step, "parent": ctx.parent,
                "version": ctx.cfg.version, "config": ctx.cfg.digest, "view": view, "phase": phase,
                "value": value}

    def _get(self, obj: str, step: int):
        i = self.inst.get((obj, step))
        if i is not None and not i.decided:
            ctx = self.host.context(obj, step)
            if ctx is None:
                i.decided = True
                return None
            if ctx.cfg.version != i.ctx.cfg.version or ctx.parent != i.ctx.parent:
                # v0.23: votes, reports and proposals of another configuration
                # never mix with the new one (certificates are per configuration).
                i.ctx = ctx
                i.votes.clear()
                i.newviews.clear()
                i.qcs_sent.clear()
                i.proposals.clear()
            return i
        if i is not None:
            return None
        ctx = self.host.context(obj, step)
        if ctx is None:
            return None
        i = Inst(ctx)
        if self.signer is not None:
            st = self.signer.load_state(obj, step)
            i.locked, i.high, i.high_body, i.view = st["locked"], st["high"], st["high_body"], st["view"]
        self.inst[(obj, step)] = i
        return i

    def _buffer(self, key, msg):
        commits = self.early_registry_commits.get(key, {})
        prior_seat = msg["vote"].get("seat") if commits and msg["t"] == "vote" else None
        if type(prior_seat) is str and commits.get(prior_seat) == msg:
            return  # discard an identical retransmission without using a slot
        if self.buffered >= MAX_BUFFER:
            self.stats["future_buffer_dropped"] += 1
            return
        seat = self._early_commit_seat(key, msg)
        if seat is not None and seat not in commits:
            self.early_registry_commits.setdefault(key, {})[seat] = msg
        elif len(self.buffer.get(key, ())) < MAX_BUFFER_PER_INSTANCE:
            self.buffer.setdefault(key, []).append(msg)
        else:
            self.stats["future_buffer_dropped"] += 1
            return
        self.buffered += 1
        self.stats["future_buffer_peak"] = max(self.stats["future_buffer_peak"], self.buffered)

    def _early_commit_seat(self, key, msg):
        if key[0] != REGISTRY or msg["t"] != "vote":
            return None
        vote = msg["vote"]
        if (not fields(vote, "chain obj step parent version config view phase value seat sig")
                or vote["phase"] != "commit" or vote["chain"] != self.chain):
            return None
        try:
            cfg = self.host.config(None)
        except (AttributeError, LookupError):
            return None
        if cfg is None or cfg.geometry.rule != AQ7:
            return None
        seat = vote["seat"]
        if (vote["config"] == cfg.digest and integer(vote["version"], cfg.version, cfg.version)
                and type(seat) is str and seat in cfg.eligible and integer(vote["view"], 0, MAX_VIEW)
                and hexstr(vote["parent"], 32) and hexstr(vote["value"], 32)
                and pq.verify(cfg.key_of[seat], ev.message(vote), vote["sig"])):
            return seat
        return None

    # --------------------------------------------------------------- start
    def start(self, obj: str, step: int, now: float | None = None) -> list:
        """Host signals that work exists for this instance."""
        now = self.clock() if now is None else now
        i = self._get(obj, step)
        if i is None or i.started:
            return []
        i.started = True
        i.deadline = now + self.timeout(i.view)
        out = []
        try:
            if i.view == 0:
                out += self._try_propose(i, 0, now)
            else:
                out += self._send_newview(i, now)
        except (Reject, SignOnceViolation):
            # e.g. restarted leader that already voted in this view: wait for
            # the timeout and continue in the next view; never equivocate.
            i.proposed.add(i.view)
        out += self._drain(obj, step, now)
        return out

    def _take_buffer(self, key):
        msgs = self.buffer.pop(key, [])
        msgs.extend(self.early_registry_commits.pop(key, {}).values())
        self.buffered -= len(msgs)
        return msgs

    def _drain(self, obj, step, now):
        out = []
        for m in self._take_buffer((obj, step)):
            out += self.handle(m, now)
        return out

    # ---------------------------------------------------------------- tick
    def tick(self, now: float | None = None) -> list:
        now = self.clock() if now is None else now
        out = self._tick(now)
        self._remember(out, now)
        for i in self.inst.values():
            # v0.24: resend this node's own messages of the current view up to
            # RESEND_ROUNDS times before the view timeout. Identical signed bytes, so a peer
            # that already has them drops the copy; one that lost them (queue
            # drop, broken session, lossy link) can still complete the view.
            if self.coin_window and i.ctx.kind == "coin" and i.ctx.obj not in self.scheduled_coins:
                continue
            if not i.decided and i.sent and now >= i.resend_at:
                out.extend(i.sent)
                i.resends += 1
                gap = self.timeout(i.view) / (RESEND_ROUNDS + 1)
                i.resend_at = now + gap if i.resends < RESEND_ROUNDS else float("inf")
                self.stats["resent"] = self.stats.get("resent", 0) + len(i.sent)
        return out

    def _remember(self, out, now):
        for dest, msg in out:
            t = msg.get("t")
            if t not in ("proposal", "vote", "newview", "qc"):
                continue
            src = msg["vote"] if t == "vote" else msg
            i = self.inst.get((src.get("obj"), src.get("step")))
            if i is None or i.decided:
                continue
            if i.sent_view != i.view:
                i.sent, i.sent_view, i.resends = [], i.view, 0
                i.resend_at = now + self.timeout(i.view) / (RESEND_ROUNDS + 1)
            if len(i.sent) < RESEND_MAX:
                i.sent.append((dest, msg))

    def _schedule(self, wanted, now):
        """Bound local coin timers, independently of register progress.

        Select the same inputs on peers with the same pending set, regardless
        of arrival order. Change the starting point periodically so an input
        that cannot finish does not permanently occupy the window. A change
        affects only timer work, never locks or certificate acceptance.
        """
        if not self.coin_window:
            return wanted
        coins = {obj for obj, step in wanted if obj != REGISTRY}
        coins.update(i.ctx.obj for i in self.inst.values()
                     if i.ctx.kind == "coin" and i.started and not i.decided)
        if len(coins) > self.coin_window:
            epoch = int(now // (2 * self.timeout(4)))
            coins = set(sorted(coins, key=lambda obj: H([epoch, obj]))[:self.coin_window])
        self.scheduled_coins = coins
        return [(obj, step) for obj, step in wanted if obj == REGISTRY or obj in coins]

    def _tick(self, now) -> list:
        out = []
        wanted = list(self.host.wanted(now))
        for obj, step in self._schedule(wanted, now):
            out += self.start(obj, step, now)
        for key in self.buffer.keys() | self.early_registry_commits.keys():
            if self._get(*key) is not None:
                out += self._drain(*key, now)
            elif not self.host.is_future(*key):
                self._take_buffer(key)
        for key, i in list(self.inst.items()):
            if i.backup_msg is not None and now >= i.backup_due:
                if not i.peer_commit:
                    out.append(("guardians", i.backup_msg))
                    self.stats["backup_certificates"] = self.stats.get("backup_certificates", 0) + 1
                i.backup_msg = None
            if i.decided:
                # A backup collector may still owe a delayed certificate.
                if i.backup_msg is None:
                    del self.inst[key]
                continue
            # A synchronized decision can retire an instance outside _decide.
            if self.host.context(*key) is None:
                del self.inst[key]
                continue
            # _on_newview ignores v < current unconditionally. These signed
            # reports can be large and cannot be used in a newer proposal.
            for view in list(i.newviews):
                if view < i.view:
                    del i.newviews[view]
            if self.coin_window and i.ctx.kind == "coin" and i.ctx.obj not in self.scheduled_coins:
                continue
            try:
                out += self._tick_instance(i, now)
            except (Reject, SignOnceViolation, KeyError, TypeError, ValueError):
                self.stats["rejected"] += 1
        return out

    def _coin_catchup(self, i: Inst, now: float):
        """Local timer synchronisation for fragmented NEW-VIEW arrivals.

        Count each verified sender once, at its highest observed view.
        Never combine messages across views to justify a proposal or vote.
        A minority ahead cannot pull the group up to its own maximum.
        """
        geo = i.ctx.cfg.geometry
        threshold = geo.n - geo.flat + 1
        senders = set()
        for view in sorted(i.newviews, reverse=True):
            if view <= i.view:
                break
            senders.update(i.newviews[view])
            if len(senders) >= threshold:
                self.signer.enter_view(i.ctx.obj, i.ctx.step, view)
                i.view = view
                i.deadline = now + self.timeout(view)
                self.stats["coin_catchups"] = self.stats.get("coin_catchups", 0) + 1
                return self._send_newview(i, now)
        return None

    def _tick_instance(self, i: Inst, now) -> list:
        if (self.coin_window and i.started and i.ctx.kind == "coin"
                and i.ctx.cfg.geometry.rule == AQ7 and self.me(i.ctx.cfg) is not None):
            out = self._coin_catchup(i, now)
            if out is not None:
                return out
        if i.started and now >= i.deadline:
            # A small group can start on local work before the rest. Once all
            # timeouts hit the cap, advancing at equal speed preserves that
            # offset forever. Give slower seats one extra timeout to arrive.
            # Only verified, distinct NEW-VIEW senders count. No vote or
            # threshold changes, and even an isolated seat eventually moves.
            geo = i.ctx.cfg.geometry
            if ((i.ctx.obj == REGISTRY or self.coin_window) and geo.rule == AQ7 and i.view > 0
                    and i.waited_view != i.view and self.me(i.ctx.cfg) is not None
                    and len(i.newviews.get(i.view, {})) < geo.n - geo.flat + 1):
                i.waited_view = i.view
                i.deadline = now + self.timeout(i.view)
                counter = "registry_waits" if i.ctx.obj == REGISTRY else "coin_waits"
                self.stats[counter] = self.stats.get(counter, 0) + 1
                return self._send_newview(i, now)
            i.view += 1
            self.stats["views"] += 1
            if self.signer is not None:
                self.signer.enter_view(i.ctx.obj, i.ctx.step, i.view)
            i.deadline = now + self.timeout(i.view)
            return self._send_newview(i, now)
        if i.started and i.view == 0 and (0 not in i.proposed):
            return self._try_propose(i, 0, now)
        return []

    def _send_newview(self, i: Inst, now) -> list:
        me = self.me(i.ctx.cfg)
        if me is None:
            return []
        ctx = i.ctx
        ref = high_ref(i.high)
        sig = self.signer.sign_new_view(M.new_view(self.chain, ctx.obj, ctx.step, ctx.parent, ctx.cfg.version,
                                                   ctx.cfg.digest, i.view, ref))
        msg = {"t": "newview", "obj": ctx.obj, "step": ctx.step, "view": i.view, "seat": me, "ref": ref,
               "high": i.high, "body": i.high_body if i.high else None, "sig": sig,
               "version": ctx.cfg.version}
        # Broadcast: the leader aggregates, everybody else uses it for view sync.
        if self.routing == "v24":
            ld = leader(ctx.cfg, ctx.obj, ctx.step, i.view)
            out = [] if ld == me else [(ld, msg)]
            if ref is not None:
                light = dict(msg, high=None, body=None)
                out.append(("guardians", light))
            else:
                out.append(("guardians", msg))
            return out + self._on_newview(msg, now)
        return [("guardians", msg)] + self._on_newview(msg, now)

    # ------------------------------------------------------------ dispatch
    def handle(self, msg: dict, now: float | None = None) -> list:
        now = self.clock() if now is None else now
        out = self._handle(msg, now)
        self._remember(out, now)
        return out

    def _handle(self, msg: dict, now: float) -> list:
        try:
            require(type(msg) is dict and msg.get("t") in ("proposal", "vote", "qc", "newview"), "message type")
            if msg["t"] == "vote":
                v = msg.get("vote")
                require(type(v) is dict, "vote")
                obj, step = v.get("obj"), v.get("step")
            else:
                obj, step = msg.get("obj"), msg.get("step")
            require(hexstr(obj, 32) and integer(step), "instance")
            i = self._get(obj, step)
            if i is None:
                done = self.inst.get((obj, step))
                if done is not None and done.backup_msg is not None and msg["t"] == "qc":
                    self._note_peer_commit(done, msg)
                if self.host.is_future(obj, step):
                    self._buffer((obj, step), msg)
                elif msg["t"] == "vote":
                    self._observe_late_vote(msg["vote"])
                return []
            return getattr(self, "_on_" + msg["t"])(msg, now)
        except (Reject, SignOnceViolation, KeyError, TypeError, ValueError):
            self.stats["rejected"] += 1
            return []

    # ------------------------------------------------------------ proposals
    def _try_propose(self, i: Inst, view: int, now, justify=None, body=None, ready=None) -> list:
        me = self.me(i.ctx.cfg)
        if me is None or leader(i.ctx.cfg, i.ctx.obj, i.ctx.step, view) != me or view in i.proposed:
            return []
        if body is None:
            p = self.host.proposal(i.ctx.obj, i.ctx.step, now)
            if p is None:
                return []
            body, ready = p
        try:
            value = self.host.validate(i.ctx.obj, i.ctx.step, body, ready, now, fresh=justify is None or
                                       justify.get("high") is None)
        except Reject:
            return []
        i.proposed.add(view)
        msg = {"t": "proposal", "obj": i.ctx.obj, "step": i.ctx.step, "view": view, "body": body,
               "ready": ready, "justify": justify, "version": i.ctx.cfg.version}
        out = [("guardians", msg)]
        out += self._on_proposal(msg, now, own=True)
        return out

    def _check_justify(self, i: Inst, view: int, j):
        """Quorum of signed NEW-VIEW reports for ``view``; returns highest QC."""
        require(fields(j, "reports high"), "justification fields")
        cfg = i.ctx.cfg
        reports = j["reports"]
        require(type(reports) is list, "reports")
        seats, highest = [], None
        for item in reports:
            require(type(item) is list and len(item) == 3, "report")
            seat, ref, sig = item
            require(seat in cfg.eligible, "reporter not eligible")
            m = M.new_view(self.chain, i.ctx.obj, i.ctx.step, i.ctx.parent, cfg.version, cfg.digest, view, ref)
            require(pq.verify(cfg.key_of[seat], m, sig), "new-view signature")
            if ref is not None:
                require(fields(ref, "view value") and integer(ref["view"], 0, view - 1) and hexstr(ref["value"], 32),
                        "high reference")
                if highest is None or ref["view"] > highest["view"]:
                    highest = ref
                elif ref["view"] == highest["view"]:
                    require(ref["value"] == highest["value"], "conflicting high certificates")
            seats.append(seat)
        require(seats == sorted(set(seats)) and cfg.geometry.satisfied(seats), "new-view quorum")
        if highest is None:
            require(j["high"] is None, "unexpected high certificate")
            return None
        q = j["high"]
        require(type(q) is dict and high_ref(q) == highest, "high certificate missing")
        check_qc(q, self.host.config(q["version"]), chain=self.chain, obj=i.ctx.obj, step=i.ctx.step,
                 parent=i.ctx.parent, phase="prepare", value=highest["value"])
        return q

    def _on_proposal(self, msg, now, own=False) -> list:
        require(fields(msg, "t obj step view body ready justify version"), "proposal fields")
        i = self._get(msg["obj"], msg["step"])
        view = msg["view"]
        require(i is not None and integer(view, 0) and view - i.view <= MAX_VIEW_JUMP, "proposal view")
        if view < i.view or i.decided:
            return []
        cfg = i.ctx.cfg
        require(msg["version"] == cfg.version, "proposal under another configuration version")
        ld = leader(cfg, i.ctx.obj, i.ctx.step, view)
        highest = None
        if view > 0:
            highest = self._check_justify(i, view, msg["justify"])
        else:
            require(msg["justify"] is None, "view 0 has no justification")
        # A value already backed by a prepare QC was time-checked by a quorum;
        # local freshness rules apply only to new values.
        value = self.host.validate(i.ctx.obj, i.ctx.step, msg["body"], msg["ready"], now, fresh=highest is None)
        if highest is not None:
            require(highest["value"] == value, "proposal ignores the highest certified value")
        if view > i.view:
            i.view = view
            i.deadline = now + self.timeout(view)
        i.proposals[view] = (msg["body"], msg["ready"], value)
        i.started = True
        if not i.deadline:
            i.deadline = now + self.timeout(view)
        # HotStuff safety rule
        if i.locked is not None and i.locked["value"] != value:
            if highest is None or highest["view"] <= i.locked["view"]:
                return []
        me = self.me(cfg)
        if me is None:
            return []
        sig = self.signer.vote(self._vote_fields(i.ctx, view, "prepare", value))
        # WAN-003: a valid proposal can arrive at the timeout boundary.
        # Allow one base interval for the remaining phases. Only a local
        # prepare vote qualifies and retransmissions cannot extend it again.
        if cfg.geometry.rule == AQ7 and view > i.grace_view:
            i.grace_view = view
            i.deadline = max(i.deadline, now + self.base_timeout)
        vote = dict(self._vote_fields(i.ctx, view, "prepare", value), seat=me, sig=sig)
        if ld == me:
            return self._on_vote({"t": "vote", "vote": vote}, now)
        return [(ld, {"t": "vote", "vote": vote})]

    # ---------------------------------------------------------------- votes
    def _check_vote(self, i: Inst, v: dict) -> None:
        require(fields(v, "chain obj step parent version config view phase value seat sig"), "vote fields")
        cfg = i.ctx.cfg
        require(v["chain"] == self.chain and v["parent"] == i.ctx.parent, "vote instance")
        require(v["version"] == cfg.version and v["config"] == cfg.digest, "vote configuration")
        require(v["seat"] in cfg.eligible and v["phase"] in M.PHASES and integer(v["view"], 0, MAX_VIEW) and hexstr(v["value"],32), "vote signer")
        key = cfg.key_of[v["seat"]]
        require(pq.verify(key, ev.message(v), v["sig"]), "vote signature")
        self._record(key, v)

    def _record(self, key: str, v: dict) -> None:
        """Remember votes; turn forbidden pairs into fraud proofs."""
        rec = {k: v[k] for k in ev.VOTE_FIELDS.split()}
        previous = self.host.prior_vote(key, v)
        if previous and previous[0]["value"] != rec["value"]:
            self._evidence(key, previous, (rec, v["sig"]))
        k1 = (v["obj"], v["step"], key, v["view"], v["phase"])
        old = self.seen_votes.get(k1)
        if old is None:
            if len(self.seen_votes) >= 8192:
                self.seen_votes.pop(next(iter(self.seen_votes)))
            self.seen_votes[k1] = (rec, v["sig"])
        elif old[0]["value"] != rec["value"]:
            self._evidence(key, old, (rec, v["sig"]))
        if v["phase"] == "commit":
            k2 = (v["obj"], v["step"], key)
            old = self.seen_commits.get(k2)
            if old is None:
                if len(self.seen_commits) >= 8192:
                    self.seen_commits.pop(next(iter(self.seen_commits)))
                self.seen_commits[k2] = (rec, v["sig"])
            elif old[0]["value"] != rec["value"]:
                self._evidence(key, old, (rec, v["sig"]))
            if len(self.commit_votes) >= 256 and (v["obj"], v["step"]) not in self.commit_votes:
                self.commit_votes.pop(next(iter(self.commit_votes)))
            cv = self.commit_votes.setdefault((v["obj"], v["step"]), {})
            cv.setdefault(v["seat"], [v["view"], v["sig"], v["value"]])
            self.host.record_service_vote(v)

    def _evidence(self, key, a, b) -> None:
        proof = ev.make(key, a[0], a[1], b[0], b[1])
        try:
            info = ev.verify(proof, self.chain)
        except Reject:
            return
        if info["id"] not in self.reported:
            self.reported.add(info["id"])
            self.stats["evidence"] += 1
            self.host.evidence(proof)

    def _observe_late_vote(self, v: dict) -> None:
        """Votes for finished instances still feed fraud detection and service proofs."""
        try:
            require(fields(v, "chain obj step parent version config view phase value seat sig")
                    and v["chain"] == self.chain and integer(v["view"],0,MAX_VIEW)
                    and v["phase"] in M.PHASES and hexstr(v["parent"],32) and hexstr(v["value"],32),
                    "late vote fields")
            cfg = self.host.config(v["version"])
            require(v["seat"] in cfg.eligible and v["config"] == cfg.digest, "late vote signer")
            key = cfg.key_of[v["seat"]]
            require(pq.verify(key, ev.message(v), v["sig"]), "late vote signature")
            self._record(key, v)
        except (Reject, KeyError, TypeError):
            pass

    def _on_vote(self, msg, now) -> list:
        v = msg["vote"]
        i = self._get(v["obj"], v["step"])
        self._check_vote(i, v)
        k = (v["view"], v["phase"], v["value"])
        bucket = i.votes.setdefault(k, {})
        bucket[v["seat"]] = v["sig"]
        if k in i.qcs_sent or not i.ctx.cfg.geometry.satisfied(bucket):
            return []
        if v["phase"] != "commit" and leader(i.ctx.cfg, i.ctx.obj, i.ctx.step, v["view"]) != self.me(i.ctx.cfg):
            return []
        if v["phase"] == "commit" and self.routing == "v24" and \
                self.me(i.ctx.cfg) not in self._collectors(i.ctx, v["view"]):
            return []
        prop = i.proposals.get(v["view"])
        if prop is None or prop[2] != v["value"]:
            return []
        i.qcs_sent.add(k)
        q = dict(self._vote_fields(i.ctx, v["view"], v["phase"], v["value"]))
        q["sigs"] = [[s, bucket[s]] for s in sorted(bucket)]
        m = {"t": "qc", "obj": i.ctx.obj, "step": i.ctx.step, "qc": q, "body": prop[0], "ready": prop[1]}
        if self.routing == "v24" and v["phase"] != "commit":
            # v0.24: prepare/precommit certificates refer to the proposal of the
            # same view by value; the leader sent that proposal first on the
            # same ordered sessions. Commit certificates stay self-contained.
            m = dict(m, body=None, ready=None)
        if self.routing == "v24" and v["phase"] == "commit" and \
                leader(i.ctx.cfg, i.ctx.obj, i.ctx.step, v["view"]) != self.me(i.ctx.cfg):
            # Backup collector: decide locally, broadcast only if no other
            # certificate for this instance arrives within the backup delay.
            i.backup_msg = m
            i.backup_due = now + self.backup_delay()
            return self._on_qc(m, now, own=True)
        return [("guardians", m)] + self._on_qc(m, now, own=True)

    # ----------------------------------------------------------- QCs
    def _on_qc(self, msg, now, own: bool = False) -> list:
        require(fields(msg, "t obj step qc body ready"), "qc fields")
        i = self._get(msg["obj"], msg["step"])
        q = msg["qc"]
        require(i is not None and type(q) is dict, "qc instance")
        phase = q.get("phase")
        cfg = i.ctx.cfg if q.get("version") == i.ctx.cfg.version else self.host.config(q.get("version"))
        check_qc(q, cfg, chain=self.chain, obj=i.ctx.obj, step=i.ctx.step, parent=i.ctx.parent, phase=phase)
        if msg["body"] is None and phase != "commit":
            prop = i.proposals.get(q["view"])
            require(prop is not None and prop[2] == q["value"], "certificate refers to an unknown proposal")
            msg = dict(msg, body=prop[0], ready=prop[1])
        value = self.host.validate(i.ctx.obj, i.ctx.step, msg["body"], msg["ready"], now, fresh=False)
        require(value == q["value"], "qc body mismatch")
        view = q["view"]
        if phase == "commit":
            if not own:
                i.peer_commit = True
            return self._decide(i, msg["body"], msg["ready"], q)
        if q["version"] != i.ctx.cfg.version or view < i.view:
            return []
        if view > i.view:
            i.view = view
            i.deadline = now + self.timeout(view)
        i.proposals.setdefault(view, (msg["body"], msg["ready"], value))
        me = self.me(i.ctx.cfg)
        ld = leader(i.ctx.cfg, i.ctx.obj, i.ctx.step, view)
        if phase == "prepare":
            if i.locked is not None and i.locked["value"] != value and view <= i.locked["view"]:
                return []
            if i.high is None or view > i.high["view"]:
                i.high, i.high_body = q, {"body": msg["body"], "ready": msg["ready"]}
            if me is None:
                return []
            sig = self.signer.vote(self._vote_fields(i.ctx, view, "precommit", value), high=i.high,
                                   high_body=i.high_body)
            vote = dict(self._vote_fields(i.ctx, view, "precommit", value), seat=me, sig=sig)
            if ld == me:
                return self._on_vote({"t": "vote", "vote": vote}, now)
            return [(ld, {"t": "vote", "vote": vote})]
        # precommit QC -> lock, commit vote broadcast to everyone
        i.locked = {"view": view, "value": value}
        if me is None:
            return []
        sig = self.signer.vote(self._vote_fields(i.ctx, view, "commit", value), lock=i.locked,
                               commit_witness=(q, {"body": msg["body"], "ready": msg["ready"]})
                               if self.host.params.cooperative else None)
        vote = dict(self._vote_fields(i.ctx, view, "commit", value), seat=me, sig=sig)
        i.proposals.setdefault(view, (msg["body"], msg["ready"], value))
        if self.routing == "v24":
            m = {"t": "vote", "vote": vote}
            return [(c, m) for c in self._collectors(i.ctx, view) if c != me] + self._on_vote(m, now)
        return [("guardians", {"t": "vote", "vote": vote})] + self._on_vote({"t": "vote", "vote": vote}, now)

    def _note_peer_commit(self, i: Inst, msg) -> None:
        """A verified commit certificate from the network cancels a pending backup broadcast."""
        q = msg.get("qc")
        if type(q) is not dict or q.get("phase") != "commit":
            return
        try:
            cfg = self.host.config(q.get("version"))
            check_qc(q, cfg, chain=self.chain, obj=i.ctx.obj, step=i.ctx.step, parent=i.ctx.parent, phase="commit")
        except (Reject, KeyError, TypeError, ValueError):
            return
        i.peer_commit = True

    def _decide(self, i: Inst, body, ready, q, own: bool = False) -> list:
        if i.decided:
            return []
        self.host.decided(i.ctx.obj, i.ctx.step, body, ready, q)
        i.decided = True
        if self.signer is not None:
            # v0.22: lock and highest certificate of a decided instance are no longer
            # needed (commit-once and vote rows stay forever). Measured: about 72 KB per step.
            self.signer.prune(i.ctx.obj, i.ctx.step)
            if i.ctx.kind == "registry":
                self.signer.prune_below(i.ctx.obj, i.ctx.step)
        self.stats["decided"] += 1
        if self.routing == "v24":
            # The assembling collector already broadcast it; relays forward the
            # first copy per instance (node/p2p.py). Followers catch up by sync.
            return []
        return [("guardians", {"t": "qc", "obj": i.ctx.obj, "step": i.ctx.step, "qc": q, "body": body,
                               "ready": ready})]

    # ------------------------------------------------------------ new view
    def _on_newview(self, msg, now) -> list:
        require(fields(msg, "t obj step view seat ref high body sig version"), "new-view fields")
        i = self._get(msg["obj"], msg["step"])
        if i is None:
            return []
        cfg = i.ctx.cfg
        view = msg["view"]
        require(integer(view, 1) and msg["version"] == cfg.version and msg["seat"] in cfg.eligible, "new-view")
        if view < i.view or view - i.view > MAX_VIEW_JUMP:
            return []
        m = M.new_view(self.chain, i.ctx.obj, i.ctx.step, i.ctx.parent, cfg.version, cfg.digest, view, msg["ref"])
        require(pq.verify(cfg.key_of[msg["seat"]], m, msg["sig"]), "new-view signature")
        out = []
        seen = i.newviews.setdefault(view, {})
        first = msg["seat"] not in seen
        # View synchronisation: once more seats than can be faulty-or-absent
        # (n - F + 1) moved to a higher view, follow them. Never lowers anything.
        if first and view > i.view:
            seen_tmp = set(seen) | {msg["seat"]}
            if len(seen_tmp) >= cfg.geometry.n - cfg.geometry.flat + 1:
                i.view = view
                i.started = True
                i.deadline = now + self.timeout(view)
                if self.signer is not None:
                    self.signer.enter_view(i.ctx.obj, i.ctx.step, view)
                if self.me(cfg) is not None and self.me(cfg) not in seen:
                    seen[msg["seat"]] = msg
                    out += self._send_newview(i, now)
        if leader(cfg, i.ctx.obj, i.ctx.step, view) != self.me(cfg) or view in i.proposed:
            seen.setdefault(msg["seat"], msg)
            return out
        if msg["ref"] is not None and msg["high"] is None:
            # v0.24 light copy (view synchronisation only). The leader waits for
            # the full report with the certificate, sent to it directly.
            return out
        ref = msg["ref"]
        if ref is not None:
            q = msg["high"]
            require(type(q) is dict and high_ref(q) == ref, "new-view high certificate")
            check_qc(q, self.host.config(q["version"]), chain=self.chain, obj=i.ctx.obj, step=i.ctx.step,
                     parent=i.ctx.parent, phase="prepare", value=ref["value"])
            require(self.host.validate(i.ctx.obj, i.ctx.step, msg["body"]["body"], msg["body"]["ready"], now,
                                       fresh=False) == ref["value"], "new-view body")
        nv = i.newviews.setdefault(view, {})
        nv[msg["seat"]] = msg
        if not cfg.geometry.satisfied(nv):
            return out
        reports = [[s, nv[s]["ref"], nv[s]["sig"]] for s in sorted(nv)]
        best = None
        for s in nv.values():
            if s["ref"] is not None and (best is None or s["ref"]["view"] > best["ref"]["view"]):
                best = s
        justify = {"reports": reports, "high": None if best is None else best["high"]}
        if view > i.view:
            i.view = view
            i.deadline = now + self.timeout(view)
        if best is None:
            return out + self._try_propose(i, view, now, justify)
        return out + self._try_propose(i, view, now, justify, best["body"]["body"], best["body"]["ready"])
