#!/usr/bin/env python3
"""Exhaustive bounded DSCE guard-register model; not a full protocol proof."""
import argparse, itertools, json
from pathlib import Path
N=7; Q=5; nodes=set(range(N))

def run():
    quorums=[set(q) for k in range(Q,N+1) for q in itertools.combinations(nodes,k)]
    intersections=0; states=0; safety_violations=0; freshness_violations=0; availability=0
    for faults_n in range(3):
        for faulty_tuple in itertools.combinations(nodes,faults_n):
            faulty=set(faulty_tuple); honest=sorted(nodes-faulty)
            for a,b in itertools.product(quorums,repeat=2):
                intersections+=1; assert (a&b)-faulty
            # Honest states: no lock, A, B. Faults can sign both and lie about state.
            for locks in itertools.product((0,1,2),repeat=len(honest)):
                states+=1
                a=faulty|{n for n,x in zip(honest,locks) if x==1}
                b=faulty|{n for n,x in zip(honest,locks) if x==2}
                unlocked=faulty|{n for n,x in zip(honest,locks) if x==0}
                safety_violations+=int(len(a)>=Q and len(b)>=Q)
                freshness_violations+=int(max(len(a),len(b))>=Q and len(unlocked)>=Q)
            # With unique proposal and honest available group, can reach threshold.
            availability+=1; assert len(honest)>=Q
    # Witness keys do not appear in safety proof; valid authorizations assumed adversarial.
    assert safety_violations==freshness_violations==0
    bad={2,3,4}; a=set(range(5)); b=set(range(2,7)); assert a&b==bad
    return {'n':N,'q':Q,'fault_budget_total_distinct_per_group_over_object_lifetime':2,'quorum_pairs_with_fault_sets':intersections,'guard_lock_assignments':states,'conflicting_quorum_states':safety_violations,'post_lock_unlocked_quorum_states':freshness_violations,'unique_proposal_availability_fault_sets':availability,'three_fault_counterexample':{'faults':sorted(bad),'quorum_A':sorted(a),'quorum_B':sorted(b)},'split_lock_counterexample':{'A':4,'B':3,'note':'No quorum; no automatic unlocking.'},'limitations':'Abstract static guard register, ideal signatures and durability; excludes actual storage, network, membership and liveness under equivocation.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); text=json.dumps(run(),indent=2)+'\n'
    if a.output: a.output.write_text(text)
    print(text,end='')
