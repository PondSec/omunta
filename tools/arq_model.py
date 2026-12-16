#!/usr/bin/env python3
"""Independent exhaustive signer-mask oracle and seeded ARQ stress tests.
Counts are model checks, not real independent nodes or empirical attack rates.
"""
import argparse
import itertools
import json
import random
from collections import Counter
from pathlib import Path
from omunta_legacy import regional_quorum as A


def mask_oracle(sizes, qs, R):
    n=sum(sizes); allmask=(1<<n)-1
    rm=[]; start=0
    for k in sizes:
        rm.append(((1<<k)-1)<<start); start+=k
    valid=[sum((m&g).bit_count()>=q for g,q in zip(rm,qs))>=R for m in range(1<<n)]
    minimal=[m for m in range(1<<n) if valid[m] and not any(valid[m^(1<<j)] for j in range(n) if m>>j&1)]
    conflict=[False]*(1<<n)
    for i,x in enumerate(minimal):
        for y in minimal[i:]: conflict[x&y]=True
    # Independent superset closure: F permits a conflict iff it contains some
    # actual intersection. Availability is direct verification of complement.
    for j in range(n):
        for m in range(1<<n):
            if m>>j&1: conflict[m]=conflict[m] or conflict[m^(1<<j)]
    for bad in range(1<<n):
        counts=[(bad&g).bit_count() for g in rm]
        got=A.audit_counts(sizes,qs,R,counts)
        assert got['conflict_possible']==conflict[bad]
        assert got['certificate_capacity']==valid[allmask^bad]
    return 1<<n, len(minimal),len(minimal)*(len(minimal)+1)//2


def direct_valid(ss,sizes,qs,R):
    assert all(0<=i<len(sizes) and 0<=j<sizes[i] for i,j in ss)
    count=Counter(i for i,j in ss)
    return sum(count[i]>=q for i,q in enumerate(qs))>=R


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output'); parser.add_argument('--seed',type=int,default=151515)
    args=parser.parse_args(); rng=random.Random(args.seed)
    shapes=masks=minquorums=pairs=0
    # Enumerate all ordered small shapes (including unequal local thresholds)
    # within this explicitly bounded universe, not only canonical 3f+1 groups.
    for m in range(1,5):
        for sizes in itertools.product(range(1,4),repeat=m):
            if sum(sizes)>10: continue
            for qs in itertools.product(*(range(n//2+1,n+1) for n in sizes)):
                for R in range(m//2+1,m+1):
                    a,b,c=mask_oracle(sizes,qs,R)
                    shapes+=1; masks+=a; minquorums+=b; pairs+=c
    assert masks>10000
    N=50000; witnesses=0; within=0; safe=0; capacity=0
    for i in range(N):
        m=rng.randrange(1,32); sizes=[rng.randrange(1,122) for _ in range(m)]
        fs=[rng.randrange((n-1)//3+1) for n in sizes]; F=rng.randrange((m-1)//3+1)
        p=A.threshold_plan(sizes,fs,F); qs=p['local_thresholds']; R=p['regional_threshold']
        if i%2:
            bad=[rng.randrange(f+1) for f in fs]; off=[rng.randrange(f-b+1) for f,b in zip(fs,bad)]
            for j in rng.sample(range(m),F):
                bad[j]=rng.randrange(sizes[j]+1); off[j]=rng.randrange(sizes[j]-bad[j]+1)
        else:
            bad=[rng.randrange(n+1) for n in sizes]; off=[rng.randrange(n-b+1) for n,b in zip(sizes,bad)]
        a=A.audit_counts(sizes,qs,R,bad,off); safe+=not a['conflict_possible']; capacity+=a['certificate_capacity']
        if sum(b+o>f for b,o,f in zip(bad,off,fs))<=F:
            within+=1; assert not a['conflict_possible'] and a['certificate_capacity']
            assert sum(bad)+sum(off)<=p['max_faulty_keys_in_envelope']
        if i<10000 and a['conflict_possible']:
            x,y=A.certificate_witness(sizes,qs,R,bad)
            assert direct_valid(x,sizes,qs,R) and direct_valid(y,sizes,qs,R)
            assert all(j<bad[k] for k,j in x&y); witnesses+=1
    C=30000; cut_holds=0
    for _ in range(C):
        m=rng.randrange(1,12); fs=[rng.randrange(1,11) for _ in range(m)]; sizes=[3*f+1 for f in fs]
        F=rng.randrange((m-1)//3+1); ks=[rng.randrange(1,6) for _ in sizes]
        bad=[rng.randrange(n+1) for n in sizes]
        B=sum(b*k for b,k in zip(bad,ks)); p=A.threshold_plan(sizes,fs,F)
        a=A.cut_budget(p,ks,0,B)
        actual=sum(b>f for b,f in zip(bad,fs))
        assert actual<=a['max_over_budget_regions']
        if a['conditional_envelope_holds']:
            cut_holds+=1
            audit=A.audit_counts(sizes,p['local_thresholds'],p['regional_threshold'],bad)
            assert not audit['conflict_possible'] and audit['certificate_capacity']
    examples=[]
    for label,sizes,bad in [
        ('90/100 concentrated in one region',[90,4,3,3],[90,0,0,0]),
        ('90/100 spread over four regions',[90,4,3,3],[80,4,3,3]),
        ('112/217 within two-level envelope',[31]*7,[31,31,10,10,10,10,10]),
        ('33/217 concentrated across three vulnerable regions',[31]*7,[11,11,11,0,0,0,0]),
    ]:
        p=A.threshold_plan(sizes,[(n-1)//3 for n in sizes],(len(sizes)-1)//3)
        examples.append({'name':label,'plan':p,'audit':A.audit_counts(sizes,p['local_thresholds'],p['regional_threshold'],bad)})
    result={'seed':args.seed,'exhaustive_shapes':shapes,'exhaustive_fault_masks':masks,
            'minimal_quorums_enumerated':minquorums,'minimal_quorum_pairs':pairs,
            'random_fault_configurations':N,'within_envelope_configurations':within,
            'safe_configurations':safe,'available_configurations':capacity,
            'explicit_conflict_witnesses':witnesses,'cut_budget_cases':C,'cut_within_envelope':cut_holds,
            'examples':examples,'operator_independence_proven':False,'admission_authorized':False}
    data=json.dumps(result,indent=2,sort_keys=True)+'\n'
    if args.output: Path(args.output).write_text(data)
    print(data)


if __name__=='__main__': main()
