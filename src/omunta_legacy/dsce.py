"""DSCE v1 research: ordinary keys, per-input durable distributed finality.

New, incompatible genesis/wire domain. The transaction roster endorses validity;
separate genesis-pinned guard groups lock inputs. No secret erasure assumption.
This is a fixed-membership Byzantine quorum register, not permissionless consensus.
"""
import secrets, time
from .codec import H, encode, decode, fields, integer, hexstr, require, Reject, sign, verify
from .graph import N, Q, F
from .ledger import roster_ok, children, MAX_RECORDS
from .policy import INITIAL, HALVING, ROUND_SECONDS, allocation, cap

DOMAIN = 'OMUNTA-CASH/DSCE/v1/ed25519'
MAX_GROUPS = 8

def dm(tag, *args): return [DOMAIN, tag, *args]
def nonce(): return secrets.token_hex(32)
def root_id(g): return H(dm('mint-root', H(g)))
def all_guards(g): return {k for group in g['guard_groups'] for k in group}

def genesis(roster, payouts, groups, *, start_unix=None, salt=None):
    g = {'base': {'version': DOMAIN, 'network': 'research-only', 'nonce': nonce() if salt is None else salt,
        'roster': roster, 'payouts': payouts, 'initial_units': 0, 'initial_reward': INITIAL,
        'halving': HALVING, 'round_seconds': ROUND_SECONDS,
        'start_unix': int(time.time()) if start_unix is None else start_unix}, 'guard_groups': groups}
    validate_genesis(g, H(g)); return g

def validate_genesis(g, pin):
    require(fields(g, 'base guard_groups') and hexstr(pin, 32) and H(g) == pin, 'DSCE genesis pin mismatch')
    b = g['base']; require(fields(b, 'version network nonce roster payouts initial_units initial_reward halving round_seconds start_unix'), 'genesis fields')
    require(b['version'] == DOMAIN and b['network'] == 'research-only' and hexstr(b['nonce'], 32), 'wrong DSCE domain')
    require(roster_ok(b['roster']) and roster_ok(b['payouts']) and not set(b['roster']) & set(b['payouts']), 'genesis roster')
    for key, expected in [('initial_units',0),('initial_reward',INITIAL),('halving',HALVING),('round_seconds',ROUND_SECONDS)]:
        require(type(b[key]) is int and b[key] == expected, 'fixed DSCE monetary policy')
    require(integer(b['start_unix']), 'start time')
    groups = g['guard_groups']; require(type(groups) is list and 1 <= len(groups) <= MAX_GROUPS and all(roster_ok(a) for a in groups), 'guard groups')
    keys = all_guards(g); require(len(keys) == N*len(groups) and not keys & (set(b['roster']) | set(b['payouts'])), 'guard roles must have distinct keys')
    return {'id':root_id(g), 'kind':'mint', 'epoch':0, 'roster':b['roster'], 'payouts':b['payouts']}

def guard_group(g, obj):
    require(hexstr(obj,32), 'invalid input ID')
    # Grinding IDs does not break the theorem: EVERY configured group must be safe.
    return g['guard_groups'][int(H(dm('guard-group',H(g),obj)),16) % len(g['guard_groups'])]

def auth_msg(pin,obj,value): return dm('authorize',pin,obj,value)
def lock_msg(pin,obj,value): return dm('lock',pin,obj,value)
def read_msg(pin,obj,challenge,status,value): return dm('read',pin,obj,challenge,status,value)
def owner_msg(core): return dm('owner-spend',H(core))
def decision(body): return H(dm('decision',body))
def mint_nonce(pin,obj): return H(dm('deterministic-mint',pin,obj))

def sigs_ok(sigs, keys, message):
    return type(sigs) is dict and Q <= len(sigs) <= N and all(i in tuple(str(j) for j in range(N)) and verify(keys[int(i)],message,s) for i,s in sigs.items())

def make_core(g,state,kind,outputs=None,replacement=None):
    if kind=='mint':
        a=allocation(state['epoch']); outputs=[{'owner':w,'units':v} for w,v in zip(state['payouts'],a) if v]
    elif kind=='mint_handoff': outputs=[]
    elif kind=='handoff': outputs=[{'owner':state['owner'],'units':state['units']}]
    return {'chain':H(g),'input':state['id'],'kind':kind,'nonce':mint_nonce(H(g),state['id']) if kind=='mint' else nonce(),'outputs':outputs,'replacement':replacement}

def make_body(core,owner=None): return {'core':core,'owner_sig':None if owner is None else sign(owner,owner_msg(core))}

def proposal(body,state,g):
    require(fields(body,'core owner_sig') and type(body['core']) is dict, 'DSCE body fields')
    core=body['core']; result=children(core,state,g)
    if core['kind']=='spend': require(verify(state['owner'],owner_msg(core),body['owner_sig']),'invalid owner signature')
    else: require(body['owner_sig'] is None,'unexpected owner signature')
    if core['kind']=='mint': require(core['nonce']==mint_nonce(H(g),state['id']), 'mint must be deterministic')
    guards=all_guards(g)
    require(all(not guards & (set(s['roster'])|set(s.get('payouts',[]))) for s in result),'guardian cannot occupy transaction or payout role')
    return result

def due(body,state,g,now):
    # Real-time gate is enforced by signers, not by offline historical verification.
    if body['core']['kind']=='mint':
        require(now >= g['base']['start_unix'] + state['epoch']*ROUND_SECONDS,'emission not due')

def authorization_ok(g,state,body,sigs): return sigs_ok(sigs,state['roster'],auth_msg(H(g),state['id'],decision(body)))
def continuity_ok(g,state,body,sigs): return sigs_ok(sigs,guard_group(g,state['id']),lock_msg(H(g),state['id'],decision(body)))

class Ledger:
    """Independently validates supplied prefix, not its completeness/freshness."""
    def __init__(self,g,pin,records=()):
        root=validate_genesis(g,pin); self.g=g; self.pin=pin; self.unspent={root['id']:root}; self.records=[]; self.total=0; self.consumed={}
        require(type(records) in (tuple,list) and len(records)<=MAX_RECORDS,'history bound')
        for r in records: self.apply(r)
    def inspect(self,body):
        require(fields(body,'core owner_sig') and type(body['core']) is dict,'body')
        obj=body['core'].get('input'); require(hexstr(obj,32) and obj in self.unspent,'missing or spent input')
        state=self.unspent[obj]; return state,proposal(body,state,self.g)
    def apply(self,r):
        require(len(self.records)<MAX_RECORDS and fields(r,'body authorization continuity'),'DSCE record fields/bound')
        state,new=self.inspect(r['body']); body=r['body']
        require(authorization_ok(self.g,state,body,r['authorization']),'invalid authorization certificate')
        require(continuity_ok(self.g,state,body,r['continuity']),'invalid continuity certificate')
        total=self.total + (sum(s['units'] for s in new if s['kind']=='coin') if body['core']['kind']=='mint' else 0)
        require(total<=cap(),'monetary cap')
        pending=dict(self.unspent); del pending[state['id']]
        for s in new:
            require(s['id'] not in pending and s['id'] not in self.consumed and s['id']!=state['id'],'duplicate output'); pending[s['id']]=s
        require(sum(x['units'] for x in pending.values() if x['kind']=='coin')==total,'value invariant')
        self.unspent=pending; self.total=total; self.consumed[state['id']]=decision(body); self.records.append(r); return new

# Client code does not trust a coordinator, response count, or peer ordering.
_ERRORS=(ValueError,TypeError,KeyError,AttributeError,IndexError,OSError,TimeoutError)

def _collect(peers,method,args,keys,message):
    sigs={}
    for p in peers:
        try:
            if p.public not in keys: continue
            slot=str(keys.index(p.public)); reply=getattr(p,method)(*args)
            if fields(reply,'slot sig') and reply['slot']==slot and verify(p.public,message,reply['sig']): sigs[slot]=reply['sig']
        except _ERRORS: continue
    return sigs

def authorize(g,records,body,witnesses):
    pin=H(g); s,_=Ledger(g,pin,records).inspect(body); v=decision(body)
    a=_collect(witnesses,'authorize',(g,records,body),s['roster'],auth_msg(pin,s['id'],v))
    require(authorization_ok(g,s,body,a),'no authorization quorum'); return a

def finalize_authorized(g,records,body,authorization,guards,*,publish=True):
    pin=H(g); l=Ledger(g,pin,records); s,_=l.inspect(body); obj=s['id']; v=decision(body)
    require(authorization_ok(g,s,body,authorization),'invalid authorization certificate')
    q=_collect(guards,'accept',(g,records,body,authorization),guard_group(g,obj),lock_msg(pin,obj,v))
    r={'body':body,'authorization':authorization,'continuity':q}; l.apply(r)
    if publish: disseminate(g,records,r,guards)
    return r

def finalize(g,records,body,witnesses,guards): return finalize_authorized(g,records,body,authorize(g,records,body,witnesses),guards)

def disseminate(g,records,record,guards):
    l=Ledger(g,H(g),records); l.apply(record); group=guard_group(g,record['body']['core']['input']); acknowledged=set()
    for p in guards:
        try:
            if p.public in group and p.publish(g,records,record)=={'stored':True}: acknowledged.add(p.public)
        except _ERRORS: pass
    return len(acknowledged)  # telemetry only; never used as finality evidence

def _archived(g,pin,obj,peers):
    validate_genesis(g,pin); keys=guard_group(g,obj); candidates={}; completed={}
    for p in peers:
        try:
            if p.public not in keys: continue
            slot=str(keys.index(p.public)); x=p.fetch(obj)
            require(fields(x,'vote final'),'fetch envelope')
        except _ERRORS: continue
        # A bad optional vote must not suppress a valid complete proof.
        try:
            v=x['vote']
            if v is not None:
                require(fields(v,'records body authorization sig'),'vote evidence')
                s,_=Ledger(g,pin,v['records']).inspect(v['body']); value=decision(v['body'])
                require(s['id']==obj and authorization_ok(g,s,v['body'],v['authorization']) and verify(p.public,lock_msg(pin,obj,value),v['sig']),'invalid archived vote')
                item=candidates.setdefault(value,{'records':v['records'],'body':v['body'],'authorization':v['authorization'],'sigs':{}}); item['sigs'][slot]=v['sig']
        except _ERRORS: pass
        try:
            f=x['final']
            if f is not None:
                require(fields(f,'records record'),'final evidence'); l=Ledger(g,pin,f['records']); l.apply(f['record']); require(f['record']['body']['core']['input']==obj,'wrong recovered input')
                completed[decision(f['record']['body'])]=f
        except _ERRORS: pass
    for value,item in candidates.items():
        r={'body':item['body'],'authorization':item['authorization'],'continuity':item['sigs']}
        try: Ledger(g,pin,item['records']).apply(r)
        except _ERRORS: continue
        completed.setdefault(value,{'records':item['records'],'record':r})
    require(len(completed)<=1,'CONFLICT: two valid continuity certificates; security assumption violated')
    return candidates,completed

def recover(g,pin,obj,peers):
    """Retrieve a full certificate OR rebuild it from independently stored votes.
    Never create new votes, never choose between conflicting certificates.
    May be unavailable if fewer than 5 archived votes/full proofs are reachable.
    """
    _,completed=_archived(g,pin,obj,peers)
    require(completed,'no recoverable final certificate'); return next(iter(completed.values()))

def resume_from_votes(g,pin,obj,expected,peers):
    """Explicitly retry the SAME known decision from surviving archived evidence.
    Unlike recover(), this can create missing votes. Never select a competing value,
    weaken a quorum, or unlock a guard; may fail on a split or missing evidence.
    """
    require(hexstr(expected,32),'expected decision required')
    candidates,completed=_archived(g,pin,obj,peers)
    if completed:
        require(expected in completed,'CONFLICT: different decision already final')
        return completed[expected]
    require(expected in candidates,'no authenticated archived proposal for expected decision')
    item=candidates[expected]
    r=finalize_authorized(g,item['records'],item['body'],item['authorization'],peers)
    return {'records':item['records'],'record':r}

def fresh(g,pin,records,obj,peers,*,challenge=None):
    l=Ledger(g,pin,records); require(hexstr(obj,32) and obj in l.unspent,'not unspent in supplied prefix')
    n=nonce() if challenge is None else challenge; require(hexstr(n,32),'challenge'); keys=guard_group(g,obj); responses={}
    for p in peers:
        try:
            if p.public not in keys: continue
            slot=str(keys.index(p.public)); r=p.status(g,records,obj,n)
            require(fields(r,'slot status value sig') and r['slot']==slot and ((r['status']=='UNLOCKED' and r['value'] is None) or (r['status']=='LOCKED' and hexstr(r['value'],32))),'invalid status')
            require(verify(p.public,read_msg(pin,obj,n,r['status'],r['value']),r['sig']),'invalid status signature'); responses[slot]=r
        except _ERRORS: pass
    return {'state':'QUORUM_OBSERVED_UNLOCKED' if sum(r['status']=='UNLOCKED' for r in responses.values())>=Q else 'VERIFIED_PREFIX', 'challenge':n,'responses':responses}

def merge_histories(g,pin,*histories):
    """Merge independently verified prefixes without discarding known decisions.
    Valid conflicting receipts are evidence of broken assumptions, never a fork-choice
    rule. Only compatible histories are merged. Canonical order is local serialization,
    not a consensus order. Bounded reference: full prefixes are required.
    """
    validate_genesis(g,pin); by_input={}
    for records in histories:
        l=Ledger(g,pin,records)
        for r in l.records:
            obj=r['body']['core']['input']; v=decision(r['body']); prior=by_input.get(obj)
            require(prior is None or decision(prior['body'])==v,'CONFLICT: incompatible finalized histories')
            if prior is None or H(r)<H(prior): by_input[obj]=r
    require(len(by_input)<=MAX_RECORDS,'merged history bound')
    result=Ledger(g,pin)
    while by_input:
        ready=sorted(set(by_input)&set(result.unspent)); require(ready,'missing dependency or conflicting history')
        for obj in ready: result.apply(by_input.pop(obj))
    return result.records

def bootstrap(g,pin,known,untrusted_prefixes):
    """Reject invalid prefixes and merge all independently verified compatible ones.
    A stale yet valid prefix contributes no new information. A conflict is fatal,
    not majority-voted away. Returns VERIFIED_PREFIX even if 100 peers agree.
    """
    validate_genesis(g,pin); records=list(Ledger(g,pin,known).records); valid=invalid=0
    for p in untrusted_prefixes:
        try:
            require(fields(p,'genesis records') and H(p['genesis'])==pin,'wrong genesis')
            Ledger(g,pin,p['records'])
        except _ERRORS: invalid+=1; continue
        # A valid conflicting prefix must not be hidden as merely invalid.
        records=merge_histories(g,pin,records,p['records']); valid+=1
    return {'state':'VERIFIED_PREFIX','records':records,'valid_prefixes':valid,'invalid_prefixes':invalid}
