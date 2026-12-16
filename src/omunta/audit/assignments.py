"""Deterministic audit round for local observations and isolated experiments.

The snapshot covers public certificates. Outside randomness, participation
and result registration are supplied by the experiment, not by consensus.
"""
from dataclasses import dataclass

from ..core import evidence as ev, pq
from ..core.codec import H, decode, encode, hexstr, integer, require
from ..core.registry import REGISTRY, next_head

DOMAIN = 'OMUNTA/v0.20/audit'
MAX_STEPS = 64
MAX_ASSIGNMENTS = 64
MAX_TASK_ROWS = 128
VOTES = 'registry-votes'
MONEY = 'slot-emission'


def digest(kind, *parts):
    return H([DOMAIN, kind, *parts])


def levels(leaves):
    current = [digest('leaf', leaf) for leaf in leaves]
    require(current, 'empty audit tree')
    tree = [current]
    while len(current) > 1:
        current = [digest('branch', current[i], current[min(i + 1, len(current) - 1)])
                   for i in range(0, len(current), 2)]
        tree.append(current)
    return tree


def opening(tree, index):
    proof = []
    for layer in tree[:-1]:
        proof.append(layer[min(index ^ 1, len(layer) - 1)])
        index //= 2
    return proof


def root_from_opening(leaf, index, proof, size):
    require(integer(index, 0, size - 1) and type(proof) is list
            and len(proof) == (size - 1).bit_length(), 'opening shape')
    root = digest('leaf', leaf)
    for sibling in proof:
        require(hexstr(sibling, 32), 'opening sibling')
        root = digest('branch', sibling, root) if index % 2 else digest('branch', root, sibling)
        index //= 2
    return root


@dataclass(frozen=True)
class Snapshot:
    chain: str
    head: str
    step: int
    certified_round: int
    root: str
    rows: tuple[bytes, ...]


def freeze(ledger, start, end):
    """Export only QC signatures and emission inputs rederived from certified records."""
    with ledger.mu:
        require(integer(start, 0, ledger.reg.step - 1) and integer(end, start + 1, ledger.reg.step)
                and end - start <= MAX_STEPS, 'audit scope')
        entries = []
        prior_slot, number = -1, 0
        for k in range(end):
            rec = ledger.records[k]
            body, qc = rec['body'], rec['qc']
            config = ledger.config(body['version'])
            if k >= start:
                for seat, sig in qc['sigs']:
                    vote = {field: qc[field] for field in ev.VOTE_FIELDS.split()}
                    entries.append({'kind': VOTES, 'step': k, 'seat': seat, 'vote': vote, 'signature': sig,
                                    'key': config.key_of[seat], 'eligible': seat in config.eligible,
                                    'config': config.digest, 'record': qc['value']})
            if body['round'] is not None:
                rnd = body['round']
                slot = rnd['slot']
                if k >= start:
                    entries.append({'kind': MONEY, 'step': k, 'prior_slot': prior_slot, 'slot': slot,
                                    'issued_at': rnd['issued_at'], 'record': qc['value']})
                prior_slot = slot
                number += 1
        head = next_head(ledger.chain, end - 1, body['parent'], qc['value'])
        root = levels(entries)[-1][0]
        return Snapshot(ledger.chain, head, end, number, root, tuple(map(encode, entries)))


def result(row, reuse=False):
    """The dishonest comparison strategy presumes signatures are valid."""
    source = digest('input', row)
    if row['kind'] == VOTES:
        vote = row['vote']
        checked = row['eligible'] and vote['config'] == row['config'] and vote['value'] == row['record']
        verified = checked and (reuse or pq.verify(row['key'], ev.message(vote), row['signature']))
        return {'input': source, 'result': 'valid' if verified else 'technical-deviation',
                'key_id': pq.key_id(row['key']), 'message': digest('vote-message', ev.message(vote))}
    slot, prior = row['slot'], row['prior_slot']
    epoch = slot // 420_420
    # Independent calculation. This is the slot cap, before applying service credits.
    maximum = 2_000_000_000 // (2 ** epoch) if epoch < 31 else 0
    return {'input': source, 'result': 'valid' if prior < slot <= row['issued_at'] else 'technical-deviation',
            'epoch': epoch, 'maximum_atoms': maximum, 'skipped_slots': slot - prior - 1}


def order(seed, domain, values):
    return sorted(values, key=lambda x: (digest(domain, seed, x), x))


def assignments(snapshot, roster, frozen_seed, windows, demand, budget, overlap_percent=10):
    """Allocate bounded, mostly disjoint work; one assignment per operator."""
    require(hexstr(frozen_seed, 32) and 0 <= overlap_percent <= 50, 'experiment parameters')
    require(1 <= len(roster) <= 10_000 and all(integer(n, 1, MAX_ASSIGNMENTS) for n in demand.values())
            and 1 <= sum(demand.values()) <= MAX_ASSIGNMENTS
            and set(demand) <= {VOTES, MONEY}, 'audit demand')
    require(integer(budget) and len(windows) == 3 and all(integer(w) for w in windows)
            and snapshot.certified_round < windows[0] < windows[1] < windows[2], 'audit windows')
    directory = sorted([operator, version, public] for operator, (version, public) in roster.items())
    require(all(hexstr(op, 32) and integer(ver) and pq.valid_public(pub) for op, ver, pub in directory)
            and len({pub for _, _, pub in directory}) == len(directory), 'audit roster')
    # Hash rows separately: a large bounded directory can exceed a wire message.
    roster_root = levels([digest('operator', entry) for entry in directory])[-1][0]
    epoch = digest('round', snapshot.chain, snapshot.head, snapshot.root, roster_root, windows,
                   sorted(demand.items()), budget, overlap_percent, frozen_seed)
    operators = order(epoch, 'operator-rank', roster)
    selected = 0
    for kind in sorted(demand):
        available = [i for i, raw in enumerate(snapshot.rows) if decode(raw)['kind'] == kind]
        ranked = order(epoch, kind, available)
        count = min(demand[kind], len(ranked), len(operators) - selected)
        for i in range(count):
            operator = operators[selected]
            selected += 1
            version, public = roster[operator]
            chunk = ranked[len(ranked) * i // count:len(ranked) * (i + 1) // count][:MAX_TASK_ROWS]
            overlap = min(len(chunk) * overlap_percent // 100, MAX_TASK_ROWS - len(chunk))
            other = i + 1 if i + 1 < count else 0
            if count > 1 and overlap:
                chunk += ranked[len(ranked) * other // count:][:overlap]
            body = {'chain': snapshot.chain, 'epoch': epoch, 'head': snapshot.head, 'step': snapshot.step,
                    'root': snapshot.root, 'roster': roster_root, 'kind': kind, 'operator': operator,
                    'key_version': version, 'audit_key': public, 'indices': sorted(set(chunk)),
                    'windows': list(windows), 'upper_atoms': budget // sum(demand.values())}
            yield dict(body, id=digest('assignment', body))


def commitment(task, leaves, salt):
    require(hexstr(salt, 32) and len(leaves) == len(task['indices']), 'audit commitment inputs')
    return digest('commit', task['id'], levels(leaves)[-1][0], salt)


class ObservationRound:
    """Experiment state machine. Registration/clock are injected by the harness."""

    def __init__(self, snapshot, tasks, certified_round, challenge_seed_digest):
        self.snapshot = snapshot
        self.tasks = {task['id']: task for task in tasks}
        require(self.tasks and len(self.tasks) <= MAX_ASSIGNMENTS and hexstr(challenge_seed_digest, 32),
                'audit round bounds')
        self.certified_round = certified_round
        self.challenge_seed_digest = challenge_seed_digest
        self.challenge_seed = None
        self.challenges = {}
        self.commits = {}
        self.receipts = {}

    def commit(self, task_id, bound, signature):
        task = self.tasks[task_id]
        require(self.challenge_seed is None and task['windows'][0] <= self.certified_round() < task['windows'][1]
                and task_id not in self.commits and hexstr(bound, 32), 'audit commitment window or replay')
        require(pq.verify(task['audit_key'], [DOMAIN, 'commit-signed', task_id, bound], signature),
                'audit commitment signature')
        self.commits[task_id] = bound

    def challenge(self, secret, samples):
        require(self.challenge_seed is None and integer(samples, 1, MAX_TASK_ROWS) and hexstr(secret, 32)
                and self.challenge_seed_digest == digest('challenge-secret', secret), 'audit challenge')
        require(all(task['windows'][1] <= self.certified_round() < task['windows'][2]
                    for task in self.tasks.values()), 'challenge window')
        self.challenge_seed = digest('challenge', self.snapshot.chain, self.snapshot.root, secret,
                                     sorted(self.commits.items()))
        for task_id in self.commits:
            ranked = order(self.challenge_seed, task_id, range(len(self.tasks[task_id]['indices'])))
            self.challenges[task_id] = tuple(sorted(ranked[:samples]))
        return dict(self.challenges)

    def reveal(self, task_id, salt, root, openings, signature):
        task = self.tasks[task_id]
        require(self.challenge_seed is not None and task['windows'][1] <= self.certified_round() < task['windows'][2]
                and task_id not in self.receipts and hexstr(salt, 32) and hexstr(root, 32), 'audit reveal window or replay')
        positions = self.challenges.get(task_id, ())
        require(positions and len(openings) == len(positions), 'audit challenge selection')
        require(self.commits.get(task_id) == digest('commit', task_id, root, salt), 'audit commitment mismatch')
        require(pq.verify(task['audit_key'], [DOMAIN, 'reveal-signed', task_id, self.challenge_seed, root, salt],
                          signature), 'audit opening signature')
        for index, (leaf, proof) in zip(positions, openings):
            require(root == root_from_opening(leaf, index, proof, len(task['indices'])), 'audit opening mismatch')
            row = decode(self.snapshot.rows[task['indices'][index]])
            require(leaf == result(row), 'audit result mismatch')
        receipt = {'task': task_id, 'operator': task['operator'], 'checked': len(positions),
                   'hypothetical_atoms': task['upper_atoms'], 'payable_atoms': 0, 'qualification_credit': 0}
        self.receipts[task_id] = receipt
        return receipt
