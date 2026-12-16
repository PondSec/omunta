#!/usr/bin/env python3
"""Conditional cut-bound admission proof. No proof of independent real operators.
Edges are directed, explicit, candidate/epoch-scoped delegation attestations,
not discovered P2P connections. Roots come from authenticated current roster.
"""
import argparse, itertools, json, random
from pathlib import Path
import networkx as nx
from experiment import H, pub, sign, verify, key

Q=5; ROOTS=[0,1,2,3,4,10,11]; TARGET=99; HONEST=set(range(10)); BAD=set(range(10,100))

def paths(G,roots,target):
    # Vertex capacity 1 everywhere except candidate. Do not enter other roots:
    # a path must use one distinct root's trust budget, not launder another's.
    D=nx.DiGraph(); source='source'; sink=(target,'in')
    for v in G:
        if v!=target: D.add_edge((v,'in'),(v,'out'),capacity=1)
    for u,v in G.edges:
        if u!=target and v not in roots: D.add_edge((u,'out'),(v,'in'),capacity=1)
    for r in roots: D.add_edge(source,(r,'in'),capacity=1)
    count,flow=nx.maximum_flow(D,source,sink)
    result=[]
    for r in roots:
        if flow[source].get((r,'in'),0)==0: continue
        x=(r,'in'); path=[r]
        while x!=sink:
            y=next(v for v,f in flow[x].items() if f>0)
            flow[x][y]-=1
            x=y
            if x[1]=='in': path.append(x[0])
        result.append(path)
    assert len(result)==count
    return result

def edge_message(chain,epoch,slot,candidate,u,v): return ['OMUNTA/v07/path-endorsement',chain,epoch,slot,candidate,u,v]
def signed_proof(P,keys,chain,epoch,slot,target):
    cand=pub(keys[target]); result=[]
    for path in P:
        ps=[pub(keys[i]) for i in path]
        result.append({'keys':ps,'edges':[sign(keys[u],edge_message(chain,epoch,slot,cand,pub(keys[u]),pub(keys[v]))) for u,v in zip(path,path[1:])]})
    return result

def verify_proof(proof,roots,chain,epoch,slot,candidate):
    if len(roots)!=7 or len(set(roots))!=7 or candidate in roots or type(proof) is not list or not Q<=len(proof)<=7: return False
    used=set()
    try:
        for p in proof:
            ks=p['keys']; es=p['edges']
            if not 2<=len(ks)<=12 or len(es)!=len(ks)-1 or ks[0] not in roots or ks[-1]!=candidate: return False
            if len(set(ks))!=len(ks) or set(ks[1:-1])&set(roots) or set(ks[:-1])&used: return False
            used.update(ks[:-1])
            if not all(verify(u,edge_message(chain,epoch,slot,candidate,u,v),s) for u,v,s in zip(ks,ks[1:],es)): return False
        return True
    except (ValueError,TypeError,KeyError): return False

def graph(g,seed):
    r=random.Random(seed); G=nx.DiGraph(); G.add_nodes_from(range(100))
    # Each region can be richly connected without changing the boundary count.
    for region in [sorted(HONEST),sorted(BAD)]:
        for a,b in zip(region,region[1:]+region[:1]): G.add_edge(a,b); G.add_edge(b,a)
        for a in region:
            for b in r.sample(region,min(5,len(region))):
                if a!=b: G.add_edge(a,b)
    for u,v in r.sample(list(itertools.product(sorted(HONEST),sorted(BAD))),g): G.add_edge(u,v)
    return G

def run():
    counts=[]; trial=0
    for g in [0,1,2,3,5,10,20,50]:
        admitted=0; mx=0
        for seed in range(50):
            P=paths(graph(g,seed),ROOTS,TARGET); n=len(P); trial+=1
            assert n<=min(7,2+g), (g,seed,n)
            admitted+=n>=Q; mx=max(mx,n)
        counts.append({'honest_to_bad_edges':g,'graphs':50,'bad_candidate_admitted':admitted,'max_disjoint_paths':mx})
    # Worst case for boundary: direct edges from distinct honest and bad roots.
    G=nx.DiGraph(); G.add_nodes_from(range(100)); G.add_edges_from((r,TARGET) for r in [0,1,10,11]); P=paths(G,ROOTS,TARGET)
    assert len(P)==4
    G.add_edge(2,TARGET); P=paths(G,ROOTS,TARGET); assert len(P)==5
    keys=[key() for _ in range(100)]; roots=[pub(keys[i]) for i in ROOTS]; chain=H('test genesis'); cand=pub(keys[TARGET]); e=1; slot=0
    proof=signed_proof(P,keys,chain,e,slot,TARGET)
    tests={'two_boundary_edges_plus_two_bad_roots_cannot_admit':True,'three_boundary_edges_plus_two_bad_roots_can_admit_counterexample':True,'signed_five_disjoint_paths_verify':verify_proof(proof,roots,chain,e,slot,cand),'proof_cannot_replay_in_new_epoch':not verify_proof(proof,roots,chain,e+1,slot,cand),'proof_cannot_replay_for_different_slot':not verify_proof(proof,roots,chain,e,slot+1,cand),'duplicate_path_rejected':not verify_proof(proof[:4]+[proof[0]],roots,chain,e,slot,cand)}
    tampered=[dict(p,edges=list(p['edges'])) for p in proof]; tampered[0]['edges'][0]='00'*64
    tests['forged_trust_edge_rejected']=not verify_proof(tampered,roots,chain,e,slot,cand)
    # 5 roots supporting one broker is still only one path to candidate.
    G=nx.DiGraph(); G.add_nodes_from(range(100)); G.add_edges_from((r,20) for r in ROOTS); G.add_edge(20,TARGET)
    assert len(paths(G,ROOTS,TARGET))==1; tests['shared_broker_counts_as_one_not_seven']=True
    assert all(tests.values())
    return {'model':__doc__,'graphs':trial,'results':counts,'tests':tests,'limitations':['Requires authenticated roots and real independently granted edges. A compromised honest operator can generate new malicious edges.','The synthetic graph data is not a measured network; graph topology alone does not determine independence.','The bound is per admission snapshot, not an eternal limit. The worst-case failure at 3 crossing edges is reproducible.','This is a filtering layer; old 5-of-7 admission and certified handoff must also be enforced.','Proofs do not establish that keys along separate paths are controlled by different people.']}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=Path(__file__).with_name('graph_results.json'));a=ap.parse_args(); r=run();a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
