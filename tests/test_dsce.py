import itertools, os, shutil, sqlite3, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from omunta_legacy.codec import H, pub, sign, verify, Reject, Ed25519PrivateKey
from omunta_legacy import dsce as d
from omunta_legacy.dsce_store import Node, provision
from omunta_legacy.graph import edge
from omunta_legacy.policy import INITIAL, ATOMS, cap

class Lab:
    def __init__(self,tmp,groups=1):
        self.tmp=tmp; self.now=1000000; self.keys=[Ed25519PrivateKey.generate() for _ in range(7)]; self.gkeys=[Ed25519PrivateKey.generate() for _ in range(7*groups)]; self.wallets=[Ed25519PrivateKey.generate() for _ in range(7)]
        self.g=d.genesis([pub(k) for k in self.keys],[pub(k) for k in self.wallets],[[pub(k) for k in self.gkeys[i:i+7]] for i in range(0,len(self.gkeys),7)],start_unix=self.now)
        self.pin=H(self.g); self.w=[]; self.a=[]; self.records=[]
        for role,keys,nodes in [('witness',self.keys,self.w),('guard',self.gkeys,self.a)]:
            for i,k in enumerate(keys):
                p=tmp/f'{role}{i}'; provision(p,self.pin,role,k); nodes.append(Node(p,clock=lambda:self.now))
    def close(self):
        for n in self.w+self.a: n.close()
    def ledger(self): return d.Ledger(self.g,self.pin,self.records)
    def mint_body(self):
        s=next(s for s in self.ledger().unspent.values() if s['kind']=='mint'); return d.make_body(d.make_core(self.g,s,'mint'))
    def mint(self):
        b=self.mint_body(); r=d.finalize(self.g,self.records,b,self.w,self.a); self.records.append(r); return r
    def coin(self,i=0): return next(s for s in self.ledger().unspent.values() if s.get('owner')==pub(self.wallets[i]))
    def spend(self,to=1,slot=0,amount=None):
        s=self.coin(slot); amount=s['units'] if amount is None else amount; outputs=[{'owner':pub(self.wallets[to]),'units':amount}]
        if amount<s['units']: outputs.append({'owner':pub(self.wallets[slot]),'units':s['units']-amount})
        return d.make_body(d.make_core(self.g,s,'spend',outputs),self.wallets[slot])
    def restart(self,nodes,idx):
        old=nodes[idx]; p=old.path; old.close(); nodes[idx]=Node(p,clock=lambda:self.now); return nodes[idx]
    def group(self,obj): return [next(n for n in self.a if n.public==p) for p in d.guard_group(self.g,obj)]

@pytest.fixture
def x(tmp_path):
    l=Lab(tmp_path)
    try: yield l
    finally: l.close()

def test_genesis_policy(x):
    assert x.ledger().total==0 and x.g['base']['initial_reward']==20*ATOMS and x.g['base']['halving']==420420 and x.g['base']['round_seconds']==300
    assert cap()==1681679994534540
    assert 'seals' not in x.ledger().unspent[d.root_id(x.g)]

def test_no_role_overlap(x):
    g=x.g; g['guard_groups'][0][0]=g['base']['roster'][0]
    with pytest.raises(Reject): d.Ledger(g,H(g))

def test_mint_split_and_continue_after_all_restarts(x):
    x.mint(); b=x.spend(amount=ATOMS)
    for nodes in (x.w,x.a):
        for i in range(len(nodes)): x.restart(nodes,i)
    x.records.append(d.finalize(x.g,x.records,b,x.w,x.a)); assert x.ledger().total==INITIAL
    assert any(s.get('owner')==pub(x.wallets[1]) and s.get('units')==ATOMS for s in x.ledger().unspent.values())
    assert d.recover(x.g,x.pin,b['core']['input'],x.a)['record']==x.records[-1]

def test_early_mint_and_halving_policy(x):
    x.mint(); b=x.mint_body()
    with pytest.raises(Reject): d.authorize(x.g,x.records,b,x.w)
    # Even all old transaction-witness keys cannot bypass honest guard clocks.
    a={str(i):sign(k,d.auth_msg(x.pin,b['core']['input'],d.decision(b))) for i,k in enumerate(x.keys)}
    with pytest.raises(Reject): d.finalize_authorized(x.g,x.records,b,a,x.a)
    x.now+=300; x.mint(); assert x.ledger().total==2*INITIAL

def test_deterministic_mint(x):
    b=x.mint_body(); assert b==x.mint_body(); b['core']['nonce']='00'*32
    with pytest.raises(Reject): d.authorize(x.g,x.records,b,x.w)

def test_old_keys_cannot_finalize_conflict(x):
    x.mint(); a=x.spend(1); b=x.spend(2); prefix=list(x.records)
    r=d.finalize(x.g,prefix,a,x.w,x.a)
    # All seven original witness private keys are explicitly available to attacker.
    forged={str(i):sign(k,d.auth_msg(x.pin,b['core']['input'],d.decision(b))) for i,k in enumerate(x.keys)}
    assert d.authorization_ok(x.g,x.ledger().unspent[b['core']['input']],b,forged)
    with pytest.raises(Reject): d.finalize_authorized(x.g,prefix,b,forged,x.a)
    assert d.recover(x.g,x.pin,a['core']['input'],x.a)['record']==r
    with pytest.raises(Reject): d.Ledger(x.g,x.pin,prefix+[r,dict(r,body=b)])

def test_stale_prefix_never_reports_unlocked_after_finality(x):
    x.mint(); b=x.spend(); obj=b['core']['input']; prefix=list(x.records)
    assert d.fresh(x.g,x.pin,prefix,obj,x.a)['state']=='QUORUM_OBSERVED_UNLOCKED'
    d.finalize(x.g,prefix,b,x.w,x.a)
    assert d.fresh(x.g,x.pin,prefix,obj,x.a)['state']=='VERIFIED_PREFIX'
    assert d.recover(x.g,x.pin,obj,x.a)['record']['body']==b

def test_five_votes_recover_without_coordinator_or_publish(x):
    x.mint(); b=x.spend(); a=d.authorize(x.g,x.records,b,x.w)
    for p in x.a[:5]: p.accept(x.g,x.records,b,a)
    assert all(p.fetch(b['core']['input'])['final'] is None for p in x.a)
    for i in range(7): x.restart(x.a,i)
    r=d.recover(x.g,x.pin,b['core']['input'],x.a); assert r['record']['body']==b
    assert d.Ledger(x.g,x.pin,r['records']+[r['record']]).total==INITIAL

def test_partial_votes_fail_closed_then_retry(x):
    x.mint(); b=x.spend(); a=d.authorize(x.g,x.records,b,x.w)
    for p in x.a[:4]: p.accept(x.g,x.records,b,a)
    with pytest.raises(Reject): d.recover(x.g,x.pin,b['core']['input'],x.a)
    r=d.finalize_authorized(x.g,x.records,b,a,x.a[:5]); assert len(r['continuity'])==5

@pytest.mark.parametrize('bad',[0,1,2])
def test_faults_silence_and_forged_guard_votes(x,bad):
    x.mint(); a=x.spend(1); b=x.spend(2); prefix=list(x.records)
    r=d.finalize(x.g,prefix,a,x.w[:5],x.a[bad:])
    auth=d.authorize(x.g,prefix,b,x.w)
    forged={str(i):sign(x.gkeys[i],d.lock_msg(x.pin,b['core']['input'],d.decision(b))) for i in range(bad)}
    for p in x.a[bad:]:
        try: q=p.accept(x.g,prefix,b,auth); forged[q['slot']]=q['sig']
        except Reject: pass
    with pytest.raises(Reject): d.Ledger(x.g,x.pin,prefix+[{'body':b,'authorization':auth,'continuity':forged}])
    assert d.Ledger(x.g,x.pin,prefix+[r]).total==INITIAL

def test_third_rolled_back_guard_reproduces_double_spend(x):
    # A and B intersect in guards 2,3,4; reset exactly those three.
    x.mint(); a=x.spend(1); b=x.spend(2); prefix=list(x.records); paths=[]
    for i in (2,3,4):
        p=x.a[i]; p.close(); f=x.tmp/f'old{i}.sqlite3'; shutil.copy2(p.path/'state.sqlite3',f); paths.append(f); x.restart(x.a,i)
    r1=d.finalize_authorized(x.g,prefix,a,d.authorize(x.g,prefix,a,x.w),x.a[:5],publish=False)
    for i,f in zip((2,3,4),paths):
        p=x.a[i]; p.close(); shutil.copy2(f,p.path/'state.sqlite3'); x.restart(x.a,i)
    r2=d.finalize_authorized(x.g,prefix,b,d.authorize(x.g,prefix,b,x.w),x.a[2:],publish=False)
    assert d.Ledger(x.g,x.pin,prefix+[r1]).consumed[a['core']['input']] != d.Ledger(x.g,x.pin,prefix+[r2]).consumed[b['core']['input']]
    x.a[0].publish(x.g,prefix,r1); x.a[6].publish(x.g,prefix,r2)
    with pytest.raises(Reject,match='CONFLICT'): d.recover(x.g,x.pin,a['core']['input'],x.a)

@pytest.mark.parametrize('count',[1,2])
def test_rollback_of_at_most_two_guard_databases(x,count):
    x.mint(); a=x.spend(1); b=x.spend(2); prefix=list(x.records); snapshots=[]
    for i in range(count):
        p=x.a[i]; p.close(); f=x.tmp/f'backup{i}'; shutil.copy2(p.path/'state.sqlite3',f); snapshots.append(f); x.restart(x.a,i)
    r=d.finalize(x.g,prefix,a,x.w,x.a[:5]);
    for i,f in enumerate(snapshots):
        p=x.a[i]; p.close(); shutil.copy2(f,p.path/'state.sqlite3'); x.restart(x.a,i)
    with pytest.raises(Reject): d.finalize(x.g,prefix,b,x.w,x.a)
    assert d.Ledger(x.g,x.pin,prefix+[r]).total==INITIAL

def test_partition_4_3_safe_but_stalls(x):
    x.mint(); a=x.spend(1); b=x.spend(2)
    for body,peers in [(a,x.a[:4]),(b,x.a[4:])]:
        with pytest.raises(Reject): d.finalize(x.g,x.records,body,x.w,peers)
    with pytest.raises(Reject): d.recover(x.g,x.pin,a['core']['input'],x.a)
    # Never clear locks merely because the partition heals.
    with pytest.raises(Reject): d.finalize(x.g,x.records,a,x.w,x.a)
    with pytest.raises(Reject): d.finalize(x.g,x.records,b,x.w,x.a)

def test_independent_coin_liveness_despite_conflict(x):
    x.mint(); a=x.spend(1); b=x.spend(2)
    for body,peers in [(a,x.a[:4]),(b,x.a[4:])]:
        with pytest.raises(Reject): d.finalize(x.g,x.records,body,x.w,peers)
    c=x.spend(2,slot=1); r=d.finalize(x.g,x.records,c,x.w,x.a); assert d.Ledger(x.g,x.pin,x.records+[r]).total==INITIAL

def test_reordering_independent_payments(x):
    x.mint(); a=x.spend(3,slot=0); b=x.spend(4,slot=1); p=x.records
    r1=d.finalize(x.g,p,a,x.w,x.a); r2=d.finalize(x.g,p,b,x.w,x.a)
    l1=d.Ledger(x.g,x.pin,p+[r1,r2]); l2=d.Ledger(x.g,x.pin,p+[r2,r1]); assert l1.unspent==l2.unspent and l1.total==l2.total

def test_concurrent_conflicting_accept_single_guard(x):
    x.mint(); a=x.spend(1); b=x.spend(2); aa=d.authorize(x.g,x.records,a,x.w); ab=d.authorize(x.g,x.records,b,x.w); p=x.a[0]
    def f(t):
        try: p.accept(x.g,x.records,*t); return True
        except Reject: return False
    with ThreadPoolExecutor(2) as pool: assert sum(pool.map(f,[(a,aa),(b,ab)]))==1

def test_corrupt_signature_and_duplicate_slot(x):
    x.mint(); b=x.spend(); auth=d.authorize(x.g,x.records,b,x.w)
    bad=dict(auth); bad['0']='00'*64
    with pytest.raises(Reject): x.a[0].accept(x.g,x.records,b,bad)
    with pytest.raises(Reject): d.finalize_authorized(x.g,x.records,b,auth,[x.a[0]]*100)

def test_90_bad_identities_with_five_honest_per_role(x):
    class Bad:
        def __init__(self): self.public=pub(Ed25519PrivateKey.generate())
        def __getattr__(self,k): raise AssertionError('unadmitted peer must not be queried')
    # 86 arbitrary relay/Sybil keys, 2 faulty witnesses, 2 faulty guards.
    bad=[Bad() for _ in range(86)]; honest_w=x.w[:5]; honest_a=x.a[:5]
    class Silent:
        def __init__(self,p): self.public=p.public
        def __getattr__(self,k): return lambda *args: (_ for _ in ()).throw(TimeoutError())
    pool=bad+honest_w+honest_a+[Silent(p) for p in x.w[5:]+x.a[5:]]
    assert len({p.public for p in pool})==100
    b=x.mint_body(); r=d.finalize(x.g,[],b,pool,pool); assert d.Ledger(x.g,x.pin,[r]).total==INITIAL
    assert d.recover(x.g,x.pin,b['core']['input'],pool)['record']==r

@pytest.mark.parametrize('kind',['wrong_owner','inflation','chain','nonce','body_field'])
def test_invalid_transaction(x,kind):
    x.mint(); b=x.spend(); c=b['core']
    if kind=='wrong_owner': b=d.make_body(c,x.wallets[2])
    if kind=='inflation': c['outputs'][0]['units']+=1; b=d.make_body(c,x.wallets[0])
    if kind=='chain': c['chain']='00'*32; b=d.make_body(c,x.wallets[0])
    if kind=='nonce': c['nonce']='x'; b=d.make_body(c,x.wallets[0])
    if kind=='body_field': b['bundles']=[]
    with pytest.raises(Reject): d.authorize(x.g,x.records,b,x.w)

def test_nonce_replay(x):
    x.mint(); obj=x.coin()['id']; old=d.fresh(x.g,x.pin,x.records,obj,x.a,challenge='01'*32)
    class Replay:
        def __init__(self,p): self.public=p.public; self.r=old['responses'][str(x.a.index(p))]
        def status(self,*a): return self.r
    assert d.fresh(x.g,x.pin,x.records,obj,[Replay(p) for p in x.a],challenge='02'*32)['state']=='VERIFIED_PREFIX'

def test_wrong_domain(x):
    from omunta_legacy.codec import msg
    x.mint(); b=x.spend(); obj=b['core']['input']; a={str(i):sign(k,msg('authorize',x.pin,obj,d.decision(b))) for i,k in enumerate(x.keys)}
    with pytest.raises(Reject): x.a[0].accept(x.g,x.records,b,a)

def test_published_proof_recovery_from_one_peer(x):
    x.mint(); b=x.spend(); r=d.finalize(x.g,x.records,b,x.w,x.a)
    assert d.recover(x.g,x.pin,b['core']['input'],x.a[:1])['record']==r

def test_guard_groups_and_wrong_group(x,tmp_path):
    l=Lab(tmp_path/'multigroup',2)
    try:
        b=l.mint_body(); obj=b['core']['input']; group=l.group(obj); wrong=[p for p in l.a if p not in group]; a=d.authorize(l.g,[],b,l.w)
        with pytest.raises(Reject): wrong[0].accept(l.g,[],b,a)
        with pytest.raises(Reject): d.finalize_authorized(l.g,[],b,a,wrong)
        r=d.finalize_authorized(l.g,[],b,a,group); assert d.Ledger(l.g,l.pin,[r]).total==INITIAL
    finally: l.close()

def test_tap_rotation_and_old_roster_inadequate(x):
    x.mint(); s=x.coin(); k=Ed25519PrivateKey.generate(); candidate=pub(k); i=0
    proof=[{'keys':[pub(w),candidate],'sigs':[sign(w,edge(x.pin,s['id'],i,candidate,pub(w),candidate))]} for w in x.keys[:5]]
    body=d.make_body(d.make_core(x.g,s,'handoff',replacement={'slot':i,'candidate':candidate,'proof':proof,'payout':None}))
    r=d.finalize(x.g,x.records,body,x.w,x.a); x.records.append(r)
    new=next(t for t in x.ledger().unspent.values() if t.get('owner')==s['owner']); assert new['roster'][0]==candidate
    p=x.tmp/'new'; provision(p,x.pin,'witness',k); w=Node(p,clock=lambda:x.now)
    try:
        b=x.spend(1); assert b['core']['input']==new['id']; a=d.authorize(x.g,x.records,b,[w]+x.w[1:5]); assert len(a)==5
        with pytest.raises(Reject): d.authorize(x.g,x.records,b,x.w[:5])
        assert d.finalize_authorized(x.g,x.records,b,a,x.a)['body']==b
    finally: w.close()

def test_missing_db_no_reset(x):
    p=x.a[0]; p.close(); (p.path/'state.sqlite3').unlink()
    with pytest.raises(Reject): Node(p.path)

def test_old_pin_wrong_network(x):
    g=d.genesis(x.g['base']['roster'],x.g['base']['payouts'],x.g['guard_groups'],start_unix=x.now)
    with pytest.raises(Reject): x.a[0].accept(g,[],d.make_body(d.make_core(g,d.validate_genesis(g,H(g)),'mint')), {})

def test_history_merge_and_persistent_client(x):
    from omunta_legacy.dsce_history import History
    x.mint(); a=x.spend(3,slot=0); b=x.spend(4,slot=1); p=x.records
    r1=d.finalize(x.g,p,a,x.w,x.a); r2=d.finalize(x.g,p,b,x.w,x.a)
    h1=p+[r1]; h2=p+[r2]; expected=d.merge_histories(x.g,x.pin,h1,h2)
    assert expected==d.merge_histories(x.g,x.pin,h2,h1)
    h=History(x.tmp/'client-history',x.g,x.pin)
    try: h.add(h1); assert h.add(p)==h1; assert h.add(h2)==expected
    finally: h.close()
    h=History(x.tmp/'client-history',x.g,x.pin)
    try: assert h.records==expected; assert h.add([])==expected
    finally: h.close()

def test_bootstrap_90_malicious_relays(x):
    import copy
    x.mint(); b=x.spend(); r=d.finalize(x.g,x.records,b,x.w,x.a); latest=x.records+[r]; forged=copy.deepcopy(latest); forged[-1]['continuity']['0']='00'*64
    relays=[{'genesis':x.g,'records':forged}]*60+[{'genesis':x.g,'records':x.records}]*30+[{'genesis':x.g,'records':latest}]*10
    q=d.bootstrap(x.g,x.pin,[],relays)
    assert q['state']=='VERIFIED_PREFIX' and q['invalid_prefixes']==60 and q['valid_prefixes']==40 and q['records']==latest
    # An eclipse of the ten honest peers cannot imply freshness.
    q=d.bootstrap(x.g,x.pin,[],relays[:90]); assert q['records']==x.records and q['state']=='VERIFIED_PREFIX'
    assert d.fresh(x.g,x.pin,q['records'],b['core']['input'],[])['state']=='VERIFIED_PREFIX'

def test_cumulative_key_compromise_forks_and_client_detects(x):
    # Three guard keys copied at different times can be used without access to their live DBs.
    # Two remaining groups of honest signers still produce conflicting certificates.
    from omunta_legacy.dsce_history import History
    x.mint(); p=x.records; a=x.spend(1); b=x.spend(2); aa=d.authorize(x.g,p,a,x.w); ab=d.authorize(x.g,p,b,x.w)
    r1=d.finalize_authorized(x.g,p,a,aa,x.a[:5],publish=False)
    sigs={str(i):sign(x.gkeys[i],d.lock_msg(x.pin,b['core']['input'],d.decision(b))) for i in (2,3,4)}
    for guard in x.a[5:]:
        v=guard.accept(x.g,p,b,ab); sigs[v['slot']]=v['sig']
    r2={'body':b,'authorization':ab,'continuity':sigs}
    assert d.Ledger(x.g,x.pin,p+[r2]).total==INITIAL
    h=History(x.tmp/'client-history',x.g,x.pin)
    try:
        h.add(p+[r1])
        with pytest.raises(Reject,match='CONFLICT'): h.add(p+[r2])
        assert h.records==p+[r1]
        with pytest.raises(Reject,match='CONFLICT'): d.bootstrap(x.g,x.pin,h.records,[{'genesis':x.g,'records':p+[r2]}])
    finally: h.close()

def test_restore_guard_then_repair_from_replicated_certificate(x):
    x.mint(); p=x.records; a=x.spend(1); b=x.spend(2); f=x.tmp/'before'; guard=x.a[0]; guard.close(); shutil.copy2(guard.path/'state.sqlite3',f); x.restart(x.a,0)
    r=d.finalize(x.g,p,a,x.w,x.a)
    x.a[0].close(); shutil.copy2(f,x.a[0].path/'state.sqlite3'); x.restart(x.a,0)
    # Repair from other peers' signed proof, never by trusting their stated balance.
    recovered=d.recover(x.g,x.pin,a['core']['input'],x.a[1:]); x.a[0].publish(x.g,recovered['records'],recovered['record'])
    with pytest.raises(Reject): x.a[0].accept(x.g,p,b,d.authorize(x.g,p,b,x.w))
    assert d.recover(x.g,x.pin,a['core']['input'],x.a[:1])['record']['body']==r['body']

def test_observer_final_does_not_unlock_losing_local_vote(x):
    x.mint(); p=x.records; a=x.spend(1); b=x.spend(2); aa=d.authorize(x.g,p,a,x.w); ab=d.authorize(x.g,p,b,x.w)
    x.a[0].accept(x.g,p,b,ab)
    r=d.finalize_authorized(x.g,p,a,aa,x.a[1:],publish=False)
    x.a[0].publish(x.g,p,r)
    for body,auth in [(a,aa),(b,ab)]:
        with pytest.raises(Reject): x.a[0].accept(x.g,p,body,auth)
    f=x.a[0].fetch(a['core']['input']); assert f['vote']['body']==b and f['final']['record']==r
    assert d.recover(x.g,x.pin,a['core']['input'],x.a[:1])['record']['body']==r['body']

@pytest.mark.parametrize('point',['before_commit','after_commit'])
def test_actual_process_death_at_signature_release(x,point):
    import sys, subprocess
    from omunta_legacy.codec import encode
    x.mint(); b=x.spend(); a=d.authorize(x.g,x.records,b,x.w); obj=b['core']['input']; path=x.a[0].path; x.a[0].close()
    req=x.tmp/'request.json'; req.write_bytes(encode({'g':x.g,'records':x.records,'body':b,'authorization':a,'now':x.now}))
    env=os.environ.copy(); env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('dsce_crash_worker.py')),str(path),str(req),point],env=env,timeout=20,capture_output=True)
    assert result.returncode==73,result.stderr
    n=x.restart(x.a,0); evidence=n.fetch(obj)['vote']
    assert (evidence is not None)==(point=='after_commit')
    r=n.accept(x.g,x.records,b,a); assert verify(n.public,d.lock_msg(x.pin,obj,d.decision(b)),r['sig'])
    if evidence: assert r['sig']==evidence['sig']
    other=x.spend(2)
    with pytest.raises(Reject): n.accept(x.g,x.records,other,d.authorize(x.g,x.records,other,x.w))

def test_reconstruct_exact_pending_decision_with_two_lost_original_votes(x):
    x.mint(); b=x.spend(); obj=b['core']['input']; value=d.decision(b); a=d.authorize(x.g,x.records,b,x.w)
    # Five votes existed, but two original signers are now unreachable. No final
    # aggregate was distributed. Three original votes + two other guards remain.
    for p in x.a[:5]: p.accept(x.g,x.records,b,a)
    reachable=x.a[2:]
    with pytest.raises(Reject): d.recover(x.g,x.pin,obj,reachable)
    with pytest.raises(Reject): d.resume_from_votes(x.g,x.pin,obj,'00'*32,reachable)
    f=d.resume_from_votes(x.g,x.pin,obj,value,reachable)
    assert f['record']['body']==b and len(f['record']['continuity'])==5
    assert d.Ledger(x.g,x.pin,f['records']+[f['record']]).total==INITIAL

def test_mint_handoff_preserves_epoch_and_time(x):
    x.mint(); s=next(s for s in x.ledger().unspent.values() if s['kind']=='mint'); candidate=pub(Ed25519PrivateKey.generate()); payout=pub(Ed25519PrivateKey.generate()); slot=0
    proof=[{'keys':[pub(w),candidate],'sigs':[sign(w,edge(x.pin,s['id'],slot,candidate,pub(w),candidate))]} for w in x.keys[:5]]
    b=d.make_body(d.make_core(x.g,s,'mint_handoff',replacement={'slot':slot,'candidate':candidate,'proof':proof,'payout':payout})); r=d.finalize(x.g,x.records,b,x.w,x.a); x.records.append(r)
    n=next(s for s in x.ledger().unspent.values() if s['kind']=='mint'); assert n['epoch']==s['epoch']==1 and x.ledger().total==INITIAL and n['payouts'][0]==payout
    b=x.mint_body(); a={str(i):sign(x.keys[i],d.auth_msg(x.pin,b['core']['input'],d.decision(b))) for i in range(1,7)}
    with pytest.raises(Reject): d.finalize_authorized(x.g,x.records,b,a,x.a)
    x.now+=300; r=d.finalize_authorized(x.g,x.records,b,a,x.a); assert d.Ledger(x.g,x.pin,x.records+[r]).total==2*INITIAL
