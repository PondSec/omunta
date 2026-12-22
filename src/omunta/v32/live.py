"""Genesis-bound AQ7 resizing for the cooperative registry (Q7-003a)."""
from ..core.codec import require
from ..core.quorum import AQ7, Geometry
from .controller import Policy

POLICY = Policy()


def layout(n):
    """Match the canonical ordering of the signed devnet declarations."""
    require(type(n) is int and n in POLICY.ladder, "AQ7 size outside the certified ladder")
    return Geometry(tuple((f"r{i}", tuple(sorted(f"r{i}-g{j}" for j in range(n))))
                          for i in range(7)), AQ7)


def check_step(old, new):
    require(old.rule == new.rule == AQ7 and old == layout(old.per_region)
            and new == layout(new.per_region), "noncanonical live AQ7 geometry")
    require(abs(POLICY.ladder.index(old.per_region) - POLICY.ladder.index(new.per_region)) == 1,
            "AQ7 transition must use adjacent sizes")


def initial():
    return {"last_change": 0, "history": [], "decision": None}


def resize(coop, state, election):
    """Derive a complete plan from a certified cutoff. Never resize on partial placement."""
    from ..ocgp import messages, selection
    from ..core.rewards import delivery_task_bound
    from .controller import decide, measurement

    o = state["ocgp"]
    snap, members, live = o["snapshot"], o["members"], o["live"]
    old = coop.geometry
    if not snap or snap["election"] != election or snap["version"] != state["version"]:
        live["history"] = []
        live["decision"] = None
        return None
    queues = {r: [] for r, _ in old.regions}
    eligible = set()
    for cid, region, *_ in snap["pool"]:
        member = members[cid]
        if member["revoke_pending"] or coop.cooling(member, election):
            continue
        if coop.qualified_or_active(state, cid):
            eligible.add(cid)
            if state["ops"][cid]["status"] == "member":
                queues[region].append(cid)
    positions = {cid: i for i, cid in enumerate(o["pool"])}
    for queue in queues.values():
        queue.sort(key=lambda c: (members[c]["queue_since"], positions[c]))
    counts = [sum(members[c]["region"] == region for c in eligible) for region in queues]
    history = live["history"]
    if history and history[-1]["period"] != election - 1:
        history.clear()
    history.append(measurement(election, counts, snap["root"]))
    del history[:-POLICY.k_down]
    decision = decide(old.per_region, live["last_change"], history, POLICY)
    live["decision"] = decision
    if decision["action"] not in ("grow", "shrink"):
        return None
    new = layout(decision["target_n"])
    check_step(old, new)
    if coop.p.full_task_limit > delivery_task_bound(new.n):
        decision["blocked"] = "delivery receipts exceed target frame budget"
        return None
    # A vesting tranche divides its remainder over the original layout.
    if state["tranches"]:
        decision["blocked"] = "recycling tranche still vesting"
        return None
    plan = dict(election=election, snapshot=snap["root"], version=state["version"],
                changes=[], vacate=[], overdue=[], moves=[], target_n=new.per_region,
                previous=coop.reg.config().digest, decision=decision["digest"])
    cohort = coop.cohort_of_fn(state)
    occupied = {seat: entry["occupant"] for seat, entry in state["seats"].items()}
    population = selection.cohort_counts((c for c in occupied.values() if c), cohort)
    for (region, seats), (_, target) in zip(old.regions, new.regions):
        incumbents = [(seat, occupied[seat]) for seat in seats if occupied[seat]]
        if any(c not in eligible for _, c in incumbents):
            decision["blocked"] = "ordinary mandate change required"
            return None
        if new.n > old.n:
            slots = [(seat, None) for seat in target if not occupied.get(seat)]
            picked, missing = selection.select(slots, queues[region], cohort, population, coop.p.cohort_seat_cap)
            if missing:
                decision["blocked"] = "not enough cohort-eligible successors"
                return None
            plan["changes"].extend(picked)
        else:
            if len(incumbents) < len(target):
                decision["blocked"] = "target region cannot be filled"
                return None
            incumbents.sort(key=lambda pair: (members[pair[1]]["mandate_since"], pair[0]))
            for seat, cid in incumbents[:-len(target)]:
                plan["vacate"].append([seat, cid])
            keep = dict(incumbents[-len(target):])
            free = iter(seat for seat in target if seat not in keep)
            for seat, cid in keep.items():
                if seat not in target:
                    plan["moves"].append([seat, next(free), cid])
            if any(state["seats"][seat][k] for seat in seats if seat not in target
                   for k in ("fee_ready", "recycle_ready")):
                decision["blocked"] = "removed seat still has pending credit"
                return None
    plan["hash"] = messages.plan_hash(coop.chain, plan)
    return plan


def begin(coop, state, plan):
    old = coop.geometry
    new = layout(plan["target_n"])
    check_step(old, new)
    require(plan["previous"] == coop.reg.config().digest and plan["version"] == state["version"],
            "stale AQ7 configuration")
    require(not state["tranches"], "pending recycling tranche")
    for seat in sorted(set(new.seats) - set(old.seats)):
        state["seats"][seat] = dict(occupant=None, candidate=None, fee_ready=0, recycle_ready=0)
    return new


def finish(state, plan, new):
    seats = state["seats"]
    for source, target, cid in plan["moves"]:
        require(seats[source]["occupant"] == cid and seats[target]["occupant"] is None,
                "invalid AQ7 seat transfer")
        seats[source]["occupant"] = None
        seats[target]["occupant"] = cid
        state["ops"][cid]["seat"] = target
    for seat in set(seats) - set(new.seats):
        entry = seats.pop(seat)
        require(not any(entry.values()), "AQ7 cannot remove a funded or occupied seat")
    require(all(st["occupant"] is not None for st in seats.values()), "incomplete AQ7 roster")
    state["ocgp"]["live"]["last_change"] = plan["election"]
