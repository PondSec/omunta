"""Finite two-value model of a frozen signer cut. No runtime membership change."""
from itertools import combinations, product
import json

STAGES = (4,7,10,16,25,37,55,82,121,181)


def q(n):
    return n-(n-1)//3


def check(n, faults):
    # Enumerate a delayed A certificate and a freeze quorum. For symmetry the
    # faulty identities are the first f. A commit from outside the cut can be
    # produced before or after it. Only honest reporters preserve A.
    seats = set(range(n))
    honest = seats-set(range(faults))
    quorums = [set(x) for x in combinations(seats,q(n))]
    total = unsafe = 0
    example = None
    for old, frozen in product(quorums,repeat=2):
        total += 1
        if not (old & frozen & honest):
            unsafe += 1
            if example is None:
                example = dict(old=sorted(old),frozen=sorted(frozen),hidden=sorted(old-frozen))
    return dict(n=n,faults=faults,cuts=total,old_ready_alone=total,freeze_union_conflicts=unsafe,example=example)


def outcomes():
    # A and B can be locked or committed on either of two distinct inputs.
    # A failed tx must not recreate its refund until the conflict is certified.
    states = ('open','lockA','lockB','commitA','commitB')
    checked = blocked = 0
    for rows in product(states,repeat=6):
        checked += 1
        # Three old reports per coin, two objects. The new cohort imports all
        # reports or blocks when contradictory. No inferred refund.
        values = [{s[-1] for s in rows[i:i+3] if s != 'open'} for i in [0,3]]
        if any(len(x)>1 for x in values):
            blocked += 1
            continue
        for i, imported in enumerate(values):
            for row in rows[i*3:i*3+3]:
                assert row == 'open' or imported == {row[-1]}
    return dict(states=checked,conflicting_reports_blocked=blocked)


if __name__ == '__main__':
    print(json.dumps(dict(cuts=[check(n,f) for n,f in [(4,1),(4,2),(7,2),(10,3),(16,5)]],
        journals=outcomes(), stages=[dict(old=n,new=m,old_floor=q(n),new_floor=q(m),
        minimum_old_overlap=2*q(n)-n,assumed_faults=(n-1)//3) for n,m in zip(STAGES,STAGES[1:])]),indent=2))
