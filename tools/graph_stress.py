#!/usr/bin/env python3
"""Synthetic 100-identity graph stress with actual v0.8 admission signatures."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src')); sys.path.insert(0,str(ROOT/'research/v07'))
from graph_admission import graph,paths,ROOTS,TARGET
from omunta_legacy.codec import H,pub,sign,Ed25519PrivateKey,Reject
from omunta_legacy.graph import admission,edge

def run():
    keys=[Ed25519PrivateKey.generate() for _ in range(100)]; pubs=[pub(k) for k in keys]; roots=[pubs[i] for i in ROOTS]; cand=pubs[TARGET]; chain=H('graph-test-chain'); results=[]; signed_checks=0
    for g in [0,1,2,3,5,10,20,50]:
        admitted=bounded=0; mx=0
        for seed in range(50):
            P=paths(graph(g,seed),ROOTS,TARGET); n=len(P); assert n<=min(7,2+g); mx=max(mx,n); bounded+=1
            # The max-flow result ignores length; actual v0.8 verifier checks <=12 keys.
            P=[p for p in P if len(p)<=12]; obj=H([g,seed]); proof=[]
            for path in P:
                ks=[pubs[i] for i in path]; proof.append({'keys':ks,'sigs':[sign(keys[u],edge(chain,obj,0,cand,pubs[u],pubs[v])) for u,v in zip(path,path[1:])]})
            try: admission(chain,obj,0,cand,roots,proof); ok=True
            except Reject: ok=False
            assert ok==(len(P)>=5); signed_checks+=1; admitted+=int(ok)
        results.append({'attack_edges':g,'graphs':bounded,'signed_bad_candidate_admissions':admitted,'max_disjoint_paths':mx})
    return {'graphs':400,'identities_per_graph':100,'adversarial_identities':90,'bad_roots':2,'signed_current_admission_checks':signed_checks,'results':results,'note':'Synthetic directed trust grants, not observed network independence. Max-flow upper bound ignores length; admission uses signed paths <=12 nodes. A path proof does not establish independent operators or replace old quorum.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); s=json.dumps(run(),indent=2)+'\n'
    if a.output: a.output.write_text(s)
    print(s,end='')
