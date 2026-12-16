"""Deterministic independent accounting oracle and nominal deterrence scenarios."""
import argparse
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import random
from omunta_legacy import poea as P, policy


def oracle(keys,period,history):
    # Rebuild from immutable earnings tranches; deliberately no Book state updates.
    earnings={k:0 for k in keys}; free={k:0 for k in keys}; lost={k:0 for k in keys}; blocked=set(); holds=[]
    for t,(receipts,convictions) in enumerate(history):
        blocked.update(convictions)
        live=[]
        for at,k,amount in holds:
            if k in convictions: lost[k]+=amount
            elif at<=t: free[k]+=amount
            else: live.append((at,k,amount))
        holds=live
        total=policy.reward(t); q,r=divmod(total,len(keys))
        for i,k in enumerate(keys):
            if k not in receipts or k in blocked: continue
            amount=q+int((i-t)%len(keys)<r)
            prior=earnings[k]; earnings[k]+=amount
            w=(earnings[k]*46)//100-(prior*46)//100
            free[k]+=amount-w
            if w:holds.append((t+period,k,w))
    return earnings,free,lost,{k:sum(a for _,j,a in holds if k==j) for k in keys},blocked


def check(keys,period,history):
    b=P.Book(keys,period)
    for active,convictions in history:
        for k in convictions:b.slash(k)
        b.mint(set(active))
    earned,free,lost,locked,blocked=oracle(keys,period,history)
    assert (b.earned,b.available,b.penalty,b.locked,b.banned)==(earned,free,lost,locked,blocked)
    b.invariant()


def run():
    cases=0; transitions=0; keys=tuple('abcd')
    for period in (1,2,3,5):
        for key in keys:
            for actions in product(range(3),repeat=5):
                history=[]; banned=False
                for a in actions:
                    conv={key} if a==2 and not banned else set(); banned=banned or bool(conv)
                    active=set(keys)-{key}
                    if a==1 and not banned:active.add(key)
                    history.append((active,conv))
                check(keys,period,history); cases+=1;transitions+=len(history)
    rng=random.Random(1717); random_cases=500; random_steps=0
    for _ in range(random_cases):
        keys=tuple(f'{i:03d}' for i in range(rng.randint(4,31))); period=rng.randint(1,25); banned=set(); history=[]
        for _ in range(rng.randint(20,100)):
            active=set(keys)-banned; conv={k for k in active if rng.random()<.008}; banned|=conv
            history.append(({k for k in active-conv if rng.random()<.8},conv))
        check(keys,period,history);random_steps+=len(history)
    examples=[]
    # Economic exposure if EVERY seat earns its equal average share; not attack costs.
    for halvings in (0,1,2,4):
        for n in (31,217,976,3100):
            threshold=2*(2*n//3+1)-n
            for days in (1,7,30,180):
                rounds=days*86400//policy.ROUND_SECONDS
                pool=Fraction(policy.reward(halvings*policy.HALVING)*rounds*46,100*policy.ATOMS)
                intersection=pool*threshold/n
                examples.append({'halvings':halvings,'seats':n,'days':days,'flat_intersection':threshold,
                                 'nominal_global_reserve_omt':str(pool),'nominal_intersection_reserve_omt':str(intersection),
                                 'nominal_intersection_decimal':round(float(intersection),8),
                                 'owner_loss_if_included_and_convicted_omt':round(float(intersection),8),
                                 'guaranteed_attacker_loss_omt':0})
    return {'exhaustive_histories':cases,'exhaustive_transitions':transitions,'random_histories':random_cases,
            'random_transitions':random_steps,'economic_scenarios':examples,'lock_rounds':P.LOCK_ROUNDS,
            'caveat':'Equal average share; assumes full participation, constant emission tier, no prior burns and valid evidence included before release. Not actual attack costs, no market value estimate.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output');args=ap.parse_args();result=run()
    raw=json.dumps(result,indent=2,sort_keys=True)
    if args.output:Path(args.output).write_text(raw+'\n')
    print(json.dumps({k:v if k!='economic_scenarios' else len(v) for k,v in result.items()},indent=2))

if __name__=='__main__':main()
