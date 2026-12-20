"""omuntad – the long-running Omunta node service.

Start-up sequence:
1. load config, verify the genesis file against the *pinned* fingerprint
   (refuse to start on mismatch; never accept a genesis from peers)
2. self-test the native PQ provider (no fallback)
3. open the verified ledger (replaying and re-verifying the stored history)
   and, if configured, the guardian signer journal
4. start P2P (public), the read API (local) and the admin socket (local)
5. tick the node logic; restart-safe at any point
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import socket
import sys
import time
import tomllib

from .. import __version__, keys as K
from ..core import genesis as G, pq
from ..core.codec import Reject, decode, encode, require
from ..core.registry import REGISTRY
from ..http import serve
from . import api, netaddr
from .diskguard import DiskGuard
from .logic import NodeLogic
from .p2p import P2P
from .payout import Scheduler

log = logging.getLogger("omuntad")

DEFAULTS = {
    "node": {"data_dir": "/var/lib/omunta", "genesis": "genesis.json", "fingerprint": "", "name": "omunta-node",
             "admin_socket": True, "operator_port": 0, "guardian_key": "", "log_level": "INFO"},
    "p2p": {"listen_host": "0.0.0.0", "listen_port": 9645, "bootstrap": [], "allow_private": False,
            "advertise_host": "", "advertise_port": 0, "max_inbound": 64, "max_per_ip": 8, "outbound_target": 8,
            "connect_guardians": True, "listen": True, "source_host": "", "allow_loopback": False,
            "invites": [], "package": "", "targeted_votes": False, "routing": "v24",
            "relay_fanout": 4, "collector_redundancy": 2},
    "api": {"listen_host": "127.0.0.1", "listen_port": 8645},
    "storage": {"warn_mib": 2048, "halt_mib": 512, "warn_hours": 24, "sample_seconds": 60},
    "heal": {"enabled": False, "interval": 4, "budget": 0, "compact": False, "request_timeout": 5.0,
             "repair_rate_mib": 4, "parallel": True, "routes": "direct", "audit_seconds": 30,
             "resume_quarantine": 30, "retain": 2},
    "rewards": {"payout_address": "", "auto_claim": False, "minimum_payout": "10.00000000",
                "payout_interval_hours": 24, "claim_on_maturity": False},
}


def load_config(path: str | None) -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    if path:
        with open(path, "rb") as f:
            user = tomllib.load(f)
        for sec, vals in user.items():
            if sec not in cfg or type(vals) is not dict:
                raise SystemExit(f"unknown config section [{sec}]")
            for k, v in vals.items():
                if k not in cfg[sec]:
                    raise SystemExit(f"unknown config key {sec}.{k}")
                cfg[sec][k] = v
    for k, env in (("fingerprint", "OMUNTA_GENESIS_FINGERPRINT"), ("data_dir", "OMUNTA_DATA_DIR")):
        if os.environ.get(env):
            cfg["node"][k] = os.environ[env]
    return cfg


def load_genesis(path: str, pinned: str) -> dict:
    with open(path, "rb") as f:
        g = G.read_file(f)
    fp = G.validate(g)["chain"]
    if not pinned:
        raise SystemExit("refusing to start: [node] fingerprint (genesis fingerprint pin) is not configured. "
                         f"This genesis has fingerprint {fp}; verify it out-of-band before pinning it.")
    if fp != pinned:
        raise SystemExit(f"refusing to start: genesis fingerprint {fp} does not match the pinned {pinned}")
    return g


class Daemon:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        n = cfg["node"]
        self.dir = n["data_dir"]
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        gpath = n["genesis"] if os.path.isabs(n["genesis"]) else os.path.join(self.dir, n["genesis"])
        self.genesis = load_genesis(gpath, n["fingerprint"])
        info = pq.info()
        log.info("PQ provider %s (%s); classical fallback: no", info["backend"], info["openssl"])
        keydir = os.path.join(self.dir, "keys")
        self.p2p_seed = K.ensure_key(os.path.join(keydir, "p2p.key"), "p2p")
        gk = n["guardian_key"] or os.path.join(keydir, "guardian.key")
        self.guardian_seed = K.read_key(gk, "guardian") if os.path.exists(gk) else None
        sk = os.path.join(keydir, "service.key")
        service = K.read_key(sk, "service") if os.path.exists(sk) else None
        self.candidate = None
        if os.path.lexists(os.path.join(self.dir, "candidacy")):
            from .candidacy import load
            if n["guardian_key"] or self.guardian_seed or self.genesis["params"]["profile"] != "v32-adaptive-q7":
                raise SystemExit("candidacy requires a dedicated v32-adaptive-q7 service node")
            self.candidate = load(self.dir, n["fingerprint"], service, self.p2p_seed)
            gk = os.path.join(self.dir, "candidacy", "guardian.key")
            self.guardian_seed = self.candidate.seeds["guardian"]
        from ..heal import node as HN, resume as RS
        heal_dir = os.path.join(self.dir, "heal")
        self.heal_store = HN.Store(heal_dir) if cfg["heal"]["enabled"] or os.path.isdir(heal_dir) else None
        self.restart_requested = False
        ledger_path = os.path.join(self.dir, "ledger.sqlite3")
        signer_path = os.path.join(self.dir, "signer.sqlite3")
        # crash-safe, idempotent swap of a staged restore before the ledger opens
        self.restore_job = self.heal_store.apply_staged(ledger_path) if self.heal_store else None
        # A ledger loss stays a ledger loss across crashes: an unfinished restore
        # job (fetching, failed, staged, swapped) keeps the fence, floor and
        # quarantine rules in force even though a fresh ledger file exists.
        self.lost_ledger = bool(self.guardian_seed) and os.path.exists(signer_path) and (
            not os.path.exists(ledger_path)
            or (self.restore_job or {}).get("state") in ("fetching", "failed", "staged", "swapped"))
        marker = os.path.join(os.path.dirname(os.path.abspath(gk)), RS.INIT_MARKER)
        self.signer_init = None

        def signer_factory(ledger):
            from ..consensus.signer import Signer, SignerLocked
            key = pq.public_key(self.guardian_seed)
            fresh = not os.path.exists(signer_path) or os.path.getsize(signer_path) == 0
            try:
                if fresh:
                    ok_marker = os.path.exists(marker) and json.load(open(marker)).get("key_id") == pq.key_id(key)
                    if not ok_marker:
                        raise SignerLocked("signer journal missing and no explicit initialisation marker: observer")
                    if RS.certified_use(ledger, key):
                        raise SignerLocked("journal missing for a key with certified history: replacement required")
                    if os.path.exists(signer_path):
                        os.unlink(signer_path)          # an empty file is not a journal
                    signer = Signer(signer_path, self.guardian_seed, ledger.chain, create=True)
                    os.unlink(marker)                   # consumed: exactly one fresh journal per key
                    self.signer_init = "created"
                    return signer, None
                signer = Signer(signer_path, self.guardian_seed, ledger.chain, create=False,
                                locked="start-up check pending")
                self.signer_init = "resume"
                return signer, None
            except SignerLocked as e:
                log.error("guardian signer locked: %s", e)
                return None, str(e)

        self.node = NodeLogic(self.genesis, db_path=ledger_path,
                              guardian_seed=self.guardian_seed, signer_path=signer_path,
                              name=n["name"], service_seed=service, signer_factory=signer_factory)
        self.gate = None
        if self.node.signer is not None and self.signer_init == "resume":
            fenced = RS.read_fence(self.dir, pq.key_id(self.node.signer.public)) is not None
            self.gate = RS.Gate(self.node, seat_key=self.node.signer.public, lost_ledger=self.lost_ledger,
                                fenced=fenced, quarantine=float(cfg["heal"]["resume_quarantine"]))
        self.heal = HN.HealService(self, cfg["heal"])
        payout_path = os.path.join(keydir, "payout.key")
        payout_seed = K.read_key(payout_path, "payout") if self.node.ledger.params.v20 and os.path.exists(payout_path) else None
        self.payout = Scheduler(self.node.ledger, cfg["rewards"], payout_seed,
                                self.node.worker.op or self.node.op())
        from .operator_ui import Operator
        self.operator = Operator(self)
        log.info("node %s role=%s chain=%s step=%d", n["name"], self.node.role(), self.node.chain[:16],
                 self.node.ledger.reg.step)
        p = cfg["p2p"]
        adv = (p["advertise_host"], p["advertise_port"] or p["listen_port"]) if p["advertise_host"] else None
        self.p2p = P2P(chain=self.node.chain, p2p_seed=self.p2p_seed, data_dir=self.dir,
                       listen_host=p["listen_host"], listen_port=p["listen_port"], bootstrap=p["bootstrap"],
                       allow_private=p["allow_private"], advertise=adv, on_message=self.on_message,
                       check_relay=self.node.check_relay,
                       role=self.node.role(), max_inbound=p["max_inbound"], max_per_ip=p["max_per_ip"],
                       outbound_target=p["outbound_target"], listen=bool(p["listen"]),
                       source_host=p["source_host"] or None, allow_loopback=bool(p["allow_loopback"]),
                       registry_view=self._registry_view)
        require(p["routing"] in ("v23", "v24"), "p2p.routing must be v23 or v24")
        self.node.engine.routing = p["routing"]
        self.node.engine.redundancy = max(0, int(p["collector_redundancy"]))
        self.p2p.routing = p["routing"]
        self.p2p.fanout = max(1, int(p["relay_fanout"]))
        self.p2p.guardian_keys = lambda: self._registry_view()[0]
        for text in p["invites"]:
            self.import_contacts(text)
        if p["package"]:
            with open(p["package"] if os.path.isabs(p["package"]) else os.path.join(self.dir, p["package"]), "rb") as f:
                self.import_contacts(f.read().decode())
        if p["connect_guardians"]:
            for d in self.genesis["operators"]:
                e = d["endpoint"]
                if e and d["p2p_key"] != self.p2p.key:
                    self.p2p.add_static(e["host"], e["port"], d["p2p_key"])
        st = cfg["storage"]
        self.guard = DiskGuard(self.dir, warn_bytes=int(st["warn_mib"]) * 1024 * 1024,
                               halt_bytes=int(st["halt_mib"]) * 1024 * 1024, warn_hours=float(st["warn_hours"]))
        self.guard_every = max(5, int(st["sample_seconds"]))
        self.guard_due = 0.0
        self.started = time.time()
        self.stop_event = asyncio.Event()

    # -------------------------------------------------------------- bootstrap
    def _registry_view(self):
        from . import bootstrap as B
        s = self.node.ledger.reg.s
        return B.guardian_p2p_keys(s), B.retired_p2p_keys(s)

    def import_contacts(self, text: str) -> dict:
        """Invite link, bootstrap package (JSON) or host:port[/keyid]. Keys are enforced on connect."""
        from . import bootstrap as B
        from ..core.certs import check_qc
        from ..core.registry import step_value
        text = text.strip()
        if text.startswith(B.INVITE_PREFIX):
            ends = B.parse_invite(text, self.node.chain)
            for h, pt, kid in ends:
                self.p2p.import_contact(h, pt, kid, "invite")
            return {"source": "invite", "contacts": len(ends), "status": "unconfirmed-until-connected"}
        if text.startswith("{"):
            led = self.node.ledger
            known = {c.digest: c for c in led.reg.configs}

            def check_reference(rec, cfg):
                b = rec["body"]
                check_qc(rec["qc"], cfg, chain=self.node.chain, obj=REGISTRY, step=b["step"], parent=b["parent"],
                         phase="commit", value=step_value(b))
            res = B.verify_package(decode(text.encode()), chain=self.node.chain, known_configs=known,
                                   check_reference=check_reference, now=time.time(),
                                   allow_private=self.p2p.allow_private, allow_loopback=self.p2p.allow_loopback)
            for b in res["endpoints"]:
                self.p2p.import_contact(b["host"], b["port"], pq.key_id(b["key"]), "package")
            self.bootstrap_status = {"package": res["status"], "reference_step": res["reference_step"],
                                     "local_step": led.reg.step}
            return {"source": "package", "contacts": len(res["endpoints"]), "rejected": res["rejected"],
                    "status": res["status"]}
        addr, _, kid = text.partition("/")
        h, pt = netaddr.parse_hostport(addr)
        self.p2p.import_contact(h, pt, kid or None, "manual")
        return {"source": "manual", "contacts": 1, "status": "unconfirmed-until-connected"}

    def export_package(self) -> dict:
        """Versioned package: own and learned signed announcements plus the last certified record."""
        from . import bootstrap as B
        led = self.node.ledger
        own = self.p2p.announcement()
        anns = ([own] if own else []) + list(self.p2p.addrbook.signed.values())
        ref = led.records[led.reg.step - 1] if led.reg.step else None
        cfg = led.reg.config(ref["body"]["version"]) if ref else led.reg.config()
        return B.make_package(self.node.chain, config_version=cfg.version, config_digest=cfg.digest, reference=ref,
                              announcements=anns, now=time.time())

    # ---------------------------------------------------------------- routing
    def _target_vote(self, destination, message):
        """Use direct authenticated sessions for leader-bound phases only."""
        if not self.cfg["p2p"]["targeted_votes"] or message.get("t") != "vote":
            return False
        vote = message["vote"]
        if vote["phase"] not in ("prepare", "precommit"):
            return False
        registry = self.node.ledger.reg
        cfg = registry.config()
        if (destination not in cfg.eligible or vote["version"] != cfg.version
                or vote["config"] != cfg.digest):
            return False
        # A separate witness can independently verify evidence. It need not
        # be the leader and does not receive additional consensus power.
        eligible = sorted(cfg.eligible - {destination, vote["seat"]})
        if not eligible:
            return False
        witness = eligible[(vote["step"] + vote["view"]) % len(eligible)]
        keys = [registry.s["ops"][registry.s["seats"][seat]["occupant"]]["p2p"]
                for seat in (destination, witness)]
        if len(set(keys)) != 2:
            return False
        sessions = [self.p2p.conns.get(key) for key in keys]
        if any(session is None or session.closed for session in sessions):
            return False
        return all(self.p2p.send(session, message) for session in sessions)

    def _direct(self, seat, message) -> bool:
        """v0.24: seat-addressed consensus messages use the direct authenticated
        session of the current occupant; without one they fall back to gossip."""
        registry = self.node.ledger.reg
        info = registry.s["seats"].get(seat)
        if not info or info.get("occupant") is None:
            return False
        op = registry.s["ops"].get(info["occupant"])
        if not op or not op.get("p2p"):
            return False
        return self.p2p.send_to_key(op["p2p"], message)

    def route(self, outs, conn=None):
        any_peer = None
        for dest, msg in outs:
            if dest == "reply":
                if conn is not None:
                    self.p2p.send(conn, msg)
            elif dest == "any":
                if any_peer is None:
                    any_peer = self.p2p.any_peer()
                if any_peer is not None:
                    self.p2p.send(any_peer, msg)
            elif self.cfg["p2p"].get("routing", "v23") == "v24" and dest not in ("all", "guardians"):
                if not self._direct(dest, msg):
                    self.p2p.broadcast(msg)
            elif not self._target_vote(dest, msg):
                self.p2p.broadcast(msg)

    async def on_message(self, msg, conn):
        if msg.get("t") == "status_reply" and self.gate is not None:
            self.gate.observe(self._seat_of_conn(conn), msg.get("status"), time.time())
            return
        if self.heal.handles(msg):
            await self.heal.on_message(msg, conn)
            return
        self.route(self.node.handle(msg, time.time()), conn)

    def _seat_of_conn(self, conn):
        """Seat whose registered P2P key authenticated this session (or None)."""
        reg = self.node.ledger.reg
        for seat, info in reg.s["seats"].items():
            occ = info.get("occupant")
            if occ is not None and reg.s["ops"].get(occ, {}).get("p2p") == conn.peer_key:
                return seat
        return None

    def _gate_tick(self, now):
        if self.gate is None or self.gate.state in ("open", "observer"):
            return
        if now - getattr(self, "_gate_asked", 0.0) >= 2.0:
            self._gate_asked = now
            for conn in list(self.p2p.conns.values()):
                self.p2p.send(conn, {"t": "status"})
        before = self.gate.state
        state = self.gate.poll(now)
        if state != before:
            log.warning("signer start-up gate: %s %s", state, self.gate.status())
            job = self.heal_store.job() if self.heal_store else None
            if state == "open" and job and job.get("state") == "swapped":
                job.update(state="done", gate_open_at=now, gate=self.gate.status())
                self.heal_store.set_job(job)

    async def ticker(self):
        self.loop_lag = {"max": 0.0, "ewma": 0.0, "ticks": 0, "tick_max": 0.0}
        expected = time.monotonic()
        while not self.stop_event.is_set():
            lag = max(0.0, time.monotonic() - expected)
            self.loop_lag["max"] = max(self.loop_lag["max"], lag)
            self.loop_lag["ewma"] = 0.95 * self.loop_lag["ewma"] + 0.05 * lag
            self.loop_lag["ticks"] += 1
            t_tick = time.monotonic()
            try:
                now = time.time()
                if now >= self.guard_due:
                    self.guard_due = now + self.guard_every
                    self._storage(now)
                claim = self.payout.tick(now)
                if claim is not None:
                    self.route(self.node.handle({"t": "claim", "claim": claim}, now))
                self._gate_tick(now)
                self.heal.tick(now)
                self.route(self.node.tick(now))
                if self.candidate:
                    try:
                        self.candidate.tick(self, now)
                    except Exception as error:
                        self.candidate.phase = "blocked"
                        self.candidate.next_try = now + 60
                        log.warning("candidate action blocked (%s)", type(error).__name__)
            except Exception:  # never let the service die on a single bad tick
                log.exception("tick failed")
            self.loop_lag["tick_max"] = max(self.loop_lag["tick_max"], time.monotonic() - t_tick)
            expected = time.monotonic() + 0.25
            await asyncio.sleep(0.25)

    def _storage(self, now: float) -> None:
        before = self.guard.state
        info = self.guard.sample(now)
        self.guard.apply(self.node.signer)
        self.node.ledger.checkpoint()
        if info["state"] != before and info["state"] != "ok":
            log.warning("storage %s: %d bytes free, %s h until the signing halt", info["state"],
                        info["free_bytes"], info["hours_until_halt"])

    # ------------------------------------------------------------------ admin
    async def admin(self, reader, writer):
        try:
            line = await asyncio.wait_for(reader.readline(), 10)
            req = json.loads(line or b"{}")
            cmd = req.get("cmd")
            if cmd == "status":
                res = self.status()
            elif cmd == "peers":
                res = self.p2p.peers()
            elif cmd == "payout_status":
                res = self.payout.status()
            elif cmd == "payout_policy":
                res = self.payout.install(req["policy"])
            elif cmd == "add_peer":
                res = self.import_contacts(req["addr"])
            elif cmd == "import_bootstrap":
                res = self.import_contacts(req["data"])
            elif cmd == "export_bootstrap":
                res = self.export_package()
            elif cmd == "network":
                res = self.p2p.overview()
            elif cmd == "book":
                res = [{"addr": f"{h}:{p}", **{k: v for k, v in e.items() if k != "next"}}
                       for (h, p), e in sorted(self.p2p.book.items())]
            elif cmd == "prepare_candidate":
                res = self.operator.prepare_candidate(req["intent"])
            elif cmd == "ocgp_endorse":
                require(req["chain"] == self.node.chain, "wrong chain")
                msg = self.node.endorse(req["target"], req["credential"], req["decision"], req["reason"])
                self.route([("all", msg)])
                res = {"status": "locally-endorsed", "seat": msg["endorsement"]["seat"]}
            elif cmd == "submit":
                outs = self.node.handle(req["msg"])
                self.route(outs)
                res = {"ok": True, "out": len(outs)}
            elif cmd == "shutdown":
                self.stop_event.set()
                res = {"ok": True}
            else:
                res = {"error": "unknown command"}
        except Exception as e:  # admin errors are reported, never fatal
            res = {"error": str(e)[:300]}
        writer.write(json.dumps(res).encode() + b"\n")
        await writer.drain()
        writer.close()

    def status(self) -> dict:
        st = self.node.status()
        st.update(version=__version__, uptime=int(time.time() - self.started), peers=len(self.p2p.conns),
                  p2p=self.p2p.stats, fingerprint=self.node.chain, storage=self.guard.last,
                  network=self.p2p.overview(), bootstrap=getattr(self, "bootstrap_status", None),
                  signer_paused=None if self.node.signer is None else self.node.signer.paused,
                  signer_locked=None if self.node.signer is None else self.node.signer.locked,
                  signer_gate=None if self.gate is None else self.gate.status(),
                  signer_init=self.signer_init, heal=self.heal.status())
        if self.candidate:
            st["candidacy"] = self.candidate.view(self.node.ledger.reg)
        return st

    async def run(self):
        self.p2p.caps = self.heal.caps()
        await self.p2p.start()
        self.heal.start()
        a = self.cfg["api"]
        router = api.build(self.node, self.p2p.peers, submit=lambda m: self.route([("all", m)]))
        router.get("/healthz")(self._health)

        @router.get("/v1/metrics")
        async def metrics(req):
            from ..http import jsonr
            from ..core import pq as PQ
            led = self.node.ledger
            try:
                with open(f"/proc/{os.getpid()}/stat") as f:
                    fs = f.read().rsplit(")", 1)[1].split()
                cpu = (int(fs[11]) + int(fs[12])) / os.sysconf("SC_CLK_TCK")
            except (OSError, ValueError, IndexError):
                cpu = None
            return jsonr({"t": time.time(), "step": led.reg.step, "cpu_seconds": cpu,
                          "engine": dict(self.node.engine.stats), "pq": dict(PQ.STATS),
                          "loop": getattr(self, "loop_lag", {}), "p2p": self.p2p.metrics(),
                          "store": dict(led.timing)})

        @router.get("/v1/network")
        async def network(req):
            from ..http import jsonr
            return jsonr(dict(self.p2p.overview(), bootstrap=getattr(self, "bootstrap_status", None),
                              storage=self.guard.last, signer_paused=None if self.node.signer is None
                              else self.node.signer.paused))
        @router.get("/v1/heal")
        async def heal_status(req):
            from ..http import jsonr
            signer = self.node.signer
            return jsonr({"heal": self.heal.status(), "signer_init": self.signer_init,
                          "signer_blocked": self.node.signer_blocked,
                          "signer_locked": None if signer is None else signer.locked,
                          "signer_floor": None if signer is None else signer.floor,
                          "gate": None if self.gate is None else self.gate.status(),
                          "step": self.node.ledger.reg.step, "history_from": self.node.ledger.history_from,
                          "seat": self.node.seat()})
        self.http = await serve(router, a["listen_host"], a["listen_port"])
        sock_path = "disabled"
        self.admin_server = None
        if self.cfg["node"].get("admin_socket", True) is not False:
            sock_path = os.path.join(self.dir, "admin.sock")
            if os.path.exists(sock_path):
                os.unlink(sock_path)
            old = os.umask(0o177)
            try:
                self.admin_server = await asyncio.start_unix_server(self.admin, sock_path)
            finally:
                os.umask(old)
        log.info("p2p %s:%d  api %s:%d  admin %s", self.cfg["p2p"]["listen_host"], self.cfg["p2p"]["listen_port"],
                 a["listen_host"], a["listen_port"], sock_path)
        port = self.cfg["node"]["operator_port"]
        ui = await self.operator.start(port) if port else None
        tick = asyncio.ensure_future(self.ticker())
        await self.stop_event.wait()
        tick.cancel()
        await asyncio.gather(tick, return_exceptions=True)

        async def bounded(what, aw, limit=5.0):
            # Python 3.12+ Server.wait_closed waits for every open session;
            # a TLS peer that never answers close_notify must not hold the
            # shutdown (and a heal restart) for minutes.
            try:
                await asyncio.wait_for(aw, limit)
            except (asyncio.TimeoutError, Exception) as e:
                log.warning("shutdown: %s did not finish cleanly (%s)", what, type(e).__name__)
        await bounded("heal", self.heal.stop())
        await bounded("p2p", self.p2p.stop())
        if ui:
            ui.close()
            await bounded("operator ui", ui.wait_closed())
        self.http.close()
        if self.admin_server is not None:
            self.admin_server.close()
        await bounded("http", self.http.wait_closed())
        if self.admin_server is not None:
            await bounded("admin", self.admin_server.wait_closed())
        self.node.ledger.close()
        if self.node.signer:
            self.node.signer.close()

    async def _health(self, req):
        from ..http import jsonr
        led = self.node.ledger
        ok = not led.halted
        return jsonr({"ok": ok, "step": led.reg.step, "halted": led.halted, "peers": len(self.p2p.conns)},
                     200 if ok else 503)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="omuntad", description="Omunta node (research private testnet)")
    ap.add_argument("-c", "--config", help="node.toml")
    ap.add_argument("--version", action="version", version=f"omuntad {__version__}")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    logging.basicConfig(level=getattr(logging, cfg["node"]["log_level"].upper(), logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    d = Daemon(cfg)
    async def run():
        loop = asyncio.get_running_loop()
        for s in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(s, d.stop_event.set)
        await d.run()
    asyncio.run(run())
    if d.restart_requested:
        # heal restore staged a verified ledger: real process restart, the
        # swap happens before anything opens the ledger (Store.apply_staged)
        logging.shutdown()
        os.execv(sys.executable, [sys.executable, "-m", "omunta.node.daemon", *(argv if argv is not None else sys.argv[1:])])


if __name__ == "__main__":
    main()
