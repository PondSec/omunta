"""Optional PQ TAP admission gate. Graph edges are trust attestations, NOT observed P2P links.
Proofs are supplied to operators out of band and bound to the exact handoff digest.
They are not part of compact ledger validity; final QC certifies the old roster's decision.
"""
from .codec import fields, require, Reject
from . import pq
from .v11_ledger import dm,value,quorum
MAX_PATH=8

def edge_msg(pin,obj,rotation,candidate,u,v): return dm('tap-edge',pin,obj,rotation,candidate,u,v)

def check_paths(pin,obj,rotation,candidate,roots,paths):
    require(pq.valid_public(candidate) and candidate not in roots,'new candidate required')
    require(type(paths) is list and quorum(len(roots))<=len(paths)<=len(roots),'insufficient disjoint paths'); used=set()
    for path in paths:
        require(fields(path,'keys sigs'),'path fields'); ks=path['keys']; ss=path['sigs']
        require(type(ks) is list and 2<=len(ks)<=MAX_PATH and all(pq.valid_public(k) for k in ks) and ks[0] in roots and ks[-1]==candidate,'path endpoints')
        require(len(set(ks))==len(ks) and not set(ks[1:-1])&set(roots) and not set(ks[:-1])&used,'paths not vertex disjoint')
        require(type(ss) is list and len(ss)==len(ks)-1,'path signatures')
        for u,v,s in zip(ks,ks[1:],ss): require(pq.verify(u,edge_msg(pin,obj,rotation,candidate,u,v),s),'invalid path signature')
        used.update(ks[:-1])
    return True

class TAPPolicy:
    def __init__(self,pin): self.pin=pin; self.proofs={}
    def register(self,state,core,proofs):
        require(core['kind']=='rotate' and core['chain']==self.pin and core['input']==state['id'],'rotation scope'); roots=state['config']['roster']; new=set(core['next']['roster'])-set(roots); rot=value(core)
        require(type(proofs) is dict and set(proofs)==new,'all new keys need a proof')
        for candidate in sorted(new): check_paths(self.pin,state['id'],rot,candidate,roots,proofs[candidate])
        self.proofs[rot]=proofs
    def __call__(self,state,core):
        try:
            rot=value(core); roots=state['config']['roster']; new=set(core['next']['roster'])-set(roots); proofs=self.proofs.get(rot)
            if proofs is None or set(proofs)!=new: return False
            return all(check_paths(self.pin,state['id'],rot,p,roots,proofs[p]) for p in new)
        except (ValueError,TypeError,KeyError): return False
