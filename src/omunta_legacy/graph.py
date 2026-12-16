"""Candidate-specific signed, vertex-disjoint admission paths. Not identity proof."""
from .codec import *
N,Q,F=7,5,2

def edge(chain,source,slot,candidate,u,v): return msg('tap-edge',chain,source,slot,candidate,u,v)
def admission(chain,source,slot,candidate,roots,proof):
    require(integer(slot,0,6) and hexstr(candidate,32) and candidate not in roots,'candidate')
    require(type(proof) is list and Q<=len(proof)<=N,'path count')
    used=set()
    for p in proof:
        require(fields(p,'keys sigs'),'path fields'); ks=p['keys']; ss=p['sigs']
        require(type(ks) is list and 2<=len(ks)<=12 and all(hexstr(x,32) for x in ks),'path keys')
        require(type(ss) is list and len(ss)==len(ks)-1 and ks[0] in roots and ks[-1]==candidate,'path endpoints')
        require(len(set(ks))==len(ks) and not set(ks[1:-1])&set(roots) and not set(ks[:-1])&used,'paths not disjoint')
        for u,v,s in zip(ks,ks[1:],ss): require(verify(u,edge(chain,source,slot,candidate,u,v),s),'bad path signature')
        used.update(ks[:-1])
