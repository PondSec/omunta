"""SYBIL-002. Frozen control-domain rotation for isolated 7x4 planning only."""
import hashlib
import json
from math import gcd


def plan(order, election):
    """Return seven regions, each indexed by permanent seat slot.

    An independent process must certify and order eligible control domains
    before scheduling. A four-row sliding window is mapped to fixed slots
    by absolute row number, so incumbents never change their seat IDs.
    """
    if type(election) is not int or election < 0:
        raise ValueError("expected nonnegative election")
    if not isinstance(order, (tuple, list)) or any(
        type(d) is not str or not d or d.strip() != d for d in order
    ):
        raise ValueError("expected ordered domain labels")
    n = len(order)
    if n < 42 or len(set(order)) != n:
        raise ValueError("need at least 42 distinct control domains")
    # Row t leaves at t+4. Its last member must miss the entire next
    # incoming row t+5, whose last offset is 41 relative to row t.
    regions = [[None] * 4 for _ in range(7)]
    for row in range(election, election + 4):
        for region in range(7):
            regions[region][row % 4] = order[(7 * row + region) % n]
    # Repeat when both the domain offset and the departing slot reset.
    return {"period": 4 * n // gcd(n, 28), "regions": regions}


def _index(records):
    """Index externally attested [domain, unit, signing key] nominations."""
    domains, units, keys = {}, set(), set()
    if not isinstance(records, list):
        raise ValueError("expected nomination array")
    for record in records:
        if not isinstance(record, list) or len(record) != 3 or any(
            type(x) is not str or not x or x.strip() != x for x in record
        ):
            raise ValueError("expected [domain, unit, signing key]")
        domain, unit, key = record
        if domain in domains or unit in units or key in keys:
            raise ValueError("duplicate domain, unit or signing key")
        domains[domain] = (unit, key)
        units.add(unit)
        keys.add(key)
    return domains


def allocation(frozen, eligible, election, previous=None):
    """Plan a complete term. Refuse transitions from a different predecessor.

    The caller must authenticate the frozen order, current eligible nominations
    and prior state. Only the original nominee may serve a scheduled seat.
    """
    nominees = _index(frozen)
    current = _index(eligible)
    order = list(nominees)
    result = plan(order, election)

    def bind(regions):
        return [[[d, *nominees[d]] for d in region] for region in regions]

    # Bind the waiting list too. Matching only incumbents permits a future
    # row to be reordered or the next election number to skip a full cycle.
    encoded = json.dumps(frozen, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    roster_id = hashlib.sha256(b"omunta/control-rotation/lab/v1\0" + encoded).hexdigest()

    def state(t, schedule):
        return {"election": t, "roster": roster_id, "period": schedule["period"],
                "seats": bind(schedule["regions"])}

    expected = state(election - 1, plan(order, election - 1)) if election else None
    if previous != expected or (election and (type(previous["election"]) is not int
                                               or type(previous["period"]) is not int)):
        raise ValueError("previous seats do not match frozen schedule")
    for region in result["regions"]:
        for domain in region:
            if current.get(domain) != nominees[domain]:
                raise ValueError("scheduled nominee missing or changed")
    return state(election, result)
