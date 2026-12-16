#!/usr/bin/env python3
"""Finite/sampled models, not verification of the full implementation.
All random experiments deterministic. Explicit counterexamples are expected.
"""
import argparse, itertools, json, math, random, time
from pathlib import Path
from omunta_legacy.policy import INITIAL, HALVING, reward, cap, ROUND_SECONDS, ATOMS
from omunta_legacy.v11_ledger import quorum, fault_budget, allocation, fee_allocation

def masks(n,k): return [sum(1<<i for i in s) for s in itertools.combinations(range(n),k)]
def fixed_bad_exhaustive():
    result=[]
    for n in (4,7,10,13):
        f=fault_budget(n); q=quorum(n); qs=masks(n,q); bad=(1<<f)-1
        pairs=0; min_i=n; min_h=n; view_intersections=0
        for a in qs:
            h=a&~bad
            for b in qs:
                i=(a&b).bit_count(); ih=(a&b&~bad).bit_count()
                assert ih>=1 and i>=f+1
                # If A was committed, its honest committers have persisted a
                # prepared QC. Every later new-view quorum intersects them.
                assert b&h
                min_i=min(min_i,i); min_h=min(min_h,ih); pairs+=1; view_intersections+=1
        # With f+1 faulty identities, two conflicting same-view QCs are possible.
        extra=(1<<(f+1))-1; rest=[i for i in range(f+1,n)]
        x=extra|sum(1<<i for i in rest[:f]); y=extra|sum(1<<i for i in rest[f:])
        assert x.bit_count()==y.bit_count()==q and x&y==extra
        result.append(dict(n=n,f=f,q=q,ordered_quorum_pairs=pairs,min_intersection=min_i,min_honest_intersection=min_h,new_view_intersections=view_intersections,attack_at_f_plus_one=True))
    return result

def randomized_large(rng,trials):
    result=[]
    for n in (16,31,61,100,301):
        f=(n-1)//3; q=2*f+1; assert n==3*f+1
        least=n
        for _ in range(trials):
            a=set(rng.sample(range(n),q)); b=set(rng.sample(range(n),q)); bad=set(rng.sample(range(n),f))
            k=len((a&b)-bad); assert k>=1; least=min(least,k)
        result.append(dict(n=n,f=f,q=q,trials=trials,min_observed_honest_intersection=least,exact_minimum=1))
    return result

def topology_model(rng,trials):
    # Model actual disjoint-path bound with explicit node capacities. A
    # dishonest region cannot produce more disjoint paths than corrupt roots
    # + directed honest->dishonest cut edges. Identities inside region arbitrary.
    import networkx as nx
    cases=[]
    for n,roots_n,b in [(100,7,2),(1000,31,10)]:
        honest_n=n//10; honest=list(range(honest_n)); dishonest=list(range(honest_n,n)); roots=honest[:roots_n-b]+dishonest[:b]; q=quorum(roots_n)
        for g in sorted(set([0,1,max(0,q-b-1),q-b,q-b+1,2*(q-b)])):
            admitted=0; largest=0
            for _ in range(trials):
                # Restrict internal edges to sparse graphs; add arbitrary edges
                # inside the attack region. Capacities implement vertex disjointness.
                h=nx.DiGraph(); h.add_nodes_from(range(n));
                for region in [honest,dishonest]:
                    for i,u in enumerate(region):
                        h.add_edge(u,region[(i+1)%len(region)]); h.add_edge(region[(i+1)%len(region)],u)
                    for _ in range(len(region)*2):
                        u,v=rng.sample(region,2); h.add_edge(u,v)
                cuts=set()
                while len(cuts)<g: cuts.add((rng.choice(honest),rng.choice(dishonest)))
                h.add_edges_from(cuts); target=rng.choice(dishonest[b:]); net=nx.DiGraph()
                net.add_node('src'); net.add_node('sink')
                for u in h:
                    net.add_edge((u,0),(u,1),capacity=roots_n if u==target else 1)
                for u,v in h.edges: net.add_edge((u,1),(v,0),capacity=1)
                for u in roots: net.add_edge('src',(u,0),capacity=1)
                net.add_edge((target,1),'sink',capacity=roots_n)
                paths=nx.maximum_flow_value(net,'src','sink'); assert paths<=b+g; largest=max(largest,paths); admitted+=int(paths>=q)
            if b+g<q: assert admitted==0
            cases.append(dict(total=n,bad=n-honest_n,roster=roots_n,bad_roots=b,cut_edges=g,quorum=q,graphs=trials,accepted=admitted,max_paths=largest))
    return cases

def money_model():
    checks=0; rng=random.Random(741)
    for n in range(4,62,3):
        for e in [0,*[x for h in range(1,32) for x in (h*HALVING-1,h*HALVING,h*HALVING+1)],*[rng.randrange(32*HALVING) for _ in range(500)]]:
            a=allocation(e,n); assert sum(a)==reward(e) and min(a)>=0 and max(a)-min(a)<=1; checks+=1
            fee=rng.randrange(1<<30)*n; assert sum(fee_allocation(fee,n))==fee; checks+=1
    return {'checks':checks,'max_atoms':cap(),'positive_rounds':HALVING*INITIAL.bit_length(),'per_day_rounds':86400//ROUND_SECONDS,
      'initial_seat_daily_atoms':{str(n):INITIAL*(86400//ROUND_SECONDS)/n for n in (7,31,61)},
      'warning':'Fixed-seat stipend pays an offline seat until replacement. Signing receipts do not prove timely work. No Sybil payouts.'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output'); ap.add_argument('--samples',type=int,default=20000); ap.add_argument('--graphs',type=int,default=10); args=ap.parse_args(); rng=random.Random(20261215); t=time.monotonic()
    r={'scope':'Finite quorum arithmetic, independent abstract topology and monetary models. NOT a complete BFT proof.','exhaustive':fixed_bad_exhaustive(),'sampled':randomized_large(rng,args.samples),'topology':topology_model(rng,args.graphs),'money':money_model(),'counterexamples':['f+1 Byzantine identities can cover the entire minimum quorum intersection','10 honest identities in 100 cannot support a 31-seat committee needing 21 honest identities','copyable historical quorum keys can forge an alternative history for an unanchored new client','fixed authorized seat payouts can be collected while offline'],'elapsed_seconds':round(time.monotonic()-t,3)}
    text=json.dumps(r,indent=2); print(text)
    if args.output: Path(args.output).write_text(text+'\n')
if __name__=='__main__': main()
