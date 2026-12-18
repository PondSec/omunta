"""Experimental authenticated recovery fragments. No proof of hardware independence."""
from .codec import H, encode, require
from .rewards import assignment_ids, assignment_ids_ordered

DOMAIN = 'OMUNTA/v0.21/custody'
PROFILE = 'v21-custody'
MAX_FRAGMENT = 65536


def split(body, width):
    data = encode(body)
    # Fixed disjoint ranges. Oversized records receive partial coverage only.
    return [data[len(data)*i//width:min(len(data)*(i+1)//width, len(data)*i//width+MAX_FRAGMENT)]
            for i in range(width)]


def snapshot(state, roster, limit, *, ordered=False):
    width = min(len(roster), limit)
    if not width or not state['last']:
        return {}
    # Use certified rounds for rotation, independent of skipped time slots.
    assign = assignment_ids_ordered if ordered else assignment_ids
    ops = assign(roster, state['rounds'], width)
    ordered = sorted(ops, key=lambda op: H([DOMAIN, state['head'], op]))
    return {op: {'index': i, 'digest': state['fragments'][i], 'key_version': 0,
                 'id': H([DOMAIN, state['head'], state['step'], op, 0, i, state['fragments'][i]])}
            for i, op in enumerate(ordered)}


def message(assignment, op, digest):
    task = assignment['tasks'][op]
    require(digest == task['digest'], 'wrong assigned fragment')
    return [DOMAIN, assignment['chain'], assignment['config'], assignment['parent'],
            assignment['step'], assignment['slot'], task['id'], op, digest]


def qualification(account, rounds):
    """Observation only. Receipt completion cannot establish independent uptime."""
    assigned, delivered = account['assigned'], account['service']
    age = rounds - account['admitted_round']
    missing = ['independent_availability', 'sync_certificate', 'operator_opt_in']
    if age < 51840:
        missing.append('age')
    if assigned < 100:
        missing.append('coverage')
    elif delivered * 100 < assigned * 95:
        missing.append('performance')
    if account['locked'] < 100_000_000:
        missing.append('reserve')
    if account['conviction']:
        missing.append('conviction')
    return dict(rounds=age, assigned=assigned, delivered=delivered,
                success_bps=delivered*10000//assigned if assigned else None,
                stage='onboarding' if age < 2016 else 'limited' if age < 8640 else 'regular',
                missing=missing, eligible=False, target_rounds=51840, target_availability_bps=9800)
