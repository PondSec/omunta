"""Independent event-calendar oracle, long-horizon reserve and collusion models."""
import argparse
import json
from collections import defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
import random
from omunta_legacy import poea_v18 as V, policy, resilience as R


def allot(total,seats,t):
    out=dict.fromkeys(seats,total//len(seats))
    for i in range(total%len(seats)): out[seats[(t+i)%len(seats)]]+=1
    return out


def oracle(seats,lock,horizon,cap,history):
    # Independent calendar: schedule future atom deltas upfront at conviction;
    # no shared Book, tranche-vesting implementation or maturity index.
    earnings=dict.fromkeys(seats,0); fresh=dict.fromkeys(seats,0); recycled=dict.fromkeys(seats,0)
    free=dict.fromkeys(seats,0); penalty=dict.fromkeys(seats,0); escrow=[]; banned=set()
    calendar=defaultdict(list); ready=dict.fromkeys(seats,0); pool=0; issued=0; scheduled=0
    snapshots=[]
    for t,(receipts,convictions) in enumerate(history):
        for k in convictions:
            banned.add(k); confiscated=sum(n for at,op,n in escrow if op==k)
            escrow=[x for x in escrow if x[1]!=k]; penalty[k]+=confiscated;pool+=confiscated
            for s,total in allot(confiscated,seats,t+1).items():
                for j in range(1,horizon+1):
                    amount=total*j//horizon-total*(j-1)//horizon
                    if amount:calendar[t+j].append((s,amount))
        remaining=[]
        for at,k,n in escrow:
            if at<=t:free[k]+=n
            else:remaining.append((at,k,n))
        escrow=remaining
        for k,n in calendar.pop(t,[]):ready[k]+=n
        reward=policy.reward(t); scheduled+=reward
        allocations=allot(reward,seats,t); limits=allot(cap,seats,t)
        for k in receipts-banned:
            new=allocations[k]; extra=min(limits[k],ready[k]); ready[k]-=extra;pool-=extra
            fresh[k]+=new;recycled[k]+=extra;issued+=new
            old=earnings[k];earnings[k]+=new+extra;w=earnings[k]*46//100-old*46//100
            free[k]+=new+extra-w
            if w:escrow.append((t+lock,k,w))
        locked=dict.fromkeys(seats,0)
        for _,k,n in escrow:locked[k]+=n
        snapshots.append((issued,scheduled,pool,dict(ready),{k:(fresh[k],recycled[k],free[k],locked[k],penalty[k]) for k in seats}))
    return snapshots


def check(seats,lock,horizon,cap,history):
    b=V.Book(seats,lock_rounds=lock,probation_rounds=lock,recycle_rounds=horizon,min_reserve=1,recycle_cap=cap)
    states=oracle(seats,lock,horizon,cap,history)
    for (receipts,convictions),expected in zip(history,states):
        for k in convictions:b.slash(k)
        b.tick(receipts); b.audit()
        actual=(b.issued,b.scheduled,b.pool,dict(b.ready_by_seat),{k:(a.minted,a.recycled,a.available,a.locked,a.penalty) for k,a in b.accounts.items()})
        assert actual==expected,(actual,expected)


def run():
    cases=steps=0; keys=tuple('abcd')
    for lock,horizon in product((1,2,3),(1,3,7)):
        for actions in product(range(3),repeat=5):
            history=[]; banned=set()
            for i,a in enumerate(actions):
                k=keys[i%4]; conv={k} if a==2 and k not in banned else set();banned|=conv
                receipts=(set(keys)-banned)-({k} if a==0 else set())
                history.append((receipts,conv))
            check(keys,lock,horizon,9876543,history);cases+=1;steps+=len(history)
    rng=random.Random(1818);random_cases=500;random_steps=0
    for _ in range(random_cases):
        seats=tuple(f'{i:03d}' for i in range(rng.randint(4,31)));banned=set();history=[]
        for _ in range(rng.randint(20,80)):
            active=set(seats)-banned;conv={k for k in active if rng.random()<.015};banned|=conv
            history.append(({k for k in active-conv if rng.random()<.75},conv))
        check(seats,rng.randint(1,12),rng.randint(1,20),rng.randint(1,policy.INITIAL),history);random_steps+=len(history)
    # Real default 180-day earned reserve + full 360-day recycling schedule,
    # no cryptographic network claimed for this accounting-only run.
    b=V.Book(tuple('abcd'))
    for _ in range(V.LOCK):b.tick(set('abcd'))
    b.audit();initial=b.summary();assert initial['locked_atoms']==476_928*policy.ATOMS
    lost=b.slash('a');expected_quota=allot(lost,b.seats,b.epoch+1);b.nominate('a','new-a')
    for _ in range(V.RECYCLE+1):
        b.tick(set(b.earners().values())-{None})
        if b.mature('new-a'):b.activate('new-a')
    b.audit();assert b.pool==0 and b.accounts['new-a'].status=='active'
    for k in 'bcd':assert b.accounts[k].recycled==expected_quota[k]
    assert b.accounts['new-a'].recycled==expected_quota['a']
    # No siphoning of unpaid quotas, even if a single remaining operator is paid.
    c=V.Book(tuple('abcd'),lock_rounds=3,probation_rounds=3,recycle_rounds=4,min_reserve=1)
    c.tick(set('abcd'));lost2=c.slash('a');quota=allot(lost2,c.seats,c.epoch+1)
    for _ in range(100):c.tick({'b'})
    c.audit();assert c.accounts['b'].recycled==quota['b'] and c.pool==lost2-quota['b']
    # Compare identical geometry, three distinct certificate rules.
    exposure=[]
    for mode in ('regional','flat','hybrid'):
        shape=R.shape((31,)*7,mode); result=R.independent_minimum(shape)
        assert result['status']=='solver_optimal',result
        threshold=result['minimum'];nominal=Fraction(476928*threshold,217)
        exposure.append(dict(mode=mode,guardians=217,minimum_overlap_keys=threshold,
                             nominal_loss_omt=round(float(nominal),8),exact_nominal=str(nominal),guaranteed_attacker_loss_omt=0))
    return dict(exhaustive_histories=cases,exhaustive_steps=steps,random_histories=random_cases,random_steps=random_steps,
                full_default_rounds=b.epoch,default_initial_reserve_atoms=initial['locked_atoms'],full_recycling_completed=b.pool==0,
                censorship_quota_model={'rounds':100,'total_confiscated_atoms':lost2,'censor_receives_atoms':c.accounts['b'].recycled,'remaining_pool_atoms':c.pool},
                exposure=exposure,caveat='Models only; real independence, detection, inclusion, market value and actual attacker costs are not proven.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output');a=p.parse_args();r=run();raw=json.dumps(r,indent=2,sort_keys=True)
    if a.output:Path(a.output).write_text(raw+'\n')
    print(raw)

if __name__=='__main__':main()
