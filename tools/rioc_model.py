"""Deterministic RIOC experiments with symbolic nodes (not crypto or real WAN)."""
import argparse
import itertools as I
import json
import random
from pathlib import Path
from omunta_legacy import rioc as R
from omunta_legacy.codec import Reject

CTX=R.context('a1'*32,1,'b2'*32)

def symbolic(n,edges,candidates):
    ids=[f'{i:064x}' for i in range(n)]
    nodes=frozenset(ids); es=frozenset((ids[a],ids[b]) for a,b in edges)
    cs=frozenset(ids[i] for i in candidates)
    return ids,R.Snapshot(CTX,nodes,es,cs,R._snapshot_id(CTX,nodes,es,cs))


def oracle(roots,relays,targets,edges,k):
    """Independent exact enumeration of simple paths and simultaneous assignments."""
    adj={i:[] for i in roots+relays}
    for a,b in edges:
        if a in adj and b not in roots: adj[a].append(b)
    paths={c:[] for c in targets}
    def walk(v,used):
        for w in adj.get(v,[]):
            if w in used: continue
            if w in targets: paths[w].append(frozenset(used))
            elif w in relays: walk(w,used+[w])
    for r in roots: walk(r,[r])
    def choose(i,used):
        if i==len(targets): return True
        for rs in I.combinations(paths[targets[i]],k):
            union=set().union(*rs)
            if len(union)==sum(map(len,rs)) and not union&used and choose(i+1,used|union): return True
        return False
    return choose(0,set())


def random_oracle(rng,tests):
    result={'graphs':0,'feasible':0,'infeasible':0,'cut_regions_checked':0}
    for j in range(tests):
        k=1+(j%2); nr=4*k; roots=list(range(nr)); relays=list(range(nr,nr+2)); targets=list(range(nr+2,nr+6))
        density=(.15,.35,.55,.8)[(j//2)%4]
        edges=[(a,b) for a in roots+relays for b in relays+targets if a!=b and rng.random()<density]
        ids,s=symbolic(nr+6,edges,targets); p=R.policy(s,ids[:nr],4,k,bad_roots=0,attack_edges=k)
        roster=[ids[i] for i in targets]
        expected=oracle(roots,relays,targets,edges,k)
        try: cert=R.build(s,p,roster); found=True
        except Reject: found=False
        assert expected==found
        result['graphs']+=1; result['feasible' if found else 'infeasible']+=1
        if found:
            for _ in range(32):
                bad={x for x in ids if rng.getrandbits(1)}
                a=R.actual_cut(s,p,roster,bad,cert); assert a['malicious_seats']<=a['cut_bound']
                result['cut_regions_checked']+=1
    return result


def ninety_percent(rng,trials):
    # 10 honest keys = 4 roots, 4 candidates, 2 idle/relay identities.
    # 90 malicious = 4 possible gateways + 86 aliases. k=1 because k=3 would
    # require 12 roots for just four seats. All roots also support honest seats.
    # Construction is adversarially tight: g distinct ingress routes can each
    # be consumed once. Root/seat numbers are small, not a 31-seat proof.
    rows=[]
    for g in range(5):
        checks=0; observed=[]
        for _ in range(trials):
            roots=list(range(4)); rng.shuffle(roots)
            honest=list(range(4,8)); rng.shuffle(honest)
            aliases=list(range(14,100)); rng.shuffle(aliases)
            edges=list(zip(roots,honest))+[(roots[i],10+i) for i in range(g)]
            edges += [(10+i,a) for i in range(4) for a in aliases]
            ids,s=symbolic(100,edges,honest+aliases)
            p=R.policy(s,[ids[i] for i in roots],4,1,bad_roots=0,attack_edges=g)
            max_seats=0
            for a in range(5):
                roster=[ids[i] for i in honest[a:]+aliases[:a]]
                try: cert=R.build(s,p,roster); found=True
                except Reject: found=False
                assert found==(a<=g); checks+=1
                if found:
                    max_seats=a
                    cut=R.actual_cut(s,p,roster,set(ids[10:]),cert)
                    assert cut['cut_bound']==g and cut['malicious_seats']==a
            observed.append(max_seats)
        rows.append({'attack_edges':g,'graphs':trials,'roster_checks':checks,
                     'min_max_bad_seats':min(observed),'max_bad_seats':max(observed),
                     'individually_supported_aliases':86 if g else 0,
                     'four_seat_quorum_safe_under_bound':g<=1})
    return rows


def quorum_overlap():
    # independent exhaustive oracle for all pairs of 4-seat views among 7 keys
    views=list(I.combinations(range(7),4)); cases=0; pairs=0
    for a,b in I.product(views,repeat=2):
        q1=list(I.combinations(a,3)); q2=list(I.combinations(b,3))
        values=[len(set(x)&set(y)) for x,y in I.product(q1,q2)]
        cases+=len(values); pairs+=1
        assert min(values)==max(0,6-len(set(a)|set(b)))
    return {'view_pairs':pairs,'quorum_pairs':cases}


def growth_model():
    # algebra only; no graph allocation/network or compromise simulation
    cases=[]
    for n in (4,7,16,31,61):
        for k in (1,2,3,5):
            f=(n-1)//3
            cases.append({'seats':n,'paths_per_seat':k,'min_root_keys':n*k,
                          'max_b_plus_g_for_quorum_safety':k*(f+1)-1})
    return {'capacity_tradeoffs':cases,'sequential_counterexample':{
        'epochs':1000,'bad_seats_each_epoch':1,'distinct_historical_bad_seats_possible':1000,
        'claim':'snapshot capacity is not lifetime key security; old committees are not revoked by an audit'}}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output'); p.add_argument('--seed',type=int,default=133713); p.add_argument('--graphs',type=int,default=1000); p.add_argument('--trials',type=int,default=40); a=p.parse_args()
    rng=random.Random(a.seed)
    result={'seed':a.seed,'model_only':True,'random_oracle':random_oracle(rng,a.graphs),
            'ninety_percent':ninety_percent(rng,a.trials),'cross_view_oracle':quorum_overlap(),
            'growth':growth_model()}
    output=json.dumps(result,indent=2)+'\n'
    if a.output: Path(a.output).write_text(output)
    print(output,end='')

if __name__=='__main__': main()
