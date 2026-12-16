import copy
import itertools
import random
import shutil
from collections import Counter
import pytest
from omunta_legacy import pq, rioc, regional_quorum as A
from omunta_legacy.codec import H, Reject, encode

CHAIN='ab'*32; OBJ='cd'*32; PIN='ef'*32; X='01'*32; Y='02'*32


def make(sizes, epoch=0, faults=None, prefix='r'):
    pairs=[[pq.keypair() for _ in range(n)] for n in sizes]
    rr=[A.region(f'{prefix}{i:02}',[pk for pk,_ in ps]) for i,ps in enumerate(pairs)]
    p=A.policy(epoch,rr,faults)
    secrets={pk:sk for ps in pairs for pk,sk in ps}
    return p,secrets


def cert(s,pr,secrets, indices=None,role='commit',successor=None):
    p=s.policy if role=='commit' else successor
    if indices is None: indices=range(p.threshold)
    return [A.vote(secrets[k],s,pr,role,successor) for i in indices for k in p.regions[i].keys[:p.regions[i].threshold]]


def model_valid(votes,sizes,qs,R):
    assert all(0<=i<len(sizes) and 0<=j<sizes[i] for i,j in votes)
    c=Counter(i for i,j in votes)
    return sum(c[i]>=q for i,q in enumerate(qs))>=R


@pytest.fixture(scope='module')
def small():
    p,keys=make([4]*4)
    s=A.initial_state(CHAIN,OBJ,PIN,p)
    return p,keys,s


@pytest.mark.parametrize('sizes,faults,F,bad,expected',[
    ([90,4,3,3],[29,1,0,0],1,[90,0,0,0],(False,True)),
    ([31]*7,[10]*7,2,[31,31,10,10,10,10,10],(False,True)),
    ([31]*7,[10]*7,2,[11,11,11,0,0,0,0],(True,False)),
    ([7]*7,[2]*7,2,[7,7,0,0,0,0,0],(False,True)),
    ([4]*4,[1]*4,1,[2,2,0,0],(True,False)),
    ([4]*4,[1]*4,1,[1,1,1,1],(False,True)),
    ([4]*4,[1]*4,1,[4,4,4,4],(True,False)),
])
def test_exact_models(sizes,faults,F,bad,expected):
    p=A.threshold_plan(sizes,faults,F); q=p['local_thresholds']; R=p['regional_threshold']
    a=A.audit_counts(sizes,q,R,bad)
    assert (a['conflict_possible'],a['certificate_capacity'])==expected
    w=A.certificate_witness(sizes,q,R,bad)
    assert (w is not None)==expected[0]
    if w:
        l,r=w; assert model_valid(l,sizes,q,R) and model_valid(r,sizes,q,R)
        assert all(j<bad[i] for i,j in l&r)


def test_exhaustive_small_independent_oracle():
    sizes=[2,2,2,2]; q=[2]*4; R=3
    keys=[(i,j) for i,n in enumerate(sizes) for j in range(n)]
    quorums=[]
    for mask in range(1<<len(keys)):
        ss={k for i,k in enumerate(keys) if mask>>i&1}
        if model_valid(ss,sizes,q,R): quorums.append(mask)
    for b in range(1<<len(keys)):
        bad=[sum(bool(b>>(2*i+j)&1) for j in range(2)) for i in range(4)]
        a=A.audit_counts(sizes,q,R,bad)
        assert a['conflict_possible']==any((x&y)&~b==0 for x in quorums for y in quorums)
        assert a['certificate_capacity']==any(x&b==0 for x in quorums)


def test_fault_envelope_all_625_counts():
    p=A.threshold_plan([4]*4,[1]*4,1)
    for bad in itertools.product(range(5),repeat=4):
        a=A.audit_counts(p['sizes'],p['local_thresholds'],p['regional_threshold'],bad)
        if sum(b>1 for b in bad)<=1:
            assert not a['conflict_possible'] and a['certificate_capacity']


def test_individual_offline_changes_capacity_not_safety():
    a=A.audit_counts([4]*4,[3]*4,3,[0]*4,[2,2,0,0])
    assert not a['conflict_possible'] and not a['certificate_capacity']


def test_report_hard_boundary():
    p=A.threshold_plan([31]*7,[10]*7,2)
    assert p['max_faulty_keys_in_envelope']==112 and p['min_faulty_keys_for_conflict']==33
    assert p['total_keys']==217 and not p['operator_independence_proven']
    assert not p['admission_authorized']


@pytest.mark.parametrize('args', [([4]*4,[2]*4,1),([4]*4,[1]*4,2),([0],[0],0),([True],[0],0),([4],[1,1],0)])
def test_bad_model_params(args):
    with pytest.raises(Reject): A.threshold_plan(*args)


@pytest.mark.parametrize('b,expected', [(0,True),(65,True),(66,True),(98,True),(99,False),(200,False)])
def test_cut_budget(b,expected):
    p=A.threshold_plan([31]*7,[10]*7,2)
    a=A.cut_budget(p,[3]*7,0,b)
    assert a['first_unprotected_cut_budget']==99 and a['conditional_envelope_holds']==expected


def test_policy_canonical(small):
    p,_,_=small
    assert A.parse_policy(p.wire())==p
    assert A.policy(p.epoch,list(reversed(p.regions))).digest==p.digest


@pytest.mark.parametrize('how',['duplicate_key','duplicate_region','bad_order','bad_fault','extra_field','boolean_epoch','noncanonical_keys'])
def test_bad_policy(small,how):
    p,_,_=small; w=p.wire()
    if how=='duplicate_key': w['regions'][1]['keys'][0]=w['regions'][0]['keys'][0]; w['regions'][1]['keys'].sort()
    elif how=='duplicate_region': w['regions'][1]['name']=w['regions'][0]['name']
    elif how=='bad_order': w['regions'].reverse()
    elif how=='bad_fault': w['regions'][0]['faults']=2
    elif how=='extra_field': w['regions'][0]['ignored']=0
    elif how=='boolean_epoch': w['epoch']=False
    else: w['regions'][0]['keys'].reverse()
    with pytest.raises(Reject): A.parse_policy(w)


def test_real_pq_certificate(small):
    p,ks,s=small; pr=A.proposal(s,X); vv=cert(s,pr,ks)
    assert len(vv)==9 and len(A.verify_certificate(s,pr,vv))==3
    t=A.verify_transition(s,pr,vv)
    assert t.step==1 and t.policy==p
    assert A.verify_transition(s,pr,list(reversed(vv)))==t


@pytest.mark.parametrize('how',['missing','duplicate','bad_sig','unknown','replay_object','replay_chain','replay_step','replay_tip','replay_value','ready_role'])
def test_signed_certificate_attacks(small,how):
    p,ks,s=small; pr=A.proposal(s,X); vv=cert(s,pr,ks)
    if how=='missing': vv.pop()
    elif how=='duplicate': vv[-1]=vv[0]
    elif how=='bad_sig': vv[0]={'key':vv[0]['key'],'sig':'00'*pq.SIG_BYTES}
    elif how=='unknown': vv[0]={'key':'11'*32,'sig':vv[0]['sig']}
    elif how=='replay_object': s=A.State(s.chain,'44'*32,s.step,s.head,p)
    elif how=='replay_chain': s=A.State('44'*32,s.object_id,s.step,s.head,p)
    elif how=='replay_step': s=A.State(s.chain,s.object_id,1,s.head,p)
    elif how=='replay_tip': s=A.State(s.chain,s.object_id,s.step,'44'*32,p)
    elif how=='replay_value': pr=A.proposal(s,Y)
    if how=='ready_role':
        with pytest.raises(Reject): A.verify_certificate(s,pr,vv,'ready')
    else:
        with pytest.raises(Reject): A.verify_transition(s,pr,vv)


def test_90_percent_authorized_but_one_region_actual_signatures():
    p,ks=make([90,4,3,3]); s=A.initial_state(CHAIN,OBJ,PIN,p); pr=A.proposal(s,X)
    # All 90 keys in r00 can sign, but cannot create 3 regional approvals.
    evil=[A.vote(ks[k],s,pr) for k in p.regions[0].keys]
    with pytest.raises(Reject): A.verify_transition(s,pr,evil)
    vv=cert(s,pr,ks,[1,2,3]); assert len(vv)==9
    assert A.verify_transition(s,pr,vv).step==1
    assert not A.audit_counts([90,4,3,3],[61,3,3,3],3,[90,0,0,0])['conflict_possible']
    assert len(encode(evil))<2*1024*1024


def test_217_real_pq_112_compromised_authorized():
    p,ks=make([31]*7); s=A.initial_state(CHAIN,OBJ,PIN,p); pr=A.proposal(s,X)
    bad=[set(r.keys[:b]) for r,b in zip(p.regions,[31,31,10,10,10,10,10])]
    honest=[A.vote(ks[k],s,pr) for i,r in enumerate(p.regions) for k in r.keys if k not in bad[i]]
    assert len(honest)==105 and len(A.verify_certificate(s,pr,honest))==5
    assert A.verify_transition(s,pr,honest).step==1
    attack=[A.vote(ks[k],s,A.proposal(s,Y)) for i,r in enumerate(p.regions) for k in sorted(bad[i])]
    with pytest.raises(Reject): A.verify_transition(s,A.proposal(s,Y),attack)
    assert len(encode(p.wire()))<2*1024*1024


def test_arbitrary_aliases_cannot_change_existing_policy(small):
    p,ks,s=small; pr=A.proposal(s,X); old=p.digest
    for _ in range(1500):
        pk,sk=pq.keypair()
        assert A.key_id(pk) not in p.index
        with pytest.raises(Reject): A.vote(sk,s,pr)
    assert p.digest==old and A.verify_transition(s,pr,cert(s,pr,ks)).step==1


def test_scale_4_to_7_full_key_change_and_retired_keys(small):
    p,ks,s=small; nxt,nkeys=make([4]*7,epoch=1)
    pr=A.proposal(s,X,nxt); old=cert(s,pr,ks,successor=nxt)
    ready=cert(s,pr,nkeys,role='ready',successor=nxt)
    t=A.verify_transition(s,pr,old,nxt,ready)
    assert t.policy==nxt and t.step==1 and t.policy.threshold==5
    assert set(p.index).isdisjoint(nxt.index)
    pr2=A.proposal(t,Y)
    with pytest.raises(Reject): A.vote(next(iter(ks.values())),t,pr2)
    with pytest.raises(Reject): A.verify_transition(t,pr2,old)
    assert A.verify_transition(t,pr2,cert(t,pr2,nkeys)).step==2


@pytest.mark.parametrize('attack',['no_ready','short_ready','wrong_ready','wrong_old','wrong_successor','skip_epoch'])
def test_handoff_attacks(small,attack):
    p,ks,s=small; nxt,nkeys=make([4]*4,epoch=1)
    pr=A.proposal(s,X,nxt); old=cert(s,pr,ks,successor=nxt); rd=cert(s,pr,nkeys,role='ready',successor=nxt)
    if attack=='no_ready': rd=None
    elif attack=='short_ready': rd.pop()
    elif attack=='wrong_ready': rd=old
    elif attack=='wrong_old': old=rd
    elif attack=='wrong_successor': nxt=A.policy(1,nxt.regions,0)
    else: nxt=A.policy(2,nxt.regions)
    with pytest.raises(Reject): A.verify_transition(s,pr,old,nxt,rd)


def test_durable_sign_once_restart_and_idempotence(tmp_path,small):
    p,ks,s=small; sk=next(iter(ks.values())); path=tmp_path/'v.db'; pr=A.proposal(s,X)
    v=A.PersistentVoter(path,sk); one=v.sign(s,pr); v.close()
    v=A.PersistentVoter(path,sk); assert v.sign(s,pr)==one
    with pytest.raises(Reject): v.sign(s,A.proposal(s,Y))
    with pytest.raises(Reject): v.sign(A.State(s.chain,s.object_id,s.step,'44'*32,p),pr)
    v.close()


def test_database_key_mismatch(tmp_path,small):
    p,ks,s=small; a,b=list(ks.values())[:2]; path=tmp_path/'v.db'
    v=A.PersistentVoter(path,a); v.close()
    with pytest.raises(Reject): A.PersistentVoter(path,b)


def test_negative_full_snapshot_rollbacks(tmp_path,small):
    p,ks,s=small; sk=next(iter(ks.values())); path=tmp_path/'v.db'; snap=tmp_path/'snapshot.db'
    v=A.PersistentVoter(path,sk); v.close(); shutil.copy2(path,snap)
    v=A.PersistentVoter(path,sk); a=v.sign(s,A.proposal(s,X)); v.close()
    shutil.copy2(snap,path)
    v=A.PersistentVoter(path,sk); b=v.sign(s,A.proposal(s,Y)); v.close()
    assert a['key']==b['key'] and a['sig']!=b['sig'] # counterexample, not prevention


def test_conflicting_certificates_when_two_regions_over_budget(small):
    p,ks,s=small; bad=[2,2,0,0]; sets=A.certificate_witness([4]*4,[3]*4,3,bad)
    assert sets is not None
    a,b=sets; x,y=A.proposal(s,X),A.proposal(s,Y)
    def signed(S,pr): return [A.vote(ks[p.regions[i].keys[j]],s,pr) for i,j in sorted(S)]
    av,bv=signed(a,x),signed(b,y)
    t,u=A.verify_transition(s,x,av),A.verify_transition(s,y,bv)
    assert t.head!=u.head
    h=A.History(s); assert h.apply(s.head,x,av)=='advanced'
    with pytest.raises(A.HistoricalConflict): h.apply(s.head,y,bv)
    assert h.tip==t
    # Fresh clients can accept different histories after threshold compromise.
    fresh=A.History(s); assert fresh.apply(s.head,y,bv)=='advanced' and fresh.tip==u


def test_history_checkpoint_replay(small):
    p,ks,s=small; pr=A.proposal(s,X); vv=cert(s,pr,ks)
    h=A.History(s); assert h.apply(s.head,pr,vv)=='advanced'
    t=h.tip; assert h.apply(s.head,pr,vv)=='already-known' and h.tip==t
    with pytest.raises(Reject): A.History(t).apply(s.head,pr,vv)


def test_negative_region_labels_do_not_prove_independence(small):
    p,ks,s=small; pr=A.proposal(s,X); vv=cert(s,pr,ks)
    # Identical transcript in an independent and in an all-keys-controlled world.
    world_a={kid:i for i,kid in enumerate(p.index)}; world_b={kid:0 for kid in p.index}
    assert len(set(world_a.values()))!=len(set(world_b.values()))
    assert A.verify_transition(s,pr,vv)==A.verify_transition(s,pr,vv)
    assert not p.plan()['operator_independence_proven']


@pytest.fixture(scope='module')
def graph_case(small):
    p,ks,s=small; ctx=rioc.context(CHAIN,0,PIN)
    # 32 direct roots, plus one redundant region-sized set of roots for an overlap test.
    roots=[pq.keypair() for _ in range(32)]
    rids=[rioc.node_id(k) for k,_ in roots]
    roster=[[rioc.node_id(pk) for pk in r.keys] for r in p.regions]
    nodes={i:pk for i,(pk,_) in zip(rids,roots)}
    nodes.update({rioc.node_id(pk):pk for pk in ks})
    edges=[]
    for i,rs in enumerate(roster):
        for j,t in enumerate(rs):
            for k in range(2): edges.append(rioc.edge(ctx,roots[8*i+2*j+k][1],t))
    # Each root of region 0 can attest the corresponding candidate of region 1.
    for j,t in enumerate(roster[1]):
        for k in range(2): edges.append(rioc.edge(ctx,roots[2*j+k][1],t))
    b={'nodes':nodes,'edges':edges,'candidates':[rioc.candidate(ctx,sk) for sk in ks.values()]}
    snap=rioc.verify_snapshot(ctx,b)
    proofs={}
    for i,r in enumerate(p.regions):
        rp=rioc.policy(snap,rids[8*i:8*i+8],4,2,bad_roots=0,attack_edges=0)
        proofs[r.name]=(rp,rioc.build(snap,rp,roster[i]))
    rp=rioc.policy(snap,rids[:8],4,2,bad_roots=0,attack_edges=0)
    duplicate=(rp,rioc.build(snap,rp,roster[1]))
    return p,snap,rids,proofs,duplicate


def test_global_rioc_cut_budget(graph_case):
    p,snap,rids,proofs,_=graph_case
    a=A.rioc_envelope(snap,p,proofs,trusted_roots=rids,bad_roots=1,ingress_edges=6)
    assert a['routes']==32 and a['conditional_envelope_holds'] and a['first_unprotected_cut_budget']==8
    b=A.rioc_envelope(snap,p,proofs,trusted_roots=rids,bad_roots=2,ingress_edges=6)
    assert not b['conditional_envelope_holds'] and not b['admission_authorized']


def test_cross_region_reuse_rejected(graph_case):
    p,snap,rids,proofs,dup=graph_case; altered=dict(proofs); altered[p.regions[1].name]=dup
    with pytest.raises(Reject,match='cross-region'): A.rioc_envelope(snap,p,altered,trusted_roots=rids,bad_roots=0,ingress_edges=0)


def test_untrusted_root_rejected(graph_case):
    p,snap,rids,proofs,_=graph_case
    with pytest.raises(Reject): A.rioc_envelope(snap,p,proofs,trusted_roots=rids[1:],bad_roots=0,ingress_edges=0)


def test_217_real_roster_globally_disjoint_651_pq_routes():
    p,ks=make([31]*7); ctx=rioc.context(CHAIN,0,PIN)
    roots=[pq.keypair() for _ in range(651)]
    ids=[rioc.node_id(pk) for pk,_ in roots]
    nodes={i:pk for i,(pk,_) in zip(ids,roots)}
    nodes.update({rioc.node_id(pk):pk for pk in ks})
    candidates=[rioc.candidate(ctx,sk) for sk in ks.values()]
    edges=[]; specs={}
    for i,r in enumerate(p.regions):
        roster=[rioc.node_id(pk) for pk in r.keys]
        for j,t in enumerate(roster):
            for k in range(3): edges.append(rioc.edge(ctx,roots[i*93+j*3+k][1],t))
        specs[r.name]=(ids[i*93:(i+1)*93],roster)
    snap=rioc.verify_snapshot(ctx,{'nodes':nodes,'edges':edges,'candidates':candidates})
    proofs={}
    for name,(rr,roster) in specs.items():
        rp=rioc.policy(snap,rr,31,3,bad_roots=0,attack_edges=0)
        proofs[name]=(rp,rioc.build(snap,rp,roster))
    a=A.rioc_envelope(snap,p,proofs,trusted_roots=ids,bad_roots=20,ingress_edges=78)
    assert a['conditional_envelope_holds'] and a['routes']==651 and a['distinct_used_vertices']==651
    assert a['first_unprotected_cut_budget']==99
    b=A.rioc_envelope(snap,p,proofs,trusted_roots=ids,bad_roots=20,ingress_edges=79)
    assert not b['conditional_envelope_holds']


def test_snapshot_epoch_mismatch(graph_case):
    p,snap,ids,proofs,_=graph_case
    changed=A.policy(1,p.regions)
    with pytest.raises(Reject,match='epoch'): A.rioc_envelope(snap,changed,proofs,trusted_roots=ids,bad_roots=0,ingress_edges=0)


def test_one_operator_can_simulate_every_region_and_fork(small):
    p,ks,s=small
    # An operator with every private key can create both complete transcripts.
    a,b=A.proposal(s,X),A.proposal(s,Y)
    left,right=cert(s,a,ks),cert(s,b,ks)
    assert A.verify_transition(s,a,left).head!=A.verify_transition(s,b,right).head


def test_migration_must_follow_pinned_parent(small):
    p,ks,s=small; nxt,nkeys=make([4]*4,epoch=1)
    a=A.proposal(s,X); at=A.verify_transition(s,a,cert(s,a,ks))
    pr=A.proposal(s,Y,nxt); old=cert(s,pr,ks,successor=nxt); rd=cert(s,pr,nkeys,role='ready',successor=nxt)
    with pytest.raises(Reject): A.verify_transition(at,pr,old,nxt,rd)


def test_217_real_pq_conflict_with_33_strategic_keys():
    p,ks=make([31]*7); s=A.initial_state(CHAIN,OBJ,PIN,p)
    bad=[11,11,11,0,0,0,0]
    left,right=A.certificate_witness([31]*7,[21]*7,5,bad)
    assert len(left&right)==33 and all(j<bad[i] for i,j in left&right)
    x,y=A.proposal(s,X),A.proposal(s,Y)
    def signed(S,pr): return [A.vote(ks[p.regions[i].keys[j]],s,pr) for i,j in sorted(S)]
    a,b=signed(left,x),signed(right,y)
    assert len(a)==len(b)==105
    assert A.verify_transition(s,x,a).head!=A.verify_transition(s,y,b).head


def test_real_process_exit_preserves_vote(tmp_path,small):
    import os, subprocess, sys, json
    p,ks,s=small; sk=next(iter(ks.values())); db=tmp_path/'v.db'; payload=tmp_path/'fixture.json'
    payload.write_text(json.dumps({'key':sk.hex(),'policy':p.wire(),'chain':s.chain,'object':s.object_id,'head':s.head,'step':s.step,'x':X}))
    # Abrupt exit after commit, no sqlite close or interpreter cleanup.
    code='''import json, os, sys
from omunta_legacy import regional_quorum as A
f=json.load(open(sys.argv[1])); s=A.State(f['chain'],f['object'],f['step'],f['head'],A.parse_policy(f['policy']))
v=A.PersistentVoter(sys.argv[2],bytes.fromhex(f['key'])); sig=v.sign(s,A.proposal(s,f['x'])); print(json.dumps(sig),flush=True); os._exit(17)
'''
    run=subprocess.run([sys.executable,'-c',code,str(payload),str(db)],capture_output=True,text=True,timeout=15,env=os.environ.copy())
    assert run.returncode==17,run.stderr
    sig=json.loads(run.stdout); v=A.PersistentVoter(db,sk)
    assert v.sign(s,A.proposal(s,X))==sig
    with pytest.raises(Reject): v.sign(s,A.proposal(s,Y))
    v.close()


def test_concurrent_signers_one_conflicting_decision(tmp_path,small):
    from concurrent.futures import ThreadPoolExecutor
    p,ks,s=small; sk=next(iter(ks.values())); db=tmp_path/'v.db'
    v=A.PersistentVoter(db,sk); v.close()
    def attempt(x):
        voter=A.PersistentVoter(db,sk)
        try:
            return voter.sign(s,A.proposal(s,x))
        except Reject:
            return None
        finally: voter.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        one,two=list(pool.map(attempt,[X,Y]))
    assert (one is None)!=(two is None)
