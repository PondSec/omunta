"""Genesis-pinned reward budgets for the isolated weighted experiment."""
from math import gcd

from . import pq
from .certs import check_sigs
from .codec import H, MAX_WIRE, fields, hexstr, integer, require

DOMAIN = 'OMUNTA/v0.20/reward-delivery'
WEIGHTS = (5, 10, 20, 30, 50)
MODELS = ('weighted', 'fixed-70-30', 'weighted-cursor', 'split-cursor')
CURSOR_MODELS = ('weighted-cursor', 'split-cursor')
MAX_ROSTER = 64
MAX_TASKS = 8


def delivery_task_bound(guardian_slots):
    """Reserve room for certification and keep a batch below half a frame."""
    worst_receipt = (guardian_slots + 1) * (pq.DSA_SIG * 2 + 144) + 256
    return min(MAX_TASKS, (MAX_WIRE // 2) // worst_receipt)


def budgets(amount, guardian_slots, full_tasks, model, weight, floor_percent):
    """Split the preassigned budget before a participant can withhold work."""
    require(integer(amount) and integer(guardian_slots, 1) and integer(full_tasks)
            and model in MODELS and weight in WEIGHTS and integer(floor_percent, 0, 100), 'reward budget inputs')
    if model == 'fixed-70-30':
        guardian = amount * 70 // 100
    elif model == 'split-cursor':
        # v0.24: fixed genesis-pinned guardian share, independent of the number
        # of tasks or seats. The Full Node part is paid only for delivered
        # assigned tasks; with an empty pool it stays unissued (never moved to
        # guardians, so guardians gain nothing from a small pool).
        guardian = amount * floor_percent // 100
    else:
        guardian_mass = guardian_slots * weight
        guardian = max(amount * guardian_mass // (guardian_mass + full_tasks),
                       (amount * floor_percent + 99) // 100)
    return guardian, amount - guardian


def remainder_offset(rounds, roster_size, width, budget):
    """Advance extras on each visit of the same assignment window.

    The window repeats every roster_size/gcd(roster_size,width) rounds.
    Only certified rounds count. At a budget change use the new remainder
    and the absolute visit index, without carrying debt between epochs.
    """
    require(integer(rounds) and integer(roster_size, 1) and integer(width, 1, roster_size)
            and integer(budget), 'remainder inputs')
    period = roster_size // gcd(roster_size, width)
    return ((rounds // period) * (budget % width)) % width


def assignment_ids(roster, slot, limit):
    return assignment_ids_ordered(sorted(roster), slot, limit)


def assignment_ids_ordered(keys, slot, limit):
    """Choose from an already sorted roster without copying the entire pool."""
    if not keys:
        return []
    size = len(keys)
    width = min(limit, size)
    offset = slot * width % size
    return sorted(keys[(offset + i) % size] for i in range(width))


def delivery_message(chain, parent, step, slot, op, content, config):
    return [DOMAIN, 'delivery', chain, parent, step, slot, op, content, config]


def delivery(ledger_state, cfg, eligible, receipt):
    require(fields(receipt, 'op content signature acknowledgments') and hexstr(receipt['op'], 32)
            and receipt['op'] in eligible and hexstr(receipt['content'], 32), 'full-node delivery assignment')
    op = receipt['op']
    st = ledger_state
    if 'tasks' in st:
        from .custody import message
        m = message(st, op, receipt['content'])
    else:
        require(receipt['content'] == st['content'], 'delivery must cover the assigned certified object')
        m = delivery_message(st['chain'], st['parent'], st['step'], st['slot'], op, st['content'], cfg.digest)
    require(pq.verify(eligible[op], m, receipt['signature']), 'full-node delivery signature')
    signers = check_sigs(cfg, receipt['acknowledgments'], [DOMAIN, 'received', H(m)])
    require(cfg.geometry.satisfied(signers), 'delivery does not meet both acknowledgment quorums')
    return op
