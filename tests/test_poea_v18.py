"""v18 signed transitions, adversarial scenarios and conservation."""
import copy
import random
import pytest
from omunta_legacy import poea_v18 as V, poea_v18_network as N, poea as P, pq, policy, regional_quorum as A, hybrid_quorum as H
from omunta_legacy.codec import H as digest, Reject
NOW=1_000_000

@pytest.fixture(scope='module')
def committee():
    pairs=[pq.keypair() for _ in range(7)]
    return A.policy(0,[A.region('r0',[pk for pk,_ in pairs])]),{A.key_id(pk):sk for pk,sk in pairs}

@pytest.fixture
def lab(committee):
    p,ss=committee; g=V.genesis(p,NOW,lock_rounds=3,probation_rounds=3,recycle_rounds=4,min_reserve=1)
    return V.Ledger(g,digest(g),now=NOW),dict(ss)

def now(l): return NOW+l.book.epoch*policy.ROUND_SECONDS

def record(l,ss,body,keys=None,readykeys=None):
    b,_,_,nxt,_=l.prepare(body,now=now(l)); pr=V.proposal(l,body)
    ks=[k for k in sorted(ss) if l.authorized(k)] if keys is None else keys
    r=dict(step=l.state.step,body=body,votes=[H.vote(ss[k],l.state,pr) for k in ks],ready=None)
    if nxt:
        ks=[k for k in sorted(ss) if k in nxt.index and b.authorized(k)] if readykeys is None else readykeys
        r['ready']=[H.vote(ss[k],l.state,V.ready_proposal(l,body,nxt),'ready',nxt) for k in ks]
    return r

def commit(l,ss,body,**kw):
    r=record(l,ss,body,**kw); l.apply(r,now=now(l)); l.book.audit(); return r

def mint(l,ss,keys=None,proofs=()):
    excluded={V.evidence(l,p)[0] for p in proofs}
    ks=sorted(ss) if keys is None else keys
    rs=[V.receipt(l,ss[k]) for k in ks if l.book.eligible(k) and l.book.key_owner[k] not in excluded]
    return commit(l,ss,V.action(l,'mint',receipts=rs,proofs=proofs))

def proof(l,ss,key,step=None):
    step=l.state.step if step is None else step; s=l.parents[step]; a,b=H.proposal(s,'aa'*32),H.proposal(s,'bb'*32)
    return P.evidence(step,a,H.vote(ss[key],s,a),b,H.vote(ss[key],s,b))

def candidate(l,ss,seat):
    pk,sk=pq.keypair(); k=A.key_id(pk); ss[k]=sk
    commit(l,ss,V.action(l,'nominate',change=V.nomination(l,seat,sk)));return k

def rotate(l,ss,op):
    pk,sk=pq.keypair();k=A.key_id(pk); ss[k]=sk
    r=commit(l,ss,V.action(l,'rotate',change=V.rotation(l,op,ss[l.book.accounts[op].key],sk)));return k,r

def retire(l,ss,op):return commit(l,ss,V.action(l,'retire',change=V.retirement(l,op,ss[l.book.accounts[op].key])))

def test_money_cap_exact():
    assert policy.cap()==1_681_679_994_534_540
    assert V.scheduled_between(0,policy.HALVING*31)==policy.cap()
    assert V.scheduled_between(policy.HALVING-1,policy.HALVING+1)==30*policy.ATOMS

@pytest.mark.parametrize('bad',[False,True,1.2,-1,0,10**18])
def test_invalid_recycling_cap(bad):
    with pytest.raises(Reject):V.Book(['a','b'],recycle_cap=bad)

def test_no_burn_exact_boundary(lab):
    l,ss=lab; k=sorted(ss)[0]
    for _ in range(3):mint(l,ss)
    a=l.book.accounts[k]; reserve=a.locked; free=a.available; before=l.book.issued
    mint(l,ss,proofs=[proof(l,ss,k,0)])
    assert l.book.pool==reserve and l.book.accounts[k].locked==0 and l.book.accounts[k].available==free
    assert l.book.accounts[k].penalty==reserve and l.book.issued>before
    assert l.book.summary()['burned_atoms']==0
    assert sum(a.available+a.locked for a in l.book.accounts.values())+l.book.pool==l.book.issued
    assert l.book.ready==0

def test_recycle_only_future_paid_service(lab):
    l,ss=lab; k=sorted(ss)[0]; mint(l,ss)
    r=l.book.accounts[k].locked; commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,k,0)]))
    mint(l,ss,[]); assert l.book.pool==r and l.book.ready==0
    mint(l,ss,[]); assert l.book.pool==r and 0<l.book.ready<=r//4
    mint(l,ss); assert 0<l.book.pool<r and l.book.accounts[k].recycled==0
    assert l.book.summary()['cumulative_recycled_atoms']==r-l.book.pool

def test_rotation_preserves_history_reserve_and_old_evidence(lab):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss); ev=proof(l,ss,k,0); before=copy.deepcopy(l.book.accounts[k])
    new,_=rotate(l,ss,k)
    assert l.authorized(new) and not l.authorized(k) and l.book.key_owner[k]==l.book.key_owner[new]==k
    assert l.book.accounts[k].locked==before.locked and l.book.accounts[k].available==before.available
    commit(l,ss,V.action(l,'discipline',proofs=[ev])); assert not l.authorized(new) and l.book.pool==before.locked
    _,sk=pq.keypair(); body=V.action(l,'rotate',change=V.rotation(l,k,ss[new],sk))
    with pytest.raises(Reject):l.prepare(body,now=now(l))

def test_old_key_reuse_denied(lab):
    l,ss=lab;k=sorted(ss)[0]; new,_=rotate(l,ss,k)
    with pytest.raises(Reject):l.prepare(V.action(l,'rotate',change=V.rotation(l,k,ss[new],ss[k])),now=now(l))

def test_rotation_requires_both_quorums(lab):
    l,ss=lab;k=sorted(ss)[0];pk,sk=pq.keypair();ss[A.key_id(pk)]=sk
    body=V.action(l,'rotate',change=V.rotation(l,k,ss[k],sk));r=record(l,ss,body)
    for mode in ('old','new','none','wrong'):
        bad=copy.deepcopy(r)
        if mode=='old':bad['votes']=bad['votes'][:4]
        if mode=='new':bad['ready']=bad['ready'][:4]
        if mode=='none':bad['ready']=None
        if mode=='wrong':bad['ready']=bad['votes']
        with pytest.raises(Reject):l.apply(bad,now=now(l))
        assert l.state.step==0
    l.apply(r,now=now(l));assert l.state.policy.epoch==1

def test_rotation_requires_pop_and_consent(lab):
    l,ss=lab;k=sorted(ss)[0];_,sk=pq.keypair();x=V.rotation(l,k,ss[k],sk)
    for field in ('consent','pop'):
        y=dict(x);y[field]='00'*pq.SIG_BYTES
        with pytest.raises(Reject):l.prepare(V.action(l,'rotate',change=y),now=now(l))

def test_old_signed_proof_quarantines_rotated_key(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];ev=proof(l,ss,k);new,_=rotate(l,ss,k)
    pool=N.EvidencePool(tmp_path/'pool.db',l)
    try:
        assert pool.add(ev) and pool.quarantined(new) and pool.quarantined(k)
        assert pool.status()['state']=='PROOF_PENDING'
        assert len(pool.pending())==1
        signer=N.DurableSigner(tmp_path/'s.db',ss[new],l.pin)
        try:
            with pytest.raises(Reject):signer.vote(l,V.action(l,'mint'),now=now(l),pool=pool)
        finally:signer.close()
        commit(l,ss,V.action(l,'discipline',proofs=[ev]));assert pool.status()['state']=='NO_KNOWN_CONFLICT'
    finally:pool.close()

def test_candidates_earn_without_vote_and_mature(lab):
    l,ss=lab;seat=sorted(ss)[0];retire(l,ss,seat);new=candidate(l,ss,seat)
    assert l.book.eligible(new) and not l.authorized(new) and l.book.accounts[new].locked==0
    with pytest.raises(Reject):l.prepare(V.action(l,'activate',change={'op':new}),now=now(l))
    for _ in range(3):mint(l,ss)
    assert l.book.mature(new)
    previous=l.book.accounts[new].locked
    commit(l,ss,V.action(l,'activate',change={'op':new}));assert l.authorized(new) and l.book.accounts[new].locked==previous
    assert not l.authorized(seat) and len(l.state.policy.index)==7 and H.flat_floor(l.state.policy)==5

def test_no_early_qualification_even_with_balance(lab):
    l,ss=lab;seat=sorted(ss)[0];retire(l,ss,seat);new=candidate(l,ss,seat)
    mint(l,ss);assert l.book.accounts[new].locked>0 and not l.book.mature(new)
    for _ in range(2):mint(l,ss,[])
    assert not l.book.mature(new)

def test_candidate_can_rotate_without_reset(lab):
    l,ss=lab;seat=sorted(ss)[0];retire(l,ss,seat);op=candidate(l,ss,seat);mint(l,ss);a=copy.deepcopy(l.book.accounts[op]);new,_=rotate(l,ss,op)
    assert l.book.accounts[op].service==a.service and l.book.accounts[op].admitted==a.admitted and l.book.accounts[op].locked==a.locked
    assert not l.book.eligible(op) and l.book.eligible(new) and not l.authorized(new)
    for _ in range(2):mint(l,ss)
    commit(l,ss,V.action(l,'activate',change={'op':op})); assert l.authorized(new)

def test_candidate_does_not_take_recycling(lab):
    l,ss=lab;seat=sorted(ss)[0];mint(l,ss);commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,seat)]));op=candidate(l,ss,seat)
    for _ in range(3):mint(l,ss)
    assert l.book.accounts[op].minted>0 and l.book.accounts[op].recycled==0
    assert any(a.recycled>0 for a in l.book.accounts.values())

def test_retirement_extends_liability(lab):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss);mint(l,ss);held=l.book.accounts[k].locked
    retire(l,ss,k)
    for _ in range(3):mint(l,ss)
    assert l.book.accounts[k].locked==held
    commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,k,0)]));assert l.book.pool==held

def test_retirement_release_after_tail(lab):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss);retire(l,ss,k);held=l.book.accounts[k].locked
    for _ in range(3):mint(l,ss)
    assert l.book.accounts[k].locked==held
    mint(l,ss);assert l.book.accounts[k].locked==0

def test_retired_replaced_old_proof_still_slashable(lab):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss);ev=proof(l,ss,k,0);retire(l,ss,k);op=candidate(l,ss,k)
    for _ in range(3):mint(l,ss)
    commit(l,ss,V.action(l,'activate',change={'op':op}));held=l.book.accounts[k].locked
    commit(l,ss,V.action(l,'discipline',proofs=[ev]));assert l.authorized(op) and l.book.accounts[k].penalty==held>0

def test_two_candidate_requests_same_seat(lab):
    l,ss=lab;k=sorted(ss)[0];retire(l,ss,k);candidate(l,ss,k);_,sk=pq.keypair()
    with pytest.raises(Reject):l.prepare(V.action(l,'nominate',change=V.nomination(l,k,sk)),now=now(l))

def test_nomination_active_seat_denied(lab):
    l,ss=lab;_,sk=pq.keypair()
    with pytest.raises(Reject):l.prepare(V.action(l,'nominate',change=V.nomination(l,sorted(ss)[0],sk)),now=now(l))

def test_banned_key_cannot_nominate_again(lab):
    l,ss=lab;k=sorted(ss)[0];commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,k)]))
    with pytest.raises(Reject):l.prepare(V.action(l,'nominate',change=V.nomination(l,k,ss[k])),now=now(l))

def test_fresh_unlinked_alias_counterexample(lab):
    # Same actor, new key and colluding old quorum: identity remains unobservable.
    l,ss=lab;k=sorted(ss)[0];commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,k)]));new=candidate(l,ss,k)
    for _ in range(3):mint(l,ss)
    commit(l,ss,V.action(l,'activate',change={'op':new}));assert l.authorized(new) and not l.authorized(k)

def test_corrupt_quorum_censorship_counterexample(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss);ev=proof(l,ss,k,0);pool=N.EvidencePool(tmp_path/'p.db',l);pool.add(ev)
    held=l.book.accounts[k].locked
    try:
        body=V.action(l,'mint');signer=N.DurableSigner(tmp_path/'sig.db',ss[sorted(ss)[-1]],l.pin)
        try:
            with pytest.raises(Reject):signer.vote(l,body,now=now(l),pool=pool)
        finally:signer.close()
        # A corrupt quorum can bypass local policy; no gossip-driven fork.
        for _ in range(3):mint(l,ss,[])
        assert pool.status()['state']=='PROOF_PENDING' and l.book.accounts[k].locked==0
        commit(l,ss,V.action(l,'discipline',proofs=[ev]));assert held>0 and l.book.accounts[k].penalty==0
    finally:pool.close()

def test_no_threshold_reduction_after_many_bans(lab):
    l,ss=lab; keys=sorted(ss);commit(l,ss,V.action(l,'discipline',proofs=[proof(l,ss,k) for k in keys[:3]]))
    with pytest.raises(Reject):mint(l,ss)
    assert H.flat_floor(l.state.policy)==5

def test_durable_gossip_after_rotation_and_restart(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];ev=proof(l,ss,k);new,r=rotate(l,ss,k);g=l.g; pin=l.pin
    stores=[N.Store(tmp_path/f's{i}',g,pin,now=NOW) for i in range(7)]
    pools=[N.EvidencePool(tmp_path/f'p{i}',s.ledger) for i,s in enumerate(stores)]
    nodes=[N.Gossip(p,store=s,clock=lambda:NOW) for p,s in zip(pools,stores)]
    try:
        stores[0].add(r,now=NOW);pools[0].add(ev)
        for i in range(1,7):
            assert nodes[i].sync_records([nodes[i-1].address])==1
            assert nodes[i].sync_once([nodes[i-1].address])==1
            assert pools[i].quarantined(new)
        discipline=record(l,ss,V.action(l,'discipline',proofs=[ev]));stores[0].add(discipline,now=NOW)
        for i in range(1,7):assert nodes[i].sync_records([nodes[i-1].address])==1
        assert all(not s.ledger.authorized(new) for s in stores)
    finally:
        for n in nodes:n.close()
        for p in pools:p.close()
        for s in stores:s.close()
    s=N.Store(tmp_path/'s6',g,pin,now=NOW);p=N.EvidencePool(tmp_path/'p6',s.ledger)
    try:assert not s.ledger.authorized(new) and p.quarantined(new) and s.ledger.state.step==2
    finally:p.close();s.close()

def test_stale_signature_and_cross_chain(lab):
    l,ss=lab;k=sorted(ss)[0];r=V.receipt(l,ss[k]);mint(l,ss)
    with pytest.raises(Reject):l.prepare(V.action(l,'mint',receipts=[r]),now=now(l))
    foreign=V.genesis(l.state.policy,NOW+1,lock_rounds=3);l2=V.Ledger(foreign,digest(foreign),now=NOW+1)
    with pytest.raises(Reject):V.evidence(l2,proof(l,ss,k,0))

@pytest.mark.parametrize('seed',range(20))
def test_random_accounting(seed):
    rng=random.Random(seed);b=V.Book(list('abcdefg'),lock_rounds=5,probation_rounds=5,recycle_rounds=7,min_reserve=1,recycle_cap=12345678)
    for tick in range(150):
        if rng.random()<.14:
            ops=[o for o,a in b.accounts.items() if a.status in ('active','retired')]
            if ops:b.slash(rng.choice(ops))
        for s,o in list(b.occupants.items()):
            if not b.active(o) and s not in b.candidates and rng.random()<.3:b.nominate(s,f'{s}-{tick}')
        for op in list(b.candidates.values()):
            if b.mature(op) and rng.random()<.7:b.activate(op)
        eligible={o for o in b.earners().values() if o is not None and rng.random()<.85}
        old=b.issued; expected=sum(V.shares(policy.reward(b.epoch),b.epoch,b.seats)[s] for s,o in b.earners().items() if o in eligible)
        b.tick(eligible); b.audit();assert b.issued-old==expected
        assert b.summary()['burned_atoms']==0

def test_proof_after_retirement_not_slashable(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];mint(l,ss);retire(l,ss,k)
    ev=proof(l,ss,k) # still in old policy, but no longer eligible
    with pytest.raises(Reject):V.evidence(l,ev)
    pool=N.EvidencePool(tmp_path/'p',l)
    try:
        with pytest.raises(Reject):pool.add(ev)
    finally:pool.close()

def test_duplicate_proof_across_two_rotations(lab):
    l,ss=lab;k=sorted(ss)[0];ev1=proof(l,ss,k);new,_=rotate(l,ss,k);ev2=proof(l,ss,new)
    with pytest.raises(Reject):l.prepare(V.action(l,'discipline',proofs=[ev1,ev2]),now=now(l))
    commit(l,ss,V.action(l,'discipline',proofs=[ev2]))
    with pytest.raises(Reject):l.prepare(V.action(l,'discipline',proofs=[ev1]),now=now(l))

@pytest.mark.parametrize('bad',['sig','payload','step','same','different-key','ready'])
def test_invalid_evidence(lab,bad):
    l,ss=lab;k,j=sorted(ss)[:2];ev=proof(l,ss,k)
    if bad=='sig':ev['second']['vote']['sig']='00'*pq.SIG_BYTES
    elif bad=='payload':ev['second']['proposal']['payload']='33'*32
    elif bad=='step':ev['step']=999
    elif bad=='same':ev['second']=copy.deepcopy(ev['first'])
    elif bad=='different-key':ev['second']['vote']=H.vote(ss[j],l.state,ev['second']['proposal'])
    elif bad=='ready':ev['first']['proposal']['kind']='rotate'
    with pytest.raises(Reject):V.evidence(l,ev)

@pytest.mark.parametrize('bad',['receipt','duplicate','wrong-round','early','unsigned'])
def test_invalid_mint_atomic(lab,bad):
    l,ss=lab;k=sorted(ss)[0];r=V.receipt(l,ss[k]);body=V.action(l,'mint',receipts=[r]);rec=record(l,ss,body);t=now(l)
    if bad=='receipt':rec['body']['receipts'][0]['sig']='00'*pq.SIG_BYTES
    elif bad=='duplicate':rec['body']['receipts']*=2
    elif bad=='wrong-round':rec['body']['epoch']+=1
    elif bad=='early':t-=1
    else:rec['votes']=[]
    before=l.book.summary()
    with pytest.raises(Reject):l.apply(rec,now=t)
    assert l.state.step==0 and l.book.summary()==before

def test_pool_seat_quotas_no_siphoning():
    b=V.Book('abcd',3,3,4,1);b.tick(set('abcd'));n=b.slash('a');quota=V.shares(n,b.epoch+1,b.seats)
    for _ in range(40):b.tick({'b'})
    assert b.accounts['b'].recycled==quota['b'] and b.pool==n-quota['b']
    b.audit();assert b.ready_by_seat['b']==0
    b.nominate('a','replacement');
    for _ in range(3):b.tick(set('bcd')|{'replacement'})
    b.activate('replacement')
    for _ in range(4):b.tick(set('bcd')|{'replacement'})
    assert b.pool==0 and b.accounts['replacement'].recycled==quota['a']

def test_minimum_reserve_not_bought():
    b=V.Book('abcd',3,3,4,policy.cap());b.retire('a');b.nominate('a','new')
    for _ in range(10):b.tick({'new'})
    assert not b.mature('new')
    with pytest.raises(Reject):b.activate('new')

def test_full_replay_freezes_on_conflict(lab,tmp_path):
    l,ss=lab;r1=record(l,ss,V.action(l,'mint'));r2=record(l,ss,V.action(l,'mint',receipts=[V.receipt(l,ss[sorted(ss)[0]])]))
    st=N.Store(tmp_path/'s',l.g,l.pin,now=NOW)
    try:
        st.add(r1,now=NOW);assert not st.add(r1,now=NOW);st.add(r2,now=NOW);assert st.ledger.frozen
    finally:st.close()
    st=N.Store(tmp_path/'s',l.g,l.pin,now=NOW)
    try:assert st.ledger.frozen and st.ledger.records==[r1]
    finally:st.close()

def test_sign_once_after_restart(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];path=tmp_path/'signer';a=V.action(l,'mint');b=V.action(l,'mint',receipts=[V.receipt(l,ss[k])])
    pool=N.EvidencePool(tmp_path/'p',l);signer=N.DurableSigner(path,ss[k],l.pin);vote=signer.vote(l,a,now=NOW,pool=pool);signer.close()
    signer=N.DurableSigner(path,ss[k],l.pin)
    try:
        assert signer.vote(l,a,now=NOW,pool=pool)==vote
        with pytest.raises(Reject):signer.vote(l,b,now=NOW,pool=pool)
    finally:signer.close();pool.close()

@pytest.mark.parametrize('size',[4,31,100])
def test_native_large_committee(size):
    pairs=[pq.keypair() for _ in range(size)];ss={A.key_id(pk):sk for pk,sk in pairs};p=A.policy(0,[A.region('r',[pk for pk,_ in pairs])]);g=V.genesis(p,NOW);l=V.Ledger(g,digest(g),now=NOW);keys=sorted(ss)
    body=V.action(l,'mint',receipts=[V.receipt(l,ss[k]) for k in keys]);quorum=H.flat_floor(p)
    with pytest.raises(Reject):commit(l,ss,body,keys=keys[:quorum-1])
    commit(l,ss,body,keys=keys[:quorum]);assert l.book.issued==policy.INITIAL
    ev=proof(l,ss,keys[0],0);commit(l,ss,V.action(l,'discipline',proofs=[ev]),keys=keys[1:]);assert not l.authorized(keys[0])

def test_normal_signer_requires_evidence_pool(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];signer=N.DurableSigner(tmp_path/'s',ss[k],l.pin)
    try:
        with pytest.raises(Reject):signer.vote(l,V.action(l,'mint'),now=NOW)
    finally:signer.close()

def test_successor_ready_signer_checks_evidence(lab,tmp_path):
    l,ss=lab;k=sorted(ss)[0];_,sk=pq.keypair();body=V.action(l,'rotate',change=V.rotation(l,k,ss[k],sk))
    pool=N.EvidencePool(tmp_path/'p',l);signer=N.DurableSigner(tmp_path/'s',sk,l.pin)
    try:
        with pytest.raises(Reject):signer.ready(l,body,now=NOW)
        vote=signer.ready(l,body,now=NOW,pool=pool)
        _,_,_,nxt,_=l.prepare(body,now=NOW)
        H._check(nxt,H._message(l.state,V.ready_proposal(l,body,nxt),'ready',nxt),vote)
        pool.add(proof(l,ss,k))
        with pytest.raises(Reject):signer.ready(l,body,now=NOW,pool=pool)
    finally:signer.close();pool.close()
