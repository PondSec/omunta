"""Single-input asset DAG + serial mint object. Self-contained bounded history proofs.
All child seal keys are bound by the parent's sealed transition. Fixed 7 slots,
one-slot TAP-authorized coin/mint handoff. No merge or fees in this alpha.
"""
from .codec import *
from .policy import INITIAL,HALVING,ROUND_SECONDS,reward,allocation,cap
from .graph import admission,N,Q,F
MAX_RECORDS=256
MAX_OUTPUTS=8

def roster_ok(r): return type(r) is list and len(r)==N and all(hexstr(x,32) for x in r) and len(set(r))==N

def enroll_msg(scope,obj,pk): return msg('enroll-seal',scope,obj,pk)
def enroll_pop(scope,obj,pk): return msg('enroll-pop',scope,obj,pk)
def bundle_ok(bundle,roster,scope,obj):
    require(type(bundle) is list and len(bundle)==N,'seven positional seal entries required')
    pks=[]
    for p,identity in zip(bundle,roster):
        if p is None: pks.append(None); continue
        require(fields(p,'key sig pop') and hexstr(p['key'],32) and verify(identity,enroll_msg(scope,obj,p['key']),p['sig']) and verify(p['key'],enroll_pop(scope,obj,p['key']),p['pop']),'invalid seal commitment')
        pks.append(p['key'])
    present=[p for p in pks if p is not None]
    require(Q<=len(present)<=N and len(set(present))==len(present) and not set(present)&set(roster),'insufficient or duplicate seal keys'); return pks

def base_genesis(roster,payouts,nonce,initial=INITIAL,halving=HALVING,round_seconds=ROUND_SECONDS,start_unix=0):
    return {'version':DOMAIN,'network':'research-only','nonce':nonce,'roster':roster,'payouts':payouts,'initial_units':0,'initial_reward':initial,'halving':halving,'round_seconds':round_seconds,'start_unix':start_unix}
def genesis_root(base): return H(msg('mint-root',H(base)))
def validate_genesis(g,pinned):
    require(fields(g,'base seals') and hexstr(pinned,32) and H(g)==pinned,'genesis mismatch')
    b=g['base']; require(fields(b,'version network nonce roster payouts initial_units initial_reward halving round_seconds start_unix'),'genesis fields')
    require(b['version']==DOMAIN and b['network']=='research-only' and hexstr(b['nonce'],32),'wrong network')
    require(roster_ok(b['roster']) and roster_ok(b['payouts']) and not set(b['roster'])&set(b['payouts']),'genesis keys')
    require(type(b['initial_units']) is int and b['initial_units']==0 and integer(b['round_seconds'],1,86400) and integer(b['start_unix']),'premine or time parameter')
    cap(b['initial_reward'],b['halving'])
    oid=genesis_root(b); seals=bundle_ok(g['seals'],b['roster'],H(b),oid)
    require(not set(seals)&set(b['payouts']),'seal/wallet key reuse')
    return {'id':oid,'kind':'mint','epoch':0,'roster':b['roster'],'payouts':b['payouts'],'seals':seals}

def child_id(core,index): return H(msg('child',H(core),index))
def decision(body): return H(msg('transition',body))
def vote_msg(chain,obj,phase,view,value): return msg('vote',chain,obj,phase,view,value)
def seal_msg(chain,obj,value): return msg('seal',chain,obj,value)
def status_msg(chain,obj,nonce): return msg('live-status',chain,obj,nonce)

def signatures_ok(sigs,keys,m):
    return type(sigs) is dict and Q<=len(sigs)<=N and all(i in tuple(str(j) for j in range(N)) and verify(keys[int(i)],m,s) for i,s in sigs.items())
def qc_ok(c,state,chain,phase,value=None):
    return fields(c,'phase view value sigs') and c['phase']==phase and integer(c['view'],0,2**31-1) and hexstr(c['value'],32) and (value is None or c['value']==value) and signatures_ok(c['sigs'],state['roster'],vote_msg(chain,state['id'],phase,c['view'],c['value']))
def receipt_ok(r,state,chain,value):
    return fields(r,'commit seals') and qc_ok(r['commit'],state,chain,'commit',value) and signatures_ok(r['seals'],state['seals'],seal_msg(chain,state['id'],value))

def children(core,state,g):
    """Returns child state skeletons, excluding seal keys."""
    require(fields(core,'chain input kind nonce outputs replacement'),'core fields')
    require(core['chain']==H(g) and core['input']==state['id'] and hexstr(core['nonce'],32),'chain/input/nonce')
    outs=core['outputs']; kind=core['kind']; new=state['roster']; payouts=state.get('payouts')
    require(type(outs) is list and len(outs)<=MAX_OUTPUTS,'outputs bound')
    for o in outs: require(fields(o,'owner units') and hexstr(o['owner'],32) and integer(o['units'],1),'output')
    if kind=='mint':
        require(state['kind']=='mint' and core['replacement'] is None,'mint input')
        b=g['base']; a=allocation(state['epoch'],b['initial_reward'],b['halving']); require(sum(a)>0,'emission ended')
        require(outs==[{'owner':w,'units':v} for w,v in zip(state['payouts'],a) if v],'payout policy')
    elif kind=='spend':
        require(state['kind']=='coin' and core['replacement'] is None and 1<=len(outs) and sum(x['units'] for x in outs)==state['units'],'value conservation')
    elif kind in ('handoff','mint_handoff'):
        require((kind=='handoff' and state['kind']=='coin' and outs==[{'owner':state['owner'],'units':state['units']}]) or (kind=='mint_handoff' and state['kind']=='mint' and outs==[]),'handoff cannot alter value or owner')
        rep=core['replacement']; require(fields(rep,'slot candidate proof payout'),'replacement fields')
        admission(core['chain'],state['id'],rep['slot'],rep['candidate'],new,rep['proof'])
        new=list(new); new[rep['slot']]=rep['candidate']
        if kind=='mint_handoff':
            require(hexstr(rep['payout'],32),'new payout key'); payouts=list(payouts); payouts[rep['slot']]=rep['payout']
            require(roster_ok(payouts) and not set(payouts)&set(new),'payout roster')
        else: require(rep['payout'] is None,'unexpected payout')
    else: raise Reject('unsupported transition')
    result=[{'id':child_id(core,i),'kind':'coin','owner':o['owner'],'units':o['units'],'roster':new} for i,o in enumerate(outs)]
    if kind=='mint_handoff' or (kind=='mint' and reward(state['epoch']+1,g['base']['initial_reward'],g['base']['halving'])):
        result.append({'id':child_id(core,len(outs)),'kind':'mint','epoch':state['epoch']+int(kind=='mint'),'roster':new,'payouts':payouts})
    return result

def proposal(body,state,g):
    require(fields(body,'core owner_sig bundles'),'body fields')
    core=body['core']; result=children(core,state,g)
    if core['kind']=='spend': require(verify(state['owner'],msg('owner-spend',H(core)),body['owner_sig']),'owner authorization')
    else: require(body['owner_sig'] is None,'unexpected owner signature')
    bs=body['bundles']; require(type(bs) is list and len(bs)==len(result),'child bundles')
    # Consensus validation is local to this parent and its outputs. A global
    # first-seen key registry would make independent payments order-dependent.
    used=(set(state['seals'])-{None})|set(state['roster'])
    for child,b in zip(result,bs):
        p=bundle_ok(b,child['roster'],core['chain'],child['id'])
        present=set(p)-{None}
        require(not present&used and not present&set(g['base']['payouts']) and (child['kind']!='coin' or child['owner'] not in present) and not present&set(child.get('payouts',[])),'historical seal reuse')
        used.update(present); child['seals']=p
    return result

class Ledger:
    def __init__(self,g,pin,records=()):
        root=validate_genesis(g,pin); self.g=g; self.chain=pin; self.unspent={root['id']:root}; self.seen=set(root['seals'])-{None}; self.total=0; self.records=[]; self.reuse_warnings=set()
        require(type(records) in (list,tuple) and len(records)<=MAX_RECORDS,'history bound')
        for r in records: self.apply(r)
    def inspect(self,body):
        require(fields(body,'core owner_sig bundles') and type(body['core']) is dict,'body')
        source=body['core'].get('input'); require(hexstr(source,32) and source in self.unspent,'missing or spent input')
        state=self.unspent[source]; return state,proposal(body,state,self.g)
    def apply(self,r):
        require(len(self.records)<MAX_RECORDS and fields(r,'body receipt'),'record fields/bound')
        state,children_=self.inspect(r['body']); require(receipt_ok(r['receipt'],state,self.chain,decision(r['body'])),'invalid final receipt')
        new_total=self.total
        if r['body']['core']['kind']=='mint':
            new_total+=sum(x['units'] for x in children_ if x['kind']=='coin')
            require(new_total<=cap(self.g['base']['initial_reward'],self.g['base']['halving']),'cap exceeded')
        pending=dict(self.unspent); del pending[state['id']]
        new_seals=set()
        for s in children_:
            require(s['id'] not in pending,'duplicate output'); pending[s['id']]=s
            new_seals.update(set(s['seals'])-{None})
        require(sum(x['units'] for x in pending.values() if x['kind']=='coin')==new_total,'ledger invariant')
        # Cross-branch reuse is evidence/telemetry, not an order-dependent rejection.
        self.reuse_warnings.update(self.seen&new_seals); self.seen.update(new_seals)
        self.unspent=pending; self.total=new_total; self.records.append(r)
        return children_
