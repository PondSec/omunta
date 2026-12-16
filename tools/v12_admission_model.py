#!/usr/bin/env python3
"""Deterministic admission models: no claim of real-world independence."""
import argparse, itertools, json, math, random, time
from pathlib import Path
from omunta_legacy.v11_ledger import fault_budget, quorum, allocation
from omunta_legacy.v12_admission import COOLDOWN
from omunta_legacy.policy import reward


def threshold():
    out=[]; checks=0
    for n in range(4,62,3):
        f=fault_budget(n); q=quorum(n)
        for b in range(n+1):
            for k in range(n+1):
                # k is the count of distinct honest direct sponsors. Outsider
                # keys and internal graph edges cannot add to it.
                possible=b+k>=q and k<=n-b
                if b<=f and possible: assert k>=f+1
                checks+=1
        out.append({'seats':n,'fault_budget':f,'quorum':q,'honest_sponsors_needed_with_f_corrupt':f+1,'quorum_subsets':math.comb(n,q),'days_nominal_to_exceed_f_from_zero_if_all_admissions_are_bad':f+1,'censorship_blocking_seats':f+1})
    return {'checks':checks,'sizes':out}


def cut_model(rng):
    cases=[]
    for n in (7,31,61):
        b=fault_budget(n); need=quorum(n)-b
        for sybils in (90,1500,1000000):
            for edges in (0,1,need-1,need,need+1,2*need,100):
                accepted=0
                for _ in range(100):
                    # Sparse representation: all Sybil-to-Sybil edges irrelevant.
                    support={}
                    for j in range(edges):
                        target=rng.randrange(sybils); sponsor=rng.randrange(b,n)
                        support.setdefault(target,set()).add(sponsor)
                    hit=any(len(v)>=need for v in support.values()); accepted+=int(hit)
                    if edges<need: assert not hit
                targeted=edges>=need
                cases.append(dict(seats=n,corrupt_seats=b,sybil_candidates=sybils,honest_attestation_edges=edges,random_trials=100,random_admission_possible=accepted,targeted_admission_possible=targeted))
    return cases


def rate_model(rng,trials=50000):
    transitions=0
    for _ in range(trials):
        e=0; last=0; count=0
        for j in range(40):
            e+=rng.randrange(0,COOLDOWN*2)
            if e-last>=COOLDOWN and rng.choice((True,False)):
                count+=1; last=e
            assert count<=e//COOLDOWN; transitions+=1
    return {'trials':trials,'transitions':transitions,'rule':'one certified replacement per 288 finalized emissions; not wall-clock pacing'}


def maturity_model():
    checks=0
    for n in (4,7,10):
        f=fault_budget(n); q=quorum(n); allmask=(1<<n)-1
        # By permutation symmetry fix the sponsor subset to the first q seats.
        sponsors=(1<<q)-1
        for bad in range(1<<n):
            if bad.bit_count()>f: continue
            for mature in range(1<<n):
                if (mature&sponsors).bit_count()<f+1: continue
                assert (mature&sponsors&(~bad&allmask)).bit_count()>=1
                checks+=1
    return {'eligible_combinations':checks,'scope':'exhaustive bad/age masks for a fixed quorum by permutation symmetry, n=4,7,10; includes unreachable age sets'}


def money_model(rng):
    checks=0
    for n in range(4,62,3):
        for _ in range(1000):
            e=rng.randrange(0,14000000); assert sum(allocation(e,n))==reward(e); checks+=1
    return {'checks':checks,'scope':'reward allocation independent of number of relays/candidates'}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--output'); a=p.parse_args(); rng=random.Random(20261215); t=time.monotonic()
    r={'scope':'Finite admission arithmetic and synthetic trust-attestation models. Not a proof of BFT code or independence of human operators.','threshold':threshold(),'cut_model':cut_model(rng),'rate':rate_model(rng),'maturity':maturity_model(),'money':money_model(rng),'counterexamples':['A malicious or deceived authorizing quorum can admit an attacker; rate limits only slow admission.','Starting with f malicious seats, one malicious replacement of an honest seat can cross the BFT fault limit.','A blocking group of f+1 can censor admissions or stall consensus.','Copied historical quorum keys can forge an alternative registry history for an unanchored new client.','A backlog of due rounds may allow faster wall-clock rotations.'],'elapsed_seconds':round(time.monotonic()-t,3)}
    text=json.dumps(r,indent=2); print(text)
    if a.output: Path(a.output).write_text(text+'\n')
if __name__=='__main__': main()
