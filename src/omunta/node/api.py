"""Read API of a node (plus submission of self-authenticating objects).

Bound to 127.0.0.1 (or an internal Docker network) by default. It exposes
only verified state; it never holds or accepts private keys and cannot make
the guardian sign anything. Submissions (transactions, claims, fraud proofs,
membership requests) are validated exactly like P2P gossip.
"""
from __future__ import annotations

import time

from .. import __version__
from ..core import custody, coins as C, genesis as G, params as P, pq
from ..core.codec import Reject, decode, encode, hexstr, integer
from ..core.registry import REGISTRY
from ..http import HTTPError, Request, Router, jsonr as response
from ..core.codec import MAX_WIRE
from .sync import page

PAGE = 50


def jsonr(obj, status=200):
    result = response(obj, status)
    if len(result.body) > MAX_WIRE:
        raise HTTPError(413, "object exceeds the response limit")
    return result


def build(node, p2p_peers=lambda: [], submit=None) -> Router:
    r = Router()
    led = node.ledger
    genesis_envelope_bytes = len(encode({"fingerprint": led.chain, "genesis": {}})) - 2
    genesis_paged = G.uses_genesis_pages(led.genesis, genesis_envelope_bytes)

    started = int(time.time())

    def status_obj():
        st = node.status()
        st["software"] = __version__
        st["started_unix"] = started
        st["genesis_fingerprint"] = led.chain
        st["network"] = led.genesis["network"]
        st["profile"] = led.params.profile
        st["accelerated"] = led.params.accelerated
        st["slot_now"] = led.slot(led.clock())
        st["round_seconds"] = led.params.round_seconds
        st["peers_connected"] = len(p2p_peers())
        st["crypto"] = pq.info()
        return st

    @r.get("/v1/status")
    async def status(req):
        return jsonr(status_obj())

    @r.get("/v1/genesis")
    async def genesis(req):
        if genesis_paged:
            header = {key: value for key, value in led.genesis.items() if key != "operators"}
            return jsonr({"fingerprint": led.chain, "genesis": header,
                          "operators_total": len(led.genesis["operators"])})
        return jsonr({"fingerprint": led.chain, "genesis": led.genesis})

    @r.get("/v1/genesis/operators")
    async def genesis_operators(req):
        operators = led.genesis["operators"]
        try:
            start = int(req.arg("from", "0"))
        except ValueError as exc:
            raise HTTPError(400, "invalid genesis operator offset") from exc
        if not 0 <= start <= len(operators):
            raise HTTPError(400, "invalid genesis operator offset")
        batch = operators[start:start + G.DECLARATIONS_PER_PAGE]
        return jsonr({"fingerprint": led.chain, "from": start, "operators": batch})

    @r.get("/v1/supply")
    async def supply(req):
        s = led.supply()
        reg = led.reg.summary()
        nxt = (led.reg.s["last_slot"] // P.HALVING_INTERVAL + 1) * P.HALVING_INTERVAL
        s.update(max_supply=P.MAX_SUPPLY_ATOMS, unissued=reg["unissued"], current_reward=reg["current_reward"],
                 next_halving_slot=nxt, rounds=reg["rounds"], last_slot=reg["last_slot"],
                 confiscated=reg["confiscated"], recycled=reg["recycled"], claimed=reg["claimed"])
        return jsonr(s)

    @r.get("/v1/quorum")
    async def quorum(req):
        cfg = led.config()
        a = cfg.geometry.analysis()
        tags = {}
        for op, o in led.reg.s["ops"].items():
            if o["status"] in ("active", "candidate"):
                for t in o["tags"]:
                    tags.setdefault(t, []).append(o["seat"])
        a["dependency_exposure"] = cfg.geometry.dependency_exposure(tags)
        a["eligible_seats"] = sorted(cfg.eligible)
        a["capacity"] = cfg.capacity()
        a["version"] = cfg.version
        a["config_digest"] = cfg.digest
        return jsonr(a)

    @r.get("/v1/registry/steps")
    async def steps(req):
        limit = max(1, min(PAGE, int(req.arg("limit", PAGE))))
        start = max(0, int(req.arg("from", max(0, led.reg.step - limit))))
        recs = led.records[start:start + limit]
        return jsonr({"from": start, "total": led.reg.step, "records": [summarize_step(x) for x in recs]})

    @r.get("/v1/registry/records")
    async def records(req):
        start = max(0, int(req.arg("from", 0)))
        limit = max(1, min(32, int(req.arg("limit", 32))))
        end = len(led.records)

        def envelope(nxt, more, blocked):
            return {"from": start, "total": end, "next": nxt, "more": more,
                    "blocked": blocked, "records": []}

        return jsonr(page(led.records.__getitem__, envelope, start, end, limit))

    @r.get("/v1/registry/fragment/{k}/{i}")
    async def registry_fragment(req):
        """v0.22: one authenticated fragment of a record too large for a page."""
        from . import chunks
        k, i = int(req.params["k"]), int(req.params["i"])
        if not 0 <= k < len(led.records):
            raise HTTPError(404, "unknown step")
        raw = led.records.raw(k) if hasattr(led.records, "raw") else encode(led.records[k])
        m = chunks.manifest("registry", k, raw)
        if not 0 <= i < len(m["hashes"]):
            raise HTTPError(404, "unknown fragment")
        return jsonr(chunks.fragment(raw, m, i))

    @r.get("/v1/registry/step/{k}")
    async def step(req):
        k = int(req.params["k"])
        if not 0 <= k < len(led.records):
            raise HTTPError(404, "unknown step")
        return jsonr({"summary": summarize_step(led.records[k]), "record": led.records[k]})

    @r.get("/v1/guardians")
    async def guardians(req):
        s = led.reg.s
        out = []
        for op, o in s["ops"].items():
            if o["seat"] is not None:
                out.append(op_view(led, op, o, brief=True))
        return jsonr({"version": s["version"], "guardians": sorted(out, key=lambda x: (x["seat"], x["status"]))})

    @r.get("/v1/guardian/{op}")
    async def guardian(req):
        op = req.params["op"]
        o = led.reg.s["ops"].get(op)
        if o is None:
            raise HTTPError(404, "unknown operator")
        v = op_view(led, op, o, brief=False)
        v["decisions"] = signed_decisions(led, o)
        return jsonr(v)

    @r.get("/v1/rewards")
    async def rewards(req):
        if not led.params.weighted_rewards:
            return jsonr({"profile": led.params.profile, "policy": None, "audit_payable_atoms": 0})
        slot = max(led.slot(led.clock()), led.reg.s["last_slot"] + 1)
        assignment = led.reg.full_assignment(led.reg.s, slot)
        return jsonr({"profile": led.params.profile, "policy": led.reg.summary()["reward_policy"],
                      "local_operator": node.worker.op, "assignment": assignment, "audit_payable_atoms": 0})

    @r.get("/v1/rewards/diagnosis")
    async def rewards_diagnosis(req):
        from .custody import diagnose
        op = node.worker.op
        if not led.params.weighted_rewards or not op:
            return jsonr({"operator": op, "observed_rounds": 0, "counts": {}, "rounds": [],
                          "note": "no Full Node service key or no service rewards in this profile"})
        return jsonr(diagnose(led.events, node.worker.journal, op))

    @r.get("/v1/coin/{cid}")
    async def coin(req):
        cid = req.params["cid"]
        c = led.coins.get(cid)
        if c is None:
            raise HTTPError(404, "unknown coin")
        sp = led.spent.get(cid)
        return jsonr({"coin": c, "status": led.coin_status(cid), "spent_by": sp and sp["txid"],
                      "commit": sp and sp["qc"], "origin_step": led.claim_origin.get(cid)})

    @r.get("/v1/address/{owner}")
    async def address(req):
        owner = req.params["owner"]
        owner = parse_address(owner)
        after = req.arg("after", "")
        if after and not hexstr(after, 32):
            raise HTTPError(400, "invalid coin cursor")
        mine = sorted((c for c in led.coins.values() if c["owner"] == owner), key=lambda c: c["id"])
        unspent = sum(c["amount"] for c in mine if c["id"] not in led.spent)
        remaining = [c for c in mine if c["id"] > after]

        def envelope(nxt, more, blocked):
            return {"owner": owner, "records": [], "after": remaining[nxt - 1]["id"] if nxt else after,
                    "more": more, "blocked": blocked, "unspent": unspent, "count": len(mine)}

        def entry(index):
            c = remaining[index]
            return {"coin": c, "status": led.coin_status(c["id"]),
                    "spent_by": (led.spent.get(c["id"]) or {}).get("txid")}

        result = page(entry, envelope, 0, len(remaining), PAGE)
        result["coins"] = result.pop("records")
        return jsonr(result)

    @r.get("/v1/tx/{tid}")
    async def tx(req):
        tid = req.params["tid"]
        tx = led.txs.get(tid) or led.mem_tx.get(tid) or led.recent_conflicts.get(tid)
        if tx is None:
            raise HTTPError(404, "unknown transaction")
        status = ("finalized" if tid in led.completed else "failed-refunded" if tid in led.failed
                  else "failed" if tid in led.recent_conflicts
                  else "pending" if tid in led.mem_tx else "partially-committed")
        start = int(req.arg("from", 0))
        end = len(tx["inputs"])
        if not 0 <= start <= end:
            raise HTTPError(400, "invalid certificate cursor")
        certs = {}
        result = {"txid": tid, "tx": tx, "status": status, "fee": tx["fee"], "certificates": certs,
                  "from": start, "next": start, "more": start < end,
                  "outputs": C.output_coins(tx), "fee_absorbed": tid in led.reg.absorbed}
        for i in range(start, end):
            cid = tx["inputs"][i]["id"]
            certs[cid] = (led.spent.get(cid) or {}).get("qc")
            result.update(next=i + 1, more=i + 1 < end)
            try:
                encode(result)
            except Reject:
                del certs[cid]
                result.update(next=i, more=True)
                if i == start:
                    raise HTTPError(413, "certificate cannot fit in a bounded response")
                break
        return jsonr(result)

    @r.get("/v1/txs")
    async def txs(req):
        items = []
        for tid, tx in list(led.txs.items())[-PAGE:]:
            items.append({"txid": tid, "inputs": len(tx["inputs"]), "outputs": len(tx["outputs"]),
                          "amount": sum(o["amount"] for o in tx["outputs"]), "fee": tx["fee"],
                          "status": "finalized" if tid in led.completed else
                          "failed-refunded" if tid in led.failed else "partially-committed"})
        pending = [{"txid": t, "status": "pending"} for t in led.mem_tx]
        return jsonr({"recent": list(reversed(items)), "pending": pending})

    @r.get("/v1/pocc")
    async def pocc_work(req):
        from .pocc import work
        if not led.params.pocc:
            raise HTTPError(404, "PoCC profile required")
        ids = req.query.get("cred", [])
        if len(ids) != 1 or not hexstr(ids[0], 32):
            raise HTTPError(400, "one credential id required")
        if ids[0] not in led.reg.s["ocgp"]["members"]:
            raise HTTPError(404, "unknown credential")
        return jsonr(work(led.reg, ids[0]))

    @r.get("/v1/ocgp")
    async def cooperative(req):
        if led.reg.ocgp is None:
            raise HTTPError(404, "cooperative profile required")
        s = led.reg.s
        o = s["ocgp"]
        return jsonr({"chain": led.chain, "head": led.reg.head, "step": led.reg.step,
                      "config": led.config().digest, "rounds": s["rounds"],
                      "summary": led.reg.ocgp.summary(s),
                      "applications": [{"id": key, **{k: row[k] for k in ("cred", "expires")}}
                                       for key, row in sorted(o["apps"].items())],
                      "decisions": o["decisions"],
                      "transport_blocker": led.ocgp_transport_blocker})

    @r.get("/v1/service")
    async def service_pool(req):
        if led.reg.service is None:
            raise HTTPError(404, "v24 open service profile required")
        s = led.reg.s
        return jsonr({"chain": led.chain, "step": led.reg.step, "rounds": s["rounds"],
                      "summary": led.reg.service.summary(s), "active": s["service_pool"]["active"][:256],
                      "queue": s["service_pool"]["queue"][:256], "local_operator": node.worker.op})

    @r.get("/v1/service/{op}")
    async def service_account(req):
        from ..ocgp.service import account_view
        if led.reg.service is None:
            raise HTTPError(404, "v24 open service profile required")
        view = account_view(led, req.params["op"])
        if view is None:
            raise HTTPError(404, "unknown service account")
        return jsonr(view)

    @r.get("/v1/economics")
    async def economics(req):
        """v0.25 economic security: reserve classes, ESI categories, history."""
        from ..econ import view as EV
        gain = req.query.get("gain", [None])[0]
        if gain is not None:
            if not gain.isdigit() or len(gain) > 17:
                raise HTTPError(400, "gain must be integer atoms")
            gain = int(gain)
        report = getattr(node, "econ_report", None)
        if report is None:
            report = EV.load_report(getattr(node, "econ_report_path", EV.DEFAULT_REPORT))
        with led.mu:
            body = {"chain": led.chain, "step": led.reg.step, "rounds": led.reg.s["rounds"],
                    "profile": led.params.profile, "reserve": EV.reserve_totals(led.reg),
                    "security": EV.security_view(led.reg, report=report, gain=gain),
                    "concentration": EV.concentration_view(led.reg),
                    "history": led.econ_history[-200:],
                    "obligations": (led.reg.reserve.obligations(led.reg.s)[:128]
                                    if led.reg.reserve is not None else [])}
        return jsonr(body)

    @r.get("/v1/decentralization")
    async def decentralization(req):
        """v0.26 decentralization view: seats, rotation, cohorts, quorum,
        provenance status per figure. Never reports operator independence."""
        from ..econ import decentralization as DV
        with led.mu:
            body = {"chain": led.chain, "step": led.reg.step, **DV.view(led.reg)}
        return jsonr(body)

    @r.get("/v1/consensus")
    async def consensus(req):
        """v0.32 "Consensus & Decentralization": rule, geometry, exact guarantees,
        modelled values with provenance labels; no single security percentage."""
        from ..v32 import consensus_view as CV
        with led.mu:
            body = {"chain": led.chain, "step": led.reg.step, **CV.view(led.reg, led.config())}
        return jsonr(body)

    @r.get("/v1/evidence")
    async def evidence(req):
        conv = [{"evidence": eid, "op": op, "seat": led.reg.s["ops"][op]["seat"],
                 "confiscated": led.reg.s["ops"][op]["penalty"]} for eid, op in led.reg.s["convictions"].items()]
        pending = list(led.mem_evidence.keys())
        return jsonr({"convictions": conv, "pending_local": pending,
                      "note": "pending_local = verified locally and awaiting certification"})

    @r.get("/v1/events")
    async def events(req):
        return jsonr({"events": led.events[-100:]})

    @r.get("/v1/peers")
    async def peers(req):
        return jsonr({"connected": p2p_peers(),
                      "note": "Peers observed by THIS node. The global network size is unknown."})

    @r.get("/v1/emissions")
    async def emissions(req):
        rows = []
        for i in range(max(0,len(led.records)-200),len(led.records)):
            rec = led.records[i]
            b = rec["body"]
            if b["round"] is not None:
                rows.append({"step": b["step"], "slot": b["round"]["slot"], "issued_at": b["round"]["issued_at"],
                             "reward": P.reward(b["round"]["slot"]), "service": [x[0] for x in b["round"]["service"]],
                             "probation": [x[0] for x in b["round"]["probation"]]})
        return jsonr({"rounds": list(reversed(rows))})

    @r.post("/v1/submit")
    async def submit_obj(req):
        try:
            msg = decode(req.body)
        except Reject as e:
            raise HTTPError(400, str(e)) from e
        if type(msg) is not dict or msg.get("t") not in ("tx", "claim", "evidence", "change", "full_delivery"):
            raise HTTPError(400, "unsupported submission")
        try:
            if msg["t"] == "tx":
                tid = led.submit_tx(msg["tx"])
                if submit:
                    submit(msg)
                return jsonr({"accepted": True, "txid": tid, "status": "pending",
                              "note": "pending until COMMIT certificates for every input exist"})
            if msg["t"] == "claim":
                led.submit_claim(msg["claim"])
            elif msg["t"] == "evidence":
                led.add_evidence(msg["proof"])
                return jsonr({"accepted": True, "status": "locally-verified"})
            elif msg["t"] == "full_delivery":
                fresh = led.submit_delivery(msg["delivery"], led.clock())
                if fresh and submit:
                    submit(msg)
                return jsonr({"accepted": True, "status": "awaiting-certification"})
            else:
                led.submit_change(msg["change"])
            if submit:
                submit(msg)
            return jsonr({"accepted": True})
        except Reject as e:
            raise HTTPError(422, str(e))

    return r


def parse_address(text: str) -> str:
    from ..wallet.address import parse
    try:
        return parse(text)
    except Reject as e:
        raise HTTPError(400, str(e))


def summarize_step(rec: dict) -> dict:
    b = rec["body"]
    rnd = b["round"]
    return {"step": b["step"], "value": rec["qc"]["value"], "version": b["version"], "view": rec["qc"]["view"],
            "signers": [x[0] for x in rec["qc"]["sigs"]],
            "round": None if rnd is None else {"slot": rnd["slot"], "issued_at": rnd["issued_at"],
                                               "reward": P.reward(rnd["slot"]), "service": len(rnd["service"])},
            "claims": len(b["claims"]), "fees": len(b["fees"]), "evidence": len(b["evidence"]),
            "change": None if b["change"] is None else b["change"]["kind"], "ready": bool(rec["ready"])}


def op_view(led, op, o, brief=True) -> dict:
    s = led.reg.s
    v = {"op": op, "seat": o["seat"], "region": o["region"], "label": o["label"], "status": o["status"],
         "tags": o["tags"], "available": o["available"], "locked": o["locked"], "minted": o["minted"],
         "fees": o["fees"], "recycled": o["recycled"], "penalty": o["penalty"], "claimed": o["claimed"],
         "service": o["service"], "claim_nonce": o["claim_nonce"], "admitted_round": o["admitted_round"], "conviction": o["conviction"],
         "current_key_id": pq.key_id(o["keys"][-1][0]), "last_service_round": o["last_service_round"]}
    if "assigned" in o:
        v["qualification"] = custody.qualification(o, s["rounds"])
    if o["status"] == "candidate":
        p = led.params
        v["probation"] = {"served_rounds": s["rounds"] - o["admitted_round"], "required_rounds": p.probation_rounds,
                          "service": o["service"], "reserve_target": led.reg.target(s)}
    if not brief:
        v["keys"] = [{"key_id": pq.key_id(k), "public": k, "from_version": a, "to_version": b} for k, a, b in o["keys"]]
        v["payout_key"] = o["payout"]
        v["p2p_key_id"] = pq.key_id(o["p2p"])
        v["upcoming_releases"] = sorted(([int(k), a] for k, a in o["maturities"].items()))[:20]
        v["exit_until"] = o["exit_until"]
    return v


def signed_decisions(led, o) -> list:
    keys = {k for k, _, _ in o["keys"]}
    out = []
    for i in range(max(0,len(led.records)-200),len(led.records)):
        rec = led.records[i]
        cfg = led.config(rec["qc"]["version"])
        seats = {s for s, _ in rec["qc"]["sigs"]}
        if any(cfg.key_of.get(s) in keys for s in seats):
            out.append({"step": rec["body"]["step"], "value": rec["qc"]["value"], "view": rec["qc"]["view"]})
    return list(reversed(out))[:50]
