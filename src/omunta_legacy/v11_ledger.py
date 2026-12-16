"""OMT v11 per-object asset DAG, fresh PQ-only wire domain.
No global payment ordering; serial mint object. Explicitly research-only.
"""
import hashlib, secrets, time, copy
from .codec import encode, fields, integer, hexstr, require, Reject
from . import pq, v11_privacy, v12_admission
from .policy import INITIAL, HALVING, ROUND_SECONDS, reward, cap
DOMAIN='OMUNTA-CASH/v11/ML-DSA-65'
MAX_N=61
MAX_VIEW=2**31-1
MAX_RECORDS=4096
MAX_OUTPUTS=8
PHASES=('prepare','precommit','commit')

class HistoricalConflict(Reject): pass

def dm(tag,*args): return [DOMAIN,tag,*args]
def digest(x): return hashlib.sha3_512(encode(x)).hexdigest()
def nonce(): return secrets.token_hex(32)
def fault_budget(n):
    require(integer(n,4,MAX_N) and (n-1)%3==0,'roster size must be 3f+1, 4..61'); return (n-1)//3

def quorum(n): return 2*fault_budget(n)+1

def roster_ok(roster):
    if type(roster) is not list: return False
    try: fault_budget(len(roster))
    except Reject: return False
    return all(pq.valid_public(x) for x in roster) and len(set(roster))==len(roster)

def config_ok(c,kind):
    if not fields(c,'roster payouts') or not roster_ok(c['roster']): return False
    if kind not in ('coin','mint'): return False
    p=c['payouts']; return roster_ok(p) and len(p)==len(c['roster']) and not set(p)&set(c['roster'])

def genesis(roster,payouts,*,start_unix=None,salt=None):
    g={'domain':DOMAIN,'network':'research-only','nonce':nonce() if salt is None else salt,'initial_units':0,'initial_reward':INITIAL,'halving':HALVING,'round_seconds':ROUND_SECONDS,'start_unix':int(time.time()) if start_unix is None else start_unix,'config':{'roster':roster,'payouts':payouts}}
    validate_genesis(g,digest(g)); return g

def validate_genesis(g,pin):
    require(fields(g,'domain network nonce initial_units initial_reward halving round_seconds start_unix config') and hexstr(pin,64) and digest(g)==pin,'genesis mismatch')
    require(g['domain']==DOMAIN and g['network'] in ('research-only',v12_admission.NETWORK) and hexstr(g['nonce'],32) and integer(g['start_unix']),'genesis metadata')
    for k,v in [('initial_units',0),('initial_reward',INITIAL),('halving',HALVING),('round_seconds',ROUND_SECONDS)]: require(type(g[k]) is int and g[k]==v,'fixed monetary policy')
    require(config_ok(g['config'],'mint'),'invalid genesis config')
    root={'id':digest(dm('root',pin)),'kind':'mint','epoch':0,'config':g['config']}
    if v12_admission.is_enabled(g):
        root['last_rotation_epoch']=0
        root['used_key_tags']=v12_admission.initial_key_tags(g['config'])
        root['seat_since']=[0]*len(g['config']['roster'])
        root['registry_ref']=root['id']; root['registry_version']=0
    return root

def value(core): return digest(dm('decision',core))
def child_id(core,i): return digest(dm('child',value(core),i))
def owner_msg(core): return dm('owner',value(core))
def ready_msg(pin,obj,v): return dm('ready',pin,obj,v)
def vote_msg(pin,obj,phase,view,v): return dm('vote',pin,obj,phase,view,v)
def view_msg(pin,obj,view,high): return dm('new-view',pin,obj,view,high)

def sigs_ok(sigs,keys,message):
    if type(sigs) is not dict or not quorum(len(keys))<=len(sigs)<=len(keys): return False
    return all(type(i) is str and i in {str(j) for j in range(len(keys))} and pq.verify(keys[int(i)],message,sig) for i,sig in sigs.items())

def qc_ok(c,state,pin,phase,v=None):
    return (fields(c,'phase view value sigs') and phase in PHASES and c['phase']==phase and integer(c['view'],0,MAX_VIEW) and hexstr(c['value'],64) and (v is None or c['value']==v) and sigs_ok(c['sigs'],state['config']['roster'],vote_msg(pin,state['id'],phase,c['view'],c['value'])))

def allocation(epoch,n):
    fault_budget(n); a,r=divmod(reward(epoch),n); return [a+int((i-epoch)%n<r) for i in range(n)]

def fee_allocation(fee,n):
    # Equal per authorized seat. No selection by the coordinator, no reward
    # for creating relay identities, no dust remainder to grind.
    fault_budget(n); require(integer(fee) and fee % n == 0,'fee must be divisible by roster size')
    return [fee//n]*n

def fee_outputs(state,fee):
    cfg=state['config']; return [out(p,v) for p,v in zip(cfg['payouts'],fee_allocation(fee,len(cfg['roster']))) if v]

def out(owner,units,memo=None): return {'owner':owner,'units':units,'memo':memo}

def mint_outputs(state): return [out(p,v) for p,v in zip(state['config']['payouts'],allocation(state['epoch'],len(state['config']['roster']))) if v]

def make_core(pin,state,kind,outputs=None,next_config=None,*,salt=None,fee=0):
    if kind=='mint': outputs=mint_outputs(state)
    if kind=='rotate': outputs=[]
    return {'chain':pin,'input':state['id'],'kind':kind,'nonce':digest(dm('mint',pin,state['id']))[:64] if kind=='mint' else nonce() if salt is None else salt,'outputs':outputs,'next':next_config,'fee':fee}

def body(core,owner=None,ready=None): return {'core':core,'owner_sig':None if owner is None else pq.sign(owner,owner_msg(core)),'ready':{} if ready is None else ready}

def check_core(g,pin,state,core,*,registry=None):
    strict=v12_admission.is_enabled(g)
    expected='chain input kind nonce outputs next fee'
    if strict and type(core) is dict and core.get('kind')=='rotate': expected+=' admission' if state['kind']=='mint' else ' registry_ref'
    require(fields(core,expected) and core['chain']==pin and core['input']==state['id'] and hexstr(core['nonce'],32),'invalid core')
    kind=core['kind']; outputs=core['outputs']; cfg=state['config']; fee=core['fee']; require(integer(fee),'invalid fee')
    require(type(outputs) is list and len(outputs)<=MAX_N,'output count')
    for o in outputs:
        require(fields(o,'owner units memo') and pq.valid_public(o['owner']) and integer(o['units'],1) and (o['memo'] is None or v11_privacy.valid(o['memo'])),'invalid output')
    if kind=='mint':
        require(fee==0 and state['kind']=='mint' and core['next'] is None and core['nonce']==digest(dm('mint',pin,state['id']))[:64] and reward(state['epoch'])>0 and outputs==mint_outputs(state),'invalid deterministic emission')
    elif kind=='spend':
        require(state['kind']=='coin' and core['next'] is None and 1<=len(outputs)<=MAX_OUTPUTS and sum(o['units'] for o in outputs)+fee==state['units'],'value conservation')
        outputs=outputs+fee_outputs(state,fee)
    elif kind=='rotate':
        require(fee==0 and outputs==[] and config_ok(core['next'],state['kind']) and core['next']!=cfg,'invalid successor configuration')
        # v12 admission is public consensus validity, not a local operator hint.
        if strict:
            if state['kind']=='mint': v12_admission.verify(state,core)
            else: v12_admission.verify_migration(state,core,registry)
        cfg=core['next']
    else: raise Reject('unsupported transition')
    cc={'roster':cfg['roster'],'payouts':cfg['payouts']}
    result=[{'id':child_id(core,i),'kind':'coin','owner':o['owner'],'units':o['units'],'config':cc} for i,o in enumerate(outputs)]
    if kind=='rotate' and state['kind']=='coin': result=[{'id':child_id(core,0),'kind':'coin','owner':state['owner'],'units':state['units'],'config':cc}]
    if strict:
        ref,version=state['registry_ref'],state['registry_version']
        if kind=='rotate' and state['kind']=='coin': ref=core['registry_ref']; version=registry[ref]['version']
        for x in result: x.update(registry_ref=ref,registry_version=version)
    if state['kind']=='mint' and (kind=='rotate' or reward(state['epoch']+1)>0):
        mint={'id':child_id(core,len(outputs)),'kind':'mint','epoch':state['epoch']+int(kind=='mint'),'config':cfg}
        if strict:
            mint['last_rotation_epoch']=state['epoch'] if kind=='rotate' else state['last_rotation_epoch']
            mint['used_key_tags']=v12_admission.next_key_tags(state,core) if kind=='rotate' else list(state['used_key_tags'])
            mint['seat_since']=list(state['seat_since'])
            mint['registry_ref']=mint['id'] if kind=='rotate' else state['registry_ref']
            mint['registry_version']=state['registry_version']+int(kind=='rotate')
            if kind=='rotate': mint['seat_since'][v12_admission.replacement(state,core)]=state['epoch']
        result.append(mint)
    return result

def validate_body(g,pin,state,b,*,registry=None):
    require(fields(b,'core owner_sig ready'),'body fields'); core=b['core']; result=check_core(g,pin,state,core,registry=registry); kind=core['kind']
    # Owner must consent to both spending and migration of a coin. Mint rotation is quorum-governed.
    if state['kind']=='coin': require(pq.verify(state['owner'],owner_msg(core),b['owner_sig']),'missing owner consent')
    else: require(b['owner_sig'] is None,'unexpected owner signature')
    if kind=='rotate': require(sigs_ok(b['ready'],core['next']['roster'],ready_msg(pin,state['id'],value(core))),'invalid new-committee readiness')
    else: require(b['ready']=={},'unexpected readiness')
    return result

def due(g,state,b,now):
    if b['core']['kind']=='mint': require(now>=g['start_unix']+state['epoch']*ROUND_SECONDS,'emission not due')

class Ledger:
    def __init__(self,g,pin,records=(),required=None):
        root=validate_genesis(g,pin); self.g=g; self.pin=pin; self.unspent={root['id']:root}; self.consumed={}; self.records=[]; self.total=0; self.required={} if required is None else dict(required)
        self.registry={}
        if v12_admission.is_enabled(g): self.registry[root['id']]={'version':0,'config':copy.deepcopy(root['config'])}
        require(type(records) in (list,tuple) and len(records)<=MAX_RECORDS,'history bound')
        for r in records: self.apply(r)
    def inspect(self,b):
        require(fields(b,'core owner_sig ready') and type(b['core']) is dict,'body'); obj=b['core'].get('input')
        require(hexstr(obj,64) and obj in self.unspent,'missing or spent input'); s=self.unspent[obj]
        v=value(b['core']); require(obj not in self.required or self.required[obj]==v,'conflicts with authenticated checkpoint')
        return s,validate_body(self.g,self.pin,s,b,registry=self.registry)
    def apply(self,r):
        require(len(self.records)<MAX_RECORDS and fields(r,'body commit'),'record fields/bound'); b=r['body']; s,new=self.inspect(b); v=value(b['core'])
        require(qc_ok(r['commit'],s,self.pin,'commit',v),'invalid commit QC')
        pending=dict(self.unspent); del pending[s['id']]; total=self.total
        if b['core']['kind']=='mint': total+=reward(s['epoch'])
        require(total<=cap(),'monetary cap')
        for x in new:
            require(x['id'] not in pending and x['id'] not in self.consumed and x['id']!=s['id'],'duplicate output'); pending[x['id']]=x
        require(sum(x['units'] for x in pending.values() if x['kind']=='coin')==total,'supply invariant')
        if v12_admission.is_enabled(self.g) and s['kind']=='mint' and b['core']['kind']=='rotate':
            m=new[0]; self.registry[m['registry_ref']]={'version':m['registry_version'],'config':copy.deepcopy(m['config'])}
        self.unspent=pending; self.total=total; self.consumed[s['id']]=v; self.records.append(r); return new
    def manifest(self): return {'chain':self.pin,'decisions':dict(self.consumed)}
    def assert_checkpoint(self): require(all(self.consumed.get(k)==v for k,v in self.required.items()),'incomplete checkpoint data')

def checkpoint_pin(l): return digest(dm('checkpoint',l.manifest()))

def checkpoint_required(pin,manifest,anchor):
    # anchor MUST come from independent authenticated local trust, not current peers.
    require(fields(manifest,'chain decisions') and manifest['chain']==pin and hexstr(anchor,64) and digest(dm('checkpoint',manifest))==anchor,'checkpoint mismatch')
    d=manifest['decisions']; require(type(d) is dict and len(d)<=MAX_RECORDS and all(hexstr(k,64) and hexstr(v,64) for k,v in d.items()),'checkpoint fields')
    return dict(d)

def from_checkpoint(g,pin,manifest,anchor,records):
    l=Ledger(g,pin,records,required=checkpoint_required(pin,manifest,anchor)); l.assert_checkpoint(); return l

def merge(l,records):
    """Keep every known decision. Never resolve a valid fork by count or arrival order.
    Atomic in-memory merge, each incoming prefix independently verified.
    """
    other=Ledger(l.g,l.pin,list(records)); by_input={r['body']['core']['input']:r for r in l.records}
    for r in other.records:
        obj=r['body']['core']['input']; v=value(r['body']['core'])
        if obj in by_input and value(by_input[obj]['body']['core'])!=v: raise HistoricalConflict('CONFLICT: certified histories disagree')
        by_input.setdefault(obj,r)
    outl=Ledger(l.g,l.pin,required=l.required)
    while by_input:
        ready=sorted(set(by_input)&set(outl.unspent))
        if v12_admission.is_enabled(outl.g):
            ready=[obj for obj in ready if 'registry_ref' not in by_input[obj]['body']['core'] or by_input[obj]['body']['core']['registry_ref'] in outl.registry]
        require(ready,'missing ancestry or registry dependency')
        for obj in ready: outl.apply(by_input.pop(obj))
    outl.assert_checkpoint(); return outl
