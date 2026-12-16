"""Non-authoritative candidate screening. Never consumed by consensus."""
from ..core.codec import H, integer, require

WINDOW = 51840
REVIEW = 8640
STAGES = (4,7,10,16,25,37,55,82,121,181)


def assess(history, now):
    """History consists of complete certified daily counter buckets, oldest first."""
    require(integer(now), 'review height')
    daily = history['days']
    require(type(daily) is list and len(daily) <= 180, 'window')
    missing = []
    observed = up = assigned = served = 0
    last = -1
    for d in daily:
        end = d['end']
        require(integer(end,288,now) and end > last and end%288 == 0 and end > now-WINDOW,
                'invalid or expired coverage')
        last = end
        require(integer(d['observed'],0,288) and integer(d['up'],0,d['observed'])
                and integer(d['assigned'],0,288) and integer(d['delivered'],0,d['assigned']), 'daily totals')
        observed += d['observed']
        up += d['up']
        assigned += d['assigned']
        served += d['delivered']
    if now-history['since'] < WINDOW:
        missing.append('age')
    if len(daily) < 180 or observed < WINDOW*9//10:
        missing.append('coverage')
    elif 100*up < 98*observed:
        missing.append('availability')
    if assigned < 100:
        missing.append('demand')
    elif 100*served < 95*assigned:
        missing.append('performance')
    for key in ('opt_in','synced','independent_path'):
        if history[key] is not True:
            missing.append(key)
    if history['locked'] < 100000000:
        missing.append('reserve')
    if history['conviction']:
        missing.append('revoked')
    if history['maintenance_until'] > now:
        missing.append('maintenance')
    return missing


def review(head, now, histories, seats, capacity_ok=False):
    """Deterministic vacancy-first planning, pinned to a single input digest."""
    require(integer(now) and now%REVIEW == 0 and len(seats) in STAGES, 'review boundary')
    snapshot = H(['OMUNTA/v21/election-study',head,now,histories,seats])
    queue = sorted((h['since'],op) for op,h in histories.items()
                   if op not in seats and not assess(h,now))
    vacant = [i for i,op in enumerate(seats) if op is None]
    n = len(seats)
    if not vacant and capacity_ok and n < STAGES[-1]:
        target = STAGES[STAGES.index(n)+1]
        if len(queue) >= target-n:
            vacant = list(range(n,target))
    return dict(snapshot=snapshot, eligible=[op for _,op in queue],
                proposals=[[seat,op] for seat,(_,op) in zip(vacant,queue)], activated=False)
