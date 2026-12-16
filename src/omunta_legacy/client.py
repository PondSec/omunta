"""Untrusted lab coordinator: collects signatures, never grants validity.
All proofs independently checked locally. A real network needs autonomous pacemaker/gossip.
"""
import secrets, time
from .codec import *
from .ledger import *
from .policy import allocation
from .witness import change_msg

def nonce(): return secrets.token_hex(32)

def build_genesis(peers,payouts,**policy):
    policy.setdefault('start_unix',int(time.time()))
    base=base_genesis([p.public for p in peers],payouts,nonce(),**policy)
    root=genesis_root(base)
    g={'base':base,'seals':[p.enroll(H(base),root) for p in peers]}; validate_genesis(g,H(g)); return g

def make_core(g,state,kind,outputs=None,replacement=None):
    if kind=='mint':
        b=g['base']; a=allocation(state['epoch'],b['initial_reward'],b['halving'])
        outputs=[{'owner':w,'units':v} for w,v in zip(state['payouts'],a) if v]
    if kind=='mint_handoff': outputs=[]
    if kind=='handoff': outputs=[{'owner':state['owner'],'units':state['units']}]
    return {'chain':H(g),'input':state['id'],'kind':kind,'nonce':nonce(),'outputs':outputs,'replacement':replacement}

def make_body(g,state,core,peers,owner=None):
    by_pub={p.public:p for p in peers}
    bundles=[]
    for child in children(core,state,g):
        entries=[]
        for k in child['roster']:
            try:
                e=by_pub[k].enroll(H(g),child['id'])
                require(fields(e,'key sig pop') and hexstr(e['key'],32) and verify(k,enroll_msg(H(g),child['id'],e['key']),e['sig']) and verify(e['key'],enroll_pop(H(g),child['id'],e['key']),e['pop']),'invalid enrollment reply')
                entries.append(e)
            except (KeyError,TypeError,ValueError,OSError,TimeoutError): entries.append(None)
        bundle_ok(entries,child['roster'],H(g),child['id']); bundles.append(entries)
    return {'core':core,'owner_sig':sign(owner,msg('owner-spend',H(core))) if owner is not None else None,'bundles':bundles}

def collect(peers,method,*args,state,message,keys):
    """Never let an invalid/mislabeled Byzantine reply poison an honest quorum."""
    sigs={}; failures=[]
    for p in peers:
        try:
            require(p.public in state['roster'],'non-witness peer')
            slot=str(state['roster'].index(p.public))
            v=getattr(p,method)(*args)
            require(fields(v,'slot sig') and v['slot']==slot and verify(keys[int(slot)],message,v['sig']),'invalid witness reply')
            sigs[slot]=v['sig']
        except (ValueError,OSError,TimeoutError,KeyError,TypeError,AttributeError) as e: failures.append(str(e))
    return sigs,failures

def qc(phase,view,value,sigs): return {'phase':phase,'view':view,'value':value,'sigs':sigs}

def finalize(g,records,body,peers,view=0,changes=None,max_epoch=0):
    chain=H(g); l=Ledger(g,chain,records); s,_=l.inspect(body); v=decision(body); changes={} if changes is None else changes
    a,fail=collect(peers,'prepare',g,chain,records,body,view,changes,max_epoch,state=s,message=vote_msg(chain,s['id'],'prepare',view,v),keys=s['roster']); pc=qc('prepare',view,v,a)
    require(qc_ok(pc,s,chain,'prepare',v),f'no prepare QC: {len(a)}; {fail[:2]}')
    a,fail=collect(peers,'commit',g,chain,records,body,pc,max_epoch,state=s,message=vote_msg(chain,s['id'],'commit',view,v),keys=s['roster']); cc=qc('commit',view,v,a)
    require(qc_ok(cc,s,chain,'commit',v),f'no commit QC: {len(a)}; {fail[:2]}')
    return complete(g,records,body,cc,peers,max_epoch)

def complete(g,records,body,commit,peers,max_epoch=0):
    chain=H(g); l=Ledger(g,chain,records); s,_=l.inspect(body); v=decision(body)
    require(qc_ok(commit,s,chain,'commit',v),'invalid recovery commit')
    a,fail=collect(peers,'seal',g,chain,records,body,commit,max_epoch,state=s,message=seal_msg(chain,s['id'],v),keys=s['seals']); r={'body':body,'receipt':{'commit':commit,'seals':a}}
    require(receipt_ok(r['receipt'],s,chain,v),f'no seal QC: {len(a)}; {fail[:2]}'); l.apply(r); return r

def recover(g,records,body,peers,max_epoch=0):
    # Recovery needs the original body (data availability), not just its hash.
    chain=H(g); s,_=Ledger(g,chain,records).inspect(body); v=decision(body)
    for p in peers:
        try: evidence=p.recover(g,chain,records,s['id'])
        except (ValueError,OSError,TimeoutError): continue
        if type(evidence) is dict and qc_ok(evidence.get('commit'),s,chain,'commit',v):
            return complete(g,records,body,evidence['commit'],peers,max_epoch)
    raise Reject('no matching durable commit proof')

def change_view(g,records,obj,view,peers):
    result={}; chain=H(g); s=Ledger(g,chain,records).unspent[obj]
    for p in peers:
        try:
            require(p.public in s['roster'],'non-witness peer'); i=str(s['roster'].index(p.public))
            r=p.change(g,chain,records,obj,view); require(fields(r,'slot prepared sig') and r['slot']==i and verify(p.public,change_msg(chain,obj,view,r['prepared']),r['sig']),'invalid view change reply')
            require(r['prepared'] is None or (qc_ok(r['prepared'],s,chain,'prepare') and r['prepared']['view']<view),'invalid prepared proof')
            result[i]={'prepared':r['prepared'],'sig':r['sig']}
        except (ValueError,OSError,TimeoutError,KeyError,TypeError,AttributeError): pass
    return result

def fresh(g,records,obj,peers):
    chain=H(g); s=Ledger(g,chain,records).unspent[obj]; n=nonce(); a,_=collect(peers,'status',g,chain,records,obj,n,state=s,message=status_msg(chain,obj,n),keys=s['seals'])
    return {'state':'QUORUM_RESPONDED' if signatures_ok(a,s['seals'],status_msg(chain,obj,n)) else 'VERIFIED_PREFIX','nonce':n,'sigs':a}
