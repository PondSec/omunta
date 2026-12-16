"""Research tests: PASS on counterexamples means the vulnerability was reproduced."""
import copy, os, time
import pytest
from omunta_legacy import pq, v11_privacy as P, v11_ledger as L, v11_bft as B, v11_admission as A, v11_mesh as M
from omunta_legacy.codec import Reject, encode, MAX_WIRE
from omunta_legacy.policy import INITIAL, HALVING, ROUND_SECONDS, reward, cap
from omunta_legacy.v11_accountability import verify_equivocation

class World:
    def __init__(self,tmp,n=7):
        self.tmp=tmp; self.now=1000000; self.keys=[pq.keypair() for _ in range(n)]; self.pay=[pq.keypair() for _ in range(n)]; self.peers=[]; self.records=[]; self.policies={}
        self.g=L.genesis([p for p,s in self.keys],[p for p,s in self.pay],start_unix=self.now); self.pin=L.digest(self.g); self.add(self.keys)
    def add(self,keys):
        result=[]
        for pub,sec in keys:
            path=self.tmp/f'g{len(self.peers)}'; B.provision(path,self.pin,sec)
            pol=A.TAPPolicy(self.pin); self.policies[pub]=pol
            p=B.Guardian(path,self.g,self.pin,clock=lambda:self.now,admission=pol); self.peers.append(p); result.append(p)
        return result
    def ledger(self): return L.Ledger(self.g,self.pin,self.records)
    def mintstate(self): return next(x for x in self.ledger().unspent.values() if x['kind']=='mint')
    def mintbody(self): return L.body(L.make_core(self.pin,self.mintstate(),'mint'))
    def final(self,b,peers=None,view=0):
        r=B.run_view(self.ledger(),b,view,self.peers if peers is None else peers); self.records.append(r); return r
    def mint(self,peers=None): return self.final(self.mintbody(),peers)
    def coin(self,slot=0): return next(x for x in self.ledger().unspent.values() if x['kind']=='coin' and x['owner']==self.pay[slot][0])
    def spend(self,s,slot=1,*,fee=0):
        owner=next(k for p,k in self.pay if p==s['owner']); return L.body(L.make_core(self.pin,s,'spend',[L.out(self.pay[slot][0],s['units']-fee)],fee=fee),owner=owner)
    def restart(self,i):
        p=self.peers[i]; p.close(); self.peers[i]=B.Guardian(p.path,self.g,self.pin,clock=lambda:self.now,admission=self.policies[p.public]); return self.peers[i]
    def close(self):
        for p in self.peers: p.close()

@pytest.fixture
def w(tmp_path):
    l=World(tmp_path)
    try: yield l
    finally: l.close()

def certified(w,b,slots=None,view=0):
    # Deliberately bypass the stateful protocol for adversarial fixtures.
    s=w.ledger().unspent[b['core']['input']]; v=L.value(b['core']); slots=range(L.quorum(len(w.keys))) if slots is None else slots
    sigs={str(i):pq.sign(w.keys[i][1],L.vote_msg(w.pin,s['id'],'commit',view,v)) for i in slots}
    return {'body':b,'commit':B.mkqc('commit',view,v,sigs)}

@pytest.mark.parametrize('n',range(4,62,3))
def test_quorum_arithmetic(n):
    f=L.fault_budget(n); q=L.quorum(n); assert q==2*f+1 and 2*q-n==f+1 and n-f==q
    for r in range(1,n+1): assert (2*r-n>f and r<=n-f)==(r==q)

@pytest.mark.parametrize('n',[0,1,3,5,6,62,64,100,True,-1])
def test_bad_sizes(n):
    with pytest.raises(Reject): L.fault_budget(n)

@pytest.mark.parametrize('n',[4,7,16,31,61])
def test_money_all_halvings(n):
    total=0
    for k in range(32):
        for e in [k*HALVING,k*HALVING+1,(k+1)*HALVING-1]:
            a=L.allocation(e,n); assert len(a)==n and sum(a)==reward(e) and max(a)-min(a)<=1
        total+=HALVING*reward(k*HALVING)
    assert total==cap()==1681679994534540 and reward(31*HALVING)==0
    for f in [0,n,100*n,10**6*n]: assert sum(L.fee_allocation(f,n))==f
    for f in [-1,1,n+1,True]:
        with pytest.raises(Reject): L.fee_allocation(f,n)

@pytest.mark.parametrize('n',[4,7,31,61])
def test_rotating_remainder(n):
    for e in [0,30*HALVING]: assert len(set(map(sum,zip(*(L.allocation(e+i,n) for i in range(n))))))==1

def test_native_pq():
    p,s=pq.keypair(); other,_=pq.keypair(); m=['domain','message']; sig=pq.sign(s,m)
    assert len(bytes.fromhex(p))==1952 and len(bytes.fromhex(sig))==3309
    assert pq.verify(p,m,sig) and not pq.verify(other,m,sig) and not pq.verify(p,['other',*m],sig)
    assert not pq.verify(p,m,('00' if sig[:2]!='00' else '01')+sig[2:])
    assert not pq.verify('00'*32,m,'00'*64) and not pq.verify(p,m,sig[:-2]) and pq.public_key(s)==p

@pytest.mark.parametrize('size',[0,1,256,1024])
def test_memo(size):
    p,s=pq.keypair(pq.KEM); _,wrong=pq.keypair(pq.KEM); pin='12'*64; context='34'*64; m=os.urandom(size)
    x=P.encrypt(p,pin,context,m); assert P.valid(x) and P.decrypt(s,pin,context,x)==m
    assert len(x['ciphertext'])==2*(1024+2+16)
    with pytest.raises(Reject): P.decrypt(s,pin,'35'*64,x)
    with pytest.raises(Reject): P.decrypt(wrong,pin,context,x)
    for k in x:
        bad=dict(x); bad[k]=('00' if x[k][:2]!='00' else '01')+x[k][2:]
        with pytest.raises(Reject): P.decrypt(s,pin,context,bad)

def test_memo_limits():
    p,_=pq.keypair(pq.KEM)
    with pytest.raises(Reject): P.encrypt(p,'12'*64,'34'*64,b'x'*1025)

@pytest.mark.parametrize('n',[4,7,31,61])
def test_real_pq_mint_quorum(tmp_path,n):
    w=World(tmp_path,n)
    try:
        t=time.monotonic(); r=w.mint(w.peers[:L.quorum(n)]); l=w.ledger(); assert l.total==INITIAL
        assert len(r['commit']['sigs'])==L.quorum(n) and len(encode(r))<MAX_WIRE
        coins=[s for s in l.unspent.values() if s['kind']=='coin']; assert [x['units'] for x in coins]==L.allocation(0,n)
        print(f'N={n}: final receipt {len(encode(r))} bytes; local mint {time.monotonic()-t:.3f}s')
    finally: w.close()

def test_mint_timing_and_reward(w):
    w.mint(); b=w.mintbody(); l=w.ledger(); obj=b['core']['input']; ch,_=B.collect_changes(l,obj,0,w.peers)
    with pytest.raises(Reject,match='no prepare quorum'): B.phase(l,b,0,w.peers,'prepare',changes=ch)
    w.now+=ROUND_SECONDS; w.final(b,view=1); assert w.ledger().total==2*INITIAL

def test_reward_and_fee_conservation(w):
    w.mint(); s=w.coin(); fee=7*1000; b=w.spend(s,fee=fee); before=w.ledger().total; w.final(b); l=w.ledger(); ids=[L.child_id(b['core'],i) for i in range(8)]
    assert l.unspent[ids[0]]['units']==s['units']-fee
    assert [(l.unspent[i]['owner'],l.unspent[i]['units']) for i in ids[1:]]==[(p,1000) for p,_ in w.pay]
    assert l.total==before==sum(x['units'] for x in l.unspent.values() if x['kind']=='coin')

@pytest.mark.parametrize('attack',['inflate','recipient','nondivisible','negative','unsigned_fee','bool','mint_fee','bad_owner','legacy_key','duplicate_roster','payout_equals_signer'])
def test_economic_and_auth_attacks(w,attack):
    if attack in ('duplicate_roster','payout_equals_signer'):
        g=copy.deepcopy(w.g)
        if attack=='duplicate_roster': g['config']['roster'][1]=g['config']['roster'][0]
        else: g['config']['payouts'][0]=g['config']['roster'][0]
        with pytest.raises(Reject): L.validate_genesis(g,L.digest(g))
        return
    if attack in ('recipient','mint_fee'):
        b=w.mintbody()
        if attack=='recipient': b['core']['outputs'][0]['owner']=w.pay[1][0]
        else: b['core']['fee']=7
        with pytest.raises(Reject): w.ledger().inspect(b)
        return
    w.mint(); s=w.coin(); b=w.spend(s,fee=7)
    if attack=='inflate': b['core']['outputs'][0]['units']+=1
    if attack=='nondivisible': b['core']['fee']=1; b['core']['outputs'][0]['units']=s['units']-1
    if attack=='negative': b['core']['fee']=-7; b['core']['outputs'][0]['units']=s['units']+7
    if attack=='bool': b['core']['fee']=True
    if attack=='unsigned_fee': b['core']['fee']=14; b['core']['outputs'][0]['units']-=7
    if attack=='legacy_key': b['core']['outputs'][0]['owner']='00'*32
    if attack=='bad_owner': b=L.body(b['core'],owner=w.pay[1][1])
    elif attack!='unsigned_fee': b=L.body(b['core'],owner=w.pay[0][1])
    with pytest.raises(Reject): w.ledger().inspect(b)

def test_split_prepare_and_view_recovery(w):
    w.mint(); l=w.ledger(); s=w.coin(); a=w.spend(s,1); b=w.spend(s,2); peers=w.peers[:5]; ch,_=B.collect_changes(l,s['id'],0,peers)
    for p in peers[:3]: p.prepare(l.records,a,0,ch)
    for p in peers[3:]: p.prepare(l.records,b,0,ch)
    with pytest.raises(Reject): B.phase(l,a,0,peers,'prepare',changes=ch)
    r=B.progress(l,b,peers,first_view=1); assert r['body']==b; l.apply(r)
    with pytest.raises(Reject): l.inspect(a)

def test_lost_commit_recovery(w):
    w.mint(); l=w.ledger(); s=w.coin(); a=w.spend(s,1); b=w.spend(s,2); peers=w.peers[:5]; ch,_=B.collect_changes(l,s['id'],0,peers)
    pa=B.phase(l,a,0,peers,'prepare',changes=ch); pc=B.phase(l,a,0,peers,'precommit',prepared=pa)
    for p in peers[:3]: p.commit(l.records,a,pa,pc)
    with pytest.raises(Reject): B.recover(l,s['id'],peers)
    peers=[w.restart(i) for i in range(7)][2:]; r=B.progress(l,b,peers,first_view=1); assert r['body']==a; l.apply(r)
    with pytest.raises(Reject): l.inspect(b)

def test_complete_commit_recovery_without_coordinator(w):
    l=w.ledger(); b=w.mintbody(); r=B.run_view(l,b,0,w.peers[:5],publish=False)
    for i in range(7): w.restart(i)
    recovered=B.recover(l,b['core']['input'],w.peers); assert recovered==r and B.disseminate(l,recovered,w.peers)==7

@pytest.mark.parametrize('phase',['prepare','precommit','commit'])
def test_vote_persistence_and_equivocation(w,phase):
    w.mint(); l=w.ledger(); s=w.coin(); a=w.spend(s); b=w.spend(s,2); ch,_=B.collect_changes(l,s['id'],0,w.peers); r=w.peers[0].prepare(l.records,a,0,ch)
    if phase!='prepare':
        pa=B.phase(l,a,0,w.peers,'prepare',changes=ch); r=w.peers[0].precommit(l.records,a,pa)
        if phase=='commit': pc=B.phase(l,a,0,w.peers,'precommit',prepared=pa); r=w.peers[0].commit(l.records,a,pa,pc)
    p=w.restart(0)
    if phase=='prepare': assert p.prepare(l.records,a,0,ch)==r
    if phase=='precommit': assert p.precommit(l.records,a,pa)==r
    if phase=='commit': assert p.commit(l.records,a,pa,pc)==r
    with pytest.raises(Reject): p.prepare(l.records,b,0,ch)
    va=L.value(a['core']); vb=L.value(b['core']); ev={'slot':0,'phase':phase,'view':0,'first':{'value':va,'sig':r['sig']},'second':{'value':vb,'sig':pq.sign(w.keys[0][1],L.vote_msg(w.pin,s['id'],phase,0,vb))}}
    assert verify_equivocation(w.pin,s,ev)==verify_equivocation(w.pin,s,{**ev,'first':ev['second'],'second':ev['first']})
    with pytest.raises(Reject): verify_equivocation(w.pin,s,{**ev,'view':1})
    with pytest.raises(Reject): verify_equivocation(w.pin,s,{**ev,'second':ev['first']})

def tap(w,s,c):
    return {candidate:[{'keys':[p,candidate],'sigs':[pq.sign(k,A.edge_msg(w.pin,s['id'],L.value(c),candidate,p,candidate))]} for p,k in w.keys[:L.quorum(len(w.keys))]] for candidate in c['next']['roster'] if candidate not in s['config']['roster']}

@pytest.mark.parametrize('kind',['mint','coin'])
def test_rotation_disjoint_and_new_rewards(w,kind):
    w.mint(); s=w.mintstate() if kind=='mint' else w.coin(); old=w.peers[:]; nk=[pq.keypair() for _ in range(4)]; np=[pq.keypair() for _ in range(4)]; new=w.add(nk)
    cfg={'roster':[p for p,k in nk],'payouts':[p for p,k in np]}; c=L.make_core(w.pin,s,'rotate',next_config=cfg); l=w.ledger()
    with pytest.raises(Reject): B.readiness(l,c,new)
    proof=tap(w,s,c)
    for p in w.peers: w.policies[p.public].register(s,c,proof)
    rd=B.readiness(l,c,new); b=L.body(c,owner=w.pay[0][1] if kind=='coin' else None,ready=rd)
    if kind=='coin':
        with pytest.raises(Reject): l.inspect(L.body(c,ready=rd))
    w.final(b,old); assert w.ledger().total==INITIAL
    if kind=='mint':
        assert w.mintstate()['epoch']==1; w.now+=300; w.mint(new); assert w.ledger().total==2*INITIAL
        for p,_ in np: assert any(x['kind']=='coin' and x['owner']==p for x in w.ledger().unspent.values())
        b2=w.mintbody(); w.now+=300
    else:
        migrated=w.ledger().unspent[L.child_id(c,0)]; assert migrated['units']==s['units'] and migrated['owner']==s['owner'] and migrated['config']==cfg
        b2=w.spend(migrated,fee=4000)
    with pytest.raises(Reject): B.run_view(w.ledger(),b2,0,old)
    w.final(b2,new)

@pytest.mark.parametrize('attack',['few','duplicate','wrong_rotation','signature','missing_candidate','wrong_chain','shared_middle'])
def test_tap_attacks(w,attack):
    s=w.mintstate(); p,_=pq.keypair(); pay,_=pq.keypair(); cfg=copy.deepcopy(s['config']); cfg['roster'][0]=p; cfg['payouts'][0]=pay
    c=L.make_core(w.pin,s,'rotate',next_config=cfg); pp=tap(w,s,c); rot=L.value(c)
    if attack=='few': pp[p]=pp[p][:4]
    if attack=='duplicate': pp[p][1]=pp[p][0]
    if attack=='wrong_rotation': c['nonce']='99'*32
    if attack=='signature': pp[p][0]['sigs'][0]='00'*pq.SIG_BYTES
    if attack=='missing_candidate': pp={}
    if attack=='wrong_chain': c['chain']='00'*64
    if attack=='shared_middle':
        m,mk=pq.keypair(); pp[p]=[{'keys':[pk,m,p],'sigs':[pq.sign(sk,A.edge_msg(w.pin,s['id'],rot,p,pk,m)),pq.sign(mk,A.edge_msg(w.pin,s['id'],rot,p,m,p))]} for pk,sk in w.keys[:5]]
    with pytest.raises(Reject): A.TAPPolicy(w.pin).register(s,c,pp)

def test_historical_compromise_counterexample_and_checkpoint(w):
    w.mint(); s=w.coin(); a=w.spend(s,1); b=w.spend(s,2); rb=certified(w,b); w.final(a); good=w.ledger(); forged=L.Ledger(w.g,w.pin,[w.records[0],rb]); assert good.consumed[s['id']]!=forged.consumed[s['id']]
    with pytest.raises(L.HistoricalConflict): L.merge(good,forged.records)
    m=good.manifest(); anchor=L.checkpoint_pin(good); assert L.from_checkpoint(w.g,w.pin,m,anchor,good.records).consumed==good.consumed
    for records in (forged.records,[w.records[0]]):
        with pytest.raises(Reject): L.from_checkpoint(w.g,w.pin,m,anchor,records)
    with pytest.raises(Reject): L.from_checkpoint(w.g,w.pin,forged.manifest(),anchor,forged.records)
    with pytest.raises(L.HistoricalConflict): w.peers[0].observe([w.records[0]],rb)
    assert w.restart(0).quarantined

def test_90_sybil_keys_do_not_buy_votes(w):
    l=w.ledger(); b=w.mintbody(); s=w.mintstate(); v=L.value(b['core']); outsiders=[pq.keypair() for _ in range(90)]
    sigs={str(i):pq.sign(sk,L.vote_msg(w.pin,s['id'],'commit',0,v)) for i,(p,sk) in enumerate(outsiders[:5])}
    with pytest.raises(Reject): l.apply({'body':b,'commit':B.mkqc('commit',0,v,sigs)})
    w.mint(w.peers[:5]); assert w.ledger().total==INITIAL

def test_different_receipts_same_value_same_economic_state(w):
    b=w.mintbody(); ls=[]
    for slots,view in [(range(5),0),(range(2,7),3)]:
        l=w.ledger(); l.apply(certified(w,b,slots,view)); ls.append(l)
    assert ls[0].unspent==ls[1].unspent and ls[0].manifest()==ls[1].manifest()

def test_real_relay_gossip_and_restart(w,tmp_path):
    r=w.mint(); r2=w.final(w.spend(w.coin(),fee=7)); meshes=[]
    try:
        for i in range(4):
            m=M.Mesh(tmp_path/f'relay{i}',w.g,w.pin,seeds=[] if i==0 else [meshes[-1].address]); meshes.append(m.start(background=False))
        assert meshes[0].store.add(r) and meshes[0].store.add(r2) and not meshes[0].store.add(r)
        for m in meshes[1:]: assert m.sync_once()==2
        for m in meshes: assert m.store.status()['records']==2 and m.store.status()['state']=='VERIFIED_PREFIX'
        d=meshes[0].desc(); assert M.desc_ok(d,w.pin,meshes[0].nets); assert not M.desc_ok(d,w.pin,meshes[0].nets,now=time.time()+3600)
        assert not M.desc_ok(d,'11'*64,meshes[0].nets)
        last=meshes.pop(); path=last.path; public=last.public; last.close(); replacement=M.Mesh(path,w.g,w.pin,seeds=[meshes[1].address]); meshes.append(replacement.start(background=False)); assert replacement.public==public and replacement.store.status()['records']==2
    finally:
        for m in reversed(meshes): m.close()

def test_relay_conflict_persists(w,tmp_path):
    w.mint(); s=w.coin(); a=w.spend(s,1); b=w.spend(s,2); rb=certified(w,b); w.final(a); path=tmp_path/'relay'; store=M.RelayStore(path,w.g,w.pin)
    try:
        for r in w.records: store.add(r)
        with pytest.raises(Reject,match='CONFLICT'): store.add(rb)
        assert store.status()['state']=='CONFLICT'
    finally: store.close()
    store=M.RelayStore(path,w.g,w.pin)
    try: assert store.status()['state']=='CONFLICT'
    finally: store.close()
