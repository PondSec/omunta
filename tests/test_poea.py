import copy
import random
from concurrent.futures import ThreadPoolExecutor
import pytest
from omunta_legacy import poea as P, poea_gossip as G, pq, policy, regional_quorum as A, hybrid_quorum as H
from omunta_legacy.codec import H as digest, Reject

NOW=1_000_000

@pytest.fixture(scope='module')
def committee():
    pairs=[pq.keypair() for _ in range(7)]
    p=A.policy(0,[A.region('r0',[pk for pk,_ in pairs])]); ss={A.key_id(pk):sk for pk,sk in pairs}
    return p,ss

@pytest.fixture
def lab(committee):
    p,ss=committee; g=P.genesis(p,NOW,lock_rounds=3); l=P.Ledger(g,digest(g),now=NOW)
    return l,ss

def current_time(l):return l.g['start_unix']+l.book.epoch*policy.ROUND_SECONDS

def receipts(l,ss,keys=None):return [P.service_receipt(ss[k],l) for k in (sorted(ss) if keys is None else keys) if l.authorized(k)]

def record(l,ss,body,keys=None):
    pr=P.proposal(l,body)
    return {'step':l.state.step,'body':body,'votes':[H.vote(ss[k],l.state,pr) for k in (sorted(ss) if keys is None else keys)]}

def commit(l,ss,body,keys=None):
    r=record(l,ss,body,keys); l.apply(r,now=current_time(l));return r

def mint(l,ss,keys=None,proofs=()):
    rs=receipts(l,ss,keys); return commit(l,ss,P.action(l,'mint',rs,proofs),[k for k in sorted(ss) if l.authorized(k)])

def make_proof(l,ss,key=None,step=None):
    k=sorted(ss)[0] if key is None else key; step=l.state.step if step is None else step; s=l.parents[step]
    a,b=H.proposal(s,'aa'*32),H.proposal(s,'bb'*32)
    av,bv=H.vote(ss[k],s,a),H.vote(ss[k],s,b)
    return P.evidence(step,a,av,b,bv)

def test_exact_lock_and_release(lab):
    l,ss=lab; k=sorted(ss)[0]
    mint(l,ss); first=l.book.locked[k]; assert first==l.book.earned[k]*46//100
    assert l.book.summary()['issued_atoms']==20*policy.ATOMS
    for _ in range(2):mint(l,ss)
    before=l.book.available[k]; earned=l.book.earned[k]
    mint(l,ss)
    delta=l.book.earned[k]-earned; newhold=l.book.earned[k]*46//100-earned*46//100
    assert l.book.available[k]-before==first+delta-newhold
    assert sum(l.book.locked.values())+sum(l.book.available.values())==l.book.issued

def test_default_period_and_full_reserve():
    assert P.LOCK_ROUNDS==51840
    p=P.Book(['a','b','c','d'],P.LOCK_ROUNDS)
    for _ in range(P.LOCK_ROUNDS):p.mint(set(p.keys))
    assert p.issued==20*policy.ATOMS*P.LOCK_ROUNDS
    assert sum(p.locked.values())==476_928*policy.ATOMS
    assert sum(p.available.values())==559_872*policy.ATOMS
    b=p.locked['a']; p.slash('a'); assert p.burned==b
    for _ in range(10):p.mint({'b','c','d'})
    assert p.locked['a']==0 and p.penalty['a']==b

def test_partial_participation_no_redistribution(lab):
    l,ss=lab; k=sorted(ss)[0]; selected=sorted(ss)[1:]
    mint(l,ss,selected); assert l.book.issued==policy.reward(0)-P.allocation(0,sorted(ss))[k]
    assert l.book.earned[k]==0 and l.book.summary()['unissued_atoms']>0
    assert not l.book.banned

def test_slash_all_unreleased_no_free_confiscation(lab):
    l,ss=lab; k=sorted(ss)[0];mint(l,ss);mint(l,ss)
    locked,available=l.book.locked[k],l.book.available[k]
    proof=make_proof(l,ss,k,0)
    commit(l,ss,P.action(l,'discipline',proofs=[proof]))
    assert l.book.penalty[k]==locked and l.book.burned==locked
    assert l.book.available[k]==available and l.book.locked[k]==0 and not l.authorized(k)
    for _ in range(4):mint(l,ss)
    assert l.book.available[k]==available and l.book.locked[k]==0
    assert P.verify_evidence(l,proof)[0]==k # historical proof remains valid

def test_evidence_priority_at_maturity(lab):
    l,ss=lab;k=sorted(ss)[0]
    for _ in range(3):mint(l,ss)
    held=l.book.locked[k];free=l.book.available[k]
    mint(l,ss,sorted(ss)[1:],proofs=[make_proof(l,ss,k,0)])
    assert l.book.penalty[k]==held and l.book.available[k]==free

def test_already_released_not_clawed_back(lab):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss,[k]);first=l.book.locked[k]
    for _ in range(3):mint(l,ss,[])
    assert l.book.locked[k]==0 and first>0
    commit(l,ss,P.action(l,'discipline',proofs=[make_proof(l,ss,k,0)]))
    assert l.book.penalty[k]==0 and not l.authorized(k)

def test_duplicate_proof_and_replay(lab):
    l,ss=lab; p=make_proof(l,ss)
    with pytest.raises(Reject):l.validate(P.action(l,'discipline',proofs=[p,p]),now=NOW)
    commit(l,ss,P.action(l,'discipline',proofs=[p]))
    with pytest.raises(Reject):l.validate(P.action(l,'discipline',proofs=[p]),now=NOW)

def test_revoked_signature_rejected_even_with_other_valid_signatures(lab):
    l,ss=lab;k=sorted(ss)[0];commit(l,ss,P.action(l,'discipline',proofs=[make_proof(l,ss,k)]))
    body=P.action(l,'mint',receipts(l,ss))
    with pytest.raises(Reject):l.apply(record(l,ss,body),now=NOW)
    commit(l,ss,body,sorted(ss)[1:]); assert l.book.earned[k]==0

def test_three_bans_stop_not_lower_threshold(lab):
    l,ss=lab;keys=sorted(ss);commit(l,ss,P.action(l,'discipline',proofs=[make_proof(l,ss,k) for k in keys[:3]]))
    with pytest.raises(Reject):commit(l,ss,P.action(l,'mint',receipts(l,ss)),keys[3:])
    assert H.flat_floor(l.state.policy)==5 and l.book.epoch==0

def test_same_message_not_fraud(lab):
    l,ss=lab;k=sorted(ss)[0];s=l.state;pr=H.proposal(s,'aa'*32)
    ev=P.evidence(0,pr,H.vote(ss[k],s,pr),pr,H.vote(ss[k],s,pr))
    with pytest.raises(Reject):P.verify_evidence(l,ev)

def test_two_signers_not_fraud(lab):
    l,ss=lab; k,j=sorted(ss)[:2];s=l.state;a,b=H.proposal(s,'aa'*32),H.proposal(s,'bb'*32)
    with pytest.raises(Reject):P.verify_evidence(l,P.evidence(0,a,H.vote(ss[k],s,a),b,H.vote(ss[j],s,b)))

@pytest.mark.parametrize('which',['signature','payload','unknown-step','foreign-chain','role','different-step'])
def test_bad_proofs(lab,which):
    l,ss=lab;k=sorted(ss)[0];ev=make_proof(l,ss,k)
    if which=='signature':ev['first']['vote']['sig']='00'*pq.SIG_BYTES
    elif which=='payload':ev['first']['proposal']['payload']='cc'*32
    elif which=='unknown-step':ev['step']=999
    elif which=='foreign-chain':
        g=P.genesis(l.state.policy,NOW+1,3); foreign=P.Ledger(g,digest(g),now=NOW+1);ev=make_proof(foreign,ss,k)
    elif which=='role':ev['first']['proposal']['kind']='rotate'
    elif which=='different-step':
        mint(l,ss);pr=H.proposal(l.state,'bb'*32);ev['second']={'proposal':pr,'vote':H.vote(ss[k],l.state,pr)}
    with pytest.raises(Reject):P.verify_evidence(l,ev)

def test_gossip_cannot_change_consensus_locally(tmp_path,lab):
    l,ss=lab; k=sorted(ss)[0];pool=G.EvidencePool(tmp_path/'p',l)
    try:
        pool.add(make_proof(l,ss,k)); assert pool.quarantined(k) and l.authorized(k)
        # Valid records must not become invalid based on asynchronous gossip.
        mint(l,ss); assert l.book.earned[k]>0
    finally:pool.close()

def test_gossip_dedup_observation_restart(tmp_path,lab):
    l,ss=lab;ev=make_proof(l,ss);k=ev['first']['vote']['key'];f=tmp_path/'p'
    pool=G.EvidencePool(f,l)
    try:
        a,b=ev['first'],ev['second'];assert not pool.observe(0,a['proposal'],a['vote'])
        assert not pool.observe(0,a['proposal'],a['vote']);assert pool.observe(0,b['proposal'],b['vote'])
        assert not pool.add(ev) and pool.inventory()==[k]
    finally:pool.close()
    pool=G.EvidencePool(f,l)
    try:assert pool.quarantined(k) and len(pool.pending())==1
    finally:pool.close()

def test_gossip_mismatched_inventory(tmp_path,lab):
    l,ss=lab;pool=G.EvidencePool(tmp_path/'p',l)
    try:
        with pytest.raises(Reject):pool.add(make_proof(l,ss),expected=sorted(ss)[1])
        assert not pool.inventory()
    finally:pool.close()

def test_durable_sign_once_and_stale(tmp_path,lab):
    l,ss=lab;k=sorted(ss)[0];f=tmp_path/'s';a=P.action(l,'mint',receipts(l,ss));b=P.action(l,'mint',[])
    s=P.DurableSigner(f,ss[k],l.pin);v=s.vote(l,a,now=NOW);s.close()
    s=P.DurableSigner(f,ss[k],l.pin)
    try:
        assert s.vote(l,a,now=NOW)==v
        with pytest.raises(Reject):s.vote(l,b,now=NOW)
        old=P.Ledger(l.g,l.pin,now=NOW);commit(l,ss,a)
        s.vote(l,P.action(l,'mint',[]),now=current_time(l))
        with pytest.raises(Reject):s.vote(old,a,now=NOW)
    finally:s.close()

def test_concurrent_signers_same_database(tmp_path,lab):
    l,ss=lab;k=sorted(ss)[0];f=tmp_path/'s';a=P.action(l,'mint',receipts(l,ss));b=P.action(l,'mint',[])
    s1=P.DurableSigner(f,ss[k],l.pin);s2=P.DurableSigner(f,ss[k],l.pin)
    def go(s,body):
        try:s.vote(l,body,now=NOW);return True
        except Reject:return False
    try:
        with ThreadPoolExecutor(2) as ex: results=list(ex.map(lambda pair:go(*pair),[(s1,a),(s2,b)]))
        assert sum(results)==1
    finally:s1.close();s2.close()

def test_local_signing_veto(tmp_path,lab):
    l,ss=lab;k,j=sorted(ss)[:2];proof=make_proof(l,ss,k);pool=G.EvidencePool(tmp_path/'p',l);pool.add(proof)
    s=P.DurableSigner(tmp_path/'s',ss[j],l.pin);bad=P.DurableSigner(tmp_path/'bad',ss[k],l.pin)
    try:
        with pytest.raises(Reject):s.vote(l,P.action(l,'mint',receipts(l,ss)),now=NOW,pool=pool)
        with pytest.raises(Reject):bad.vote(l,P.action(l,'discipline',proofs=[proof]),now=NOW,pool=pool)
        assert s.vote(l,P.action(l,'discipline',proofs=[proof]),now=NOW,pool=pool)['key']==j
    finally:s.close();bad.close();pool.close()

@pytest.mark.parametrize('which',['duplicate','bad-signature','not-authorized','wrong-round','early','wrong-parent','wrong-genesis','bool-epoch'])
def test_bad_rewards(lab,which):
    l,ss=lab;k=sorted(ss)[0];b=P.action(l,'mint',receipts(l,ss));now=NOW
    if which=='duplicate':b['receipts'][1]=copy.deepcopy(b['receipts'][0])
    elif which=='bad-signature':b['receipts'][0]['sig']='00'*pq.SIG_BYTES
    elif which=='not-authorized':b['receipts'][0]['key']='12'*32
    elif which=='wrong-round':b['epoch']=1
    elif which=='early':now=NOW-1
    elif which=='wrong-parent':mint(l,ss); b['epoch']=l.book.epoch;now=current_time(l)
    elif which=='wrong-genesis':
        g=P.genesis(l.state.policy,NOW+1,3);other=P.Ledger(g,digest(g),now=NOW+1);b=P.action(other,'mint',receipts(other,ss))
    else:b['epoch']=False
    with pytest.raises(Reject):l.validate(b,now=now)

def test_receipt_not_commit_and_cert_not_receipt(lab):
    l,ss=lab;k=sorted(ss)[0];b=P.action(l,'mint',receipts(l,ss));pr=P.proposal(l,b)
    b['receipts'][0]=H.vote(ss[k],l.state,pr)
    with pytest.raises(Reject):l.validate(b,now=NOW)
    r=record(l,ss,P.action(l,'mint',receipts(l,ss)));r['votes'][0]=r['body']['receipts'][0]
    with pytest.raises(Reject):l.apply(r,now=NOW)

def test_genesis_policy_cannot_be_changed(lab):
    l,_=lab;g=copy.deepcopy(l.g);g['reserve_percent']=0
    with pytest.raises(Reject):P.Ledger(g,digest(g),now=NOW)
    g=copy.deepcopy(l.g);g['lock_rounds']=1
    with pytest.raises(Reject):P.Ledger(g,l.pin,now=NOW)

def test_atomic_reject_bad_cert(lab):
    l,ss=lab;mint(l,ss);before=l.book.summary();head=l.state.head
    body=P.action(l,'discipline',proofs=[make_proof(l,ss)])
    with pytest.raises(Reject):l.apply(record(l,ss,body,sorted(ss)[:4]),now=current_time(l))
    assert l.state.head==head and l.book.summary()==before

def test_store_restart_and_conflict_freeze(tmp_path,lab):
    l,ss=lab;f=tmp_path/'store';st=P.Store(f,l.g,l.pin,now=NOW)
    a=record(l,ss,P.action(l,'mint',receipts(l,ss)));b=record(l,ss,P.action(l,'mint',[]))
    try:
        assert st.add(a,now=NOW);assert not st.add(a,now=NOW)
        assert not st.add(b,now=NOW) and st.ledger.frozen
        assert st.get(0)==a
    finally:st.close()
    st=P.Store(f,l.g,l.pin,now=NOW)
    try:
        assert st.ledger.frozen and st.ledger.book.issued==20*policy.ATOMS
        with pytest.raises(Reject):st.add(a,now=NOW)
    finally:st.close()

def test_no_free_reward_from_replay(lab):
    l,ss=lab; r=mint(l,ss); total=l.book.issued
    with pytest.raises(Reject):l.apply(r,now=current_time(l))
    assert l.book.issued==total

def test_halving_rounding_and_zero_reward():
    keys=['a','b','c','d','e','f','g']
    for e in [0,1,policy.HALVING-1,policy.HALVING,30*policy.HALVING,31*policy.HALVING]:
        a=P.allocation(e,keys); assert sum(a.values())==policy.reward(e) and max(a.values())-min(a.values())<=1
    # Fractional atoms are carried across rounds, not newly minted.
    b=P.Book(keys,1);b.epoch=30*policy.HALVING
    for _ in range(100):b.mint(set(keys))
    assert sum(b.available.values())+sum(b.locked.values())==100

def test_random_accounting_against_independent_tranche_oracle():
    rng=random.Random(9217);keys=list('abcdefg');b=P.Book(keys,13);earned=dict.fromkeys(keys,0);avail=dict.fromkeys(keys,0);tranches=[];pen=dict.fromkeys(keys,0);banned=set()
    for epoch in range(1500):
        if rng.random()<.008 and len(banned)<6:
            k=rng.choice(sorted(set(keys)-banned));banned.add(k);pen[k]=sum(n for at,j,n in tranches if j==k);tranches=[t for t in tranches if t[1]!=k];b.slash(k)
        active={k for k in keys if k not in banned and rng.random()<.7}
        for at,k,n in tranches:
            if at==epoch:avail[k]+=n
        tranches=[t for t in tranches if t[0]>epoch]
        for k in active:
            a=P.allocation(epoch,keys)[k];before=earned[k];earned[k]+=a;w=earned[k]*46//100-before*46//100;avail[k]+=a-w
            if w:tranches.append((epoch+13,k,w))
        b.mint(active)
        assert b.earned==earned and b.available==avail and b.penalty==pen
        assert all(b.locked[k]==sum(n for _,j,n in tranches if k==j) for k in keys)


def test_real_tcp_multihop_and_certified_exclusion(tmp_path,lab):
    l,ss=lab; stores=[];pools=[];nodes=[];now=[NOW]
    try:
        for i in range(7):
            st=P.Store(tmp_path/f'st{i}',l.g,l.pin,now=NOW);stores.append(st);pool=G.EvidencePool(tmp_path/f'p{i}',st.ledger);pools.append(pool);nodes.append(G.Gossip(pool,store=st,clock=lambda:now[0]))
        r=record(l,ss,P.action(l,'mint',receipts(l,ss)));stores[0].add(r,now=NOW)
        for i in range(1,7): assert nodes[i].sync_records([nodes[i-1].address])==1
        k=sorted(ss)[0];proof=make_proof(stores[0].ledger,ss,k,0);pools[0].add(proof)
        # Until the partition heals, the far end has no reason to ban anyone.
        for i in range(1,4):assert nodes[i].sync_once([nodes[i-1].address])==1
        assert not pools[6].quarantined(k) and stores[3].ledger.authorized(k)
        for i in range(4,7):assert nodes[i].sync_once([nodes[i-1].address])==1
        assert all(p.quarantined(k) for p in pools)
        assert all(s.ledger.authorized(k) for s in stores)
        src=stores[0].ledger;body=P.action(src,'discipline',proofs=[proof]);r=record(src,ss,body,sorted(ss)[1:]);stores[0].add(r,now=NOW)
        for i in range(1,7):assert nodes[i].sync_records([nodes[i-1].address])==1
        assert all(not s.ledger.authorized(k) and s.ledger.book.penalty[k]>0 for s in stores)
        assert len({s.ledger.state.head for s in stores})==1
        assert sum(n.sync_once([nodes[(i-1)%7].address]) for i,n in enumerate(nodes))==0
    finally:
        for n in nodes:n.close()
        for p in pools:p.close()
        for s in stores:s.close()

@pytest.mark.parametrize('sizes',[[31],[7,7,7,7],[20,20,20,20,20]])
def test_real_pq_larger_regions(sizes):
    pairs=[[pq.keypair() for _ in range(n)] for n in sizes]
    p=A.policy(0,[A.region(f'r{i}',[pk for pk,_ in ps]) for i,ps in enumerate(pairs)])
    ss={A.key_id(pk):sk for ps in pairs for pk,sk in ps}; g=P.genesis(p,NOW,2)
    l=P.Ledger(g,digest(g),now=NOW); mint(l,ss)
    k=sorted(ss)[0]; proof=make_proof(l,ss,k,0)
    commit(l,ss,P.action(l,'discipline',proofs=[proof]),[j for j in sorted(ss) if j!=k]);mint(l,ss)
    assert l.book.penalty[k]>0 and l.book.summary()['issued_atoms']<l.book.summary()['scheduled_atoms']
    assert l.book.invariant() is None


def test_gossip_1500_replays_and_mutations(tmp_path,lab):
    l,ss=lab;pool=G.EvidencePool(tmp_path/'p',l);ev=make_proof(l,ss);rng=random.Random(23)
    try:
        assert pool.add(ev)
        for _ in range(1500):assert not pool.add(ev)
        for _ in range(1500):
            v=copy.deepcopy(ev);s=v['second']['vote']['sig'];i=rng.randrange(len(s));v['second']['vote']['sig']=s[:i]+('1' if s[i]=='0' else '0')+s[i+1:]
            with pytest.raises(Reject):pool.add(v)
        assert len(pool.inventory())==1
    finally:pool.close()


def test_bad_inventory_cannot_quarantine(tmp_path,lab,monkeypatch):
    l,ss=lab;pool=G.EvidencePool(tmp_path/'p',l);node=G.Gossip(pool)
    keys=sorted(ss);ev=make_proof(l,ss,keys[-1]); calls=[]
    def request(endpoint,op,key=None):
        calls.append((endpoint,op,key))
        if endpoint==('127.0.0.1',2):return [keys[-1]] if op=='inventory' else ev
        if op=='inventory':return keys[:6]+['99'*32]
        return {'bogus':True}
    try:
        monkeypatch.setattr(node,'request',request)
        assert node.sync_once([('127.0.0.1',1),('127.0.0.1',2)])==1
        assert sum(c[0][1]==1 and c[1]=='get' for c in calls)<=G.PER_PEER_FETCH
        assert pool.inventory()==[keys[-1]]
    finally:node.close();pool.close()


def test_store_rejects_false_fork_hint(tmp_path,lab):
    l,ss=lab;f=tmp_path/'store';st=P.Store(f,l.g,l.pin,now=NOW);a=record(l,ss,P.action(l,'mint',receipts(l,ss)));b=record(l,ss,P.action(l,'mint',[]),sorted(ss)[:4])
    try:
        st.add(a,now=NOW)
        with pytest.raises(Reject):st.add(b,now=NOW)
        assert not st.ledger.frozen
    finally:st.close()


def test_late_proof_no_guaranteed_loss_after_reserve_exit(lab):
    l,ss=lab; k=sorted(ss)[0];mint(l,ss,[k])
    for _ in range(3):mint(l,ss,[])
    # Even though the key is convicted, a late proof cannot recover free money.
    commit(l,ss,P.action(l,'discipline',proofs=[make_proof(l,ss,k,0)]))
    assert not l.authorized(k) and l.book.burned==0


def test_host_snapshot_counterexample(tmp_path,lab):
    l,ss=lab; k=sorted(ss)[0];a=P.action(l,'mint',receipts(l,ss));b=P.action(l,'mint',[])
    # Two independent databases model cloning an exportable key/old journal.
    s1=P.DurableSigner(tmp_path/'clone1',ss[k],l.pin);s2=P.DurableSigner(tmp_path/'clone2',ss[k],l.pin)
    try:
        va=s1.vote(l,a,now=NOW);vb=s2.vote(l,b,now=NOW)
        proof=P.evidence(0,P.proposal(l,a),va,P.proposal(l,b),vb)
        assert P.verify_evidence(l,proof)[0]==k
    finally:s1.close();s2.close()


def test_automatic_polling_and_restart(tmp_path,lab):
    import time
    l,ss=lab; st=[P.Store(tmp_path/f'st{i}',l.g,l.pin,now=NOW) for i in range(3)];pools=[G.EvidencePool(tmp_path/f'p{i}',s.ledger) for i,s in enumerate(st)]
    nodes=[G.Gossip(p,store=s,clock=lambda:NOW) for p,s in zip(pools,st)]
    try:
        r=record(l,ss,P.action(l,'mint',receipts(l,ss)));st[0].add(r,now=NOW)
        k=sorted(ss)[0];pools[0].add(make_proof(st[0].ledger,ss,k,0))
        nodes[1].start_polling([nodes[0].address],.05);nodes[2].start_polling([nodes[1].address],.05)
        deadline=time.monotonic()+5
        # A step-zero proof can arrive before the first certified record.
        while time.monotonic() < deadline:
            if pools[2].quarantined(k) and st[2].ledger.state.step == 1:
                break
            time.sleep(.03)
        assert pools[2].quarantined(k) and st[2].ledger.state.step==1
        nodes[2].close();nodes[2]=None;pools[2].close();pools[2]=None;st[2].close();st[2]=None
        st[2]=P.Store(tmp_path/'st2',l.g,l.pin,now=NOW);pools[2]=G.EvidencePool(tmp_path/'p2',st[2].ledger)
        assert pools[2].quarantined(k) and st[2].ledger.state.step==1
    finally:
        for n in nodes:
            if n is not None:n.close()
        for p in pools:
            if p is not None:p.close()
        for s in st:
            if s is not None:s.close()


def test_valid_conflict_detected_by_tcp(tmp_path,lab):
    l,ss=lab;st=[P.Store(tmp_path/f'st{i}',l.g,l.pin,now=NOW) for i in range(2)];pools=[G.EvidencePool(tmp_path/f'p{i}',s.ledger) for i,s in enumerate(st)];nodes=[G.Gossip(p,store=s,clock=lambda:NOW) for p,s in zip(pools,st)]
    try:
        st[0].add(record(l,ss,P.action(l,'mint',receipts(l,ss))),now=NOW)
        st[1].add(record(l,ss,P.action(l,'mint',[])),now=NOW)
        assert nodes[0].sync_records([nodes[1].address])==0 and st[0].ledger.frozen
        assert st[0].ledger.book.issued>0
    finally:
        for n in nodes:n.close()
        for p in pools:p.close()
        for s in st:s.close()
