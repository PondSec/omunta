import copy
import pytest
from omunta_legacy import pq, rioc as R
from omunta_legacy.codec import Reject

CTX=R.context('a1'*32,42,'b2'*32)

def make_bundle(n, links, candidates, ctx=CTX):
    pairs=[pq.keypair() for _ in range(n)]
    ids=[R.node_id(p) for p,_ in pairs]
    bundle={'nodes':{i:p for i,(p,_) in zip(ids,pairs)},
            'edges':[R.edge(ctx,pairs[a][1],ids[b]) for a,b in links],
            'candidates':[R.candidate(ctx,pairs[i][1]) for i in candidates]}
    return ids,bundle

@pytest.fixture(scope='module')
def small():
    links=[(i,8+i//2) for i in range(8)]+[(0,12),(1,12)]
    ids,b=make_bundle(13,links,range(8,13))
    s=R.verify_snapshot(CTX,b)
    p=R.policy(s,ids[:8],4,2,bad_roots=0,attack_edges=2)
    r=ids[8:12]; c=R.build(s,p,r)
    return ids,b,s,p,r,c


def test_valid_no_guardian_or_issuer_signature(small):
    _,_,s,p,r,c=small
    a=R.verify(s,p,r,c)
    assert a['conditional_quorum_safety'] and a['conditional_quorum_capacity']
    assert a['assumed_max_byzantine']==1
    assert not a['objective_independence_proven'] and not a['admission_authorized']

@pytest.mark.parametrize('which',['edge_sig','edge_target','key','pop','duplicate_edge','duplicate_candidate','self_edge','unknown_edge','invalid_type','extra_field'])
def test_bad_signed_snapshot(small,which):
    ids,b,*_=small; b=copy.deepcopy(b)
    if which=='edge_sig': b['edges'][0]['sig']='00'*3309
    elif which=='edge_target': b['edges'][0]['dst']=ids[9]
    elif which=='key': b['nodes'][ids[0]]=b['nodes'][ids[1]]
    elif which=='pop': b['candidates'][0]['sig']='00'*3309
    elif which=='duplicate_edge': b['edges'].append(b['edges'][0])
    elif which=='duplicate_candidate': b['candidates'].append(b['candidates'][0])
    elif which=='self_edge': b['edges'][0]['dst']=b['edges'][0]['src']
    elif which=='unknown_edge': b['edges'][0]['dst']='cc'*32
    elif which=='invalid_type': b['edges'][0]['src']=[]
    else: b['unexpected']=True
    with pytest.raises(Reject): R.verify_snapshot(CTX,b)

@pytest.mark.parametrize('ctx',[('a2'*32,42,'b2'*32),('a1'*32,43,'b2'*32),('a1'*32,42,'b3'*32)])
def test_context_replay(small,ctx):
    with pytest.raises(Reject): R.verify_snapshot(ctx,small[1])


def test_snapshot_order_and_pinning(small):
    _,b,s,*_=small
    reverse={'nodes':dict(reversed(list(b['nodes'].items()))),'edges':b['edges'][::-1],'candidates':b['candidates'][::-1]}
    assert R.verify_snapshot(CTX,reverse,expected=s.digest)==s
    smaller=copy.deepcopy(b); smaller['edges'].pop()
    assert R.verify_snapshot(CTX,smaller).digest!=s.digest
    with pytest.raises(Reject,match='pin mismatch'): R.verify_snapshot(CTX,smaller,expected=s.digest)

@pytest.mark.parametrize('which',['policy','roster','missing','reuse','wrong_edge','cycle','root_as_relay','candidate_as_relay','short','unknown','same_endpoint'])
def test_certificate_tamper(small,which):
    ids,_,s,p,r,c=small; c=copy.deepcopy(c)
    if which=='policy': c['policy']='11'*32
    elif which=='roster': c['roster'][0]=ids[12]
    elif which=='missing': c['routes'].pop()
    elif which=='reuse': c['routes'][0]=c['routes'][1]
    elif which=='wrong_edge': c['routes'][0][-1]=next(x for x in r if x!=c['routes'][0][-1])
    elif which=='cycle': c['routes'][0].insert(1,c['routes'][0][0])
    elif which=='root_as_relay': c['routes'][0].insert(1,ids[0])
    elif which=='candidate_as_relay': c['routes'][0].insert(1,ids[12])
    elif which=='short': c['routes'][0]=c['routes'][0][:1]
    elif which=='unknown': c['routes'][0][0]='cc'*32
    else: c['routes'][0][-1]=c['routes'][0][0]
    with pytest.raises(Reject): R.verify(s,p,r,c)

@pytest.mark.parametrize('which',['duplicate','candidate','too_few','bad_assumption','edge_assumption','bad_k','bad_seats'])
def test_policy_rejects_bad_inputs(small,which):
    ids,_,s,*_=small
    roots=ids[:8]; seats=4; k=2; b=0; g=2
    if which=='duplicate': roots=roots[:-1]+roots[:1]
    elif which=='candidate': roots=roots[:-1]+[ids[12]]
    elif which=='too_few': roots=roots[:-1]
    elif which=='bad_assumption': b=9
    elif which=='edge_assumption': g=-1
    elif which=='bad_k': k=True
    else: seats=5
    with pytest.raises(Reject): R.policy(s,roots,seats,k,bad_roots=b,attack_edges=g)


def test_unsafe_assumption_is_not_green(small):
    ids,_,s,_,r,_=small
    p=R.policy(s,ids[:8],4,2,bad_roots=0,attack_edges=4)
    c=R.build(s,p,r)
    report=R.verify(s,p,r,c)
    assert report['assumed_max_byzantine']==2 and not report['conditional_quorum_safety']


def test_bad_region_exhaustive(small):
    ids,_,s,p,r,c=small
    for mask in range(1<<len(ids)):
        bad={x for j,x in enumerate(ids) if mask>>j&1}
        a=R.actual_cut(s,p,r,bad,c)
        assert a['malicious_seats']<=a['cut_bound']
        if a['assumptions_hold']: assert a['malicious_seats']<=1


def test_real_indistinguishability_single_controller(small):
    # The positive fixture's valid identities all come from one process.
    ids,b,s,p,r,c=small
    assert R.verify_snapshot(CTX,b,expected=s.digest)==s
    assert R.verify(s,p,r,c)['conditional_quorum_safety']
    a=R.actual_cut(s,p,r,set(ids),c)
    assert a['malicious_seats']==4 and not a['assumptions_hold']


def test_different_valid_rosters_not_a_consensus(small):
    ids,_,s,p,r,c=small
    other=[ids[12],*r[1:]]
    alt=R.build(s,p,other)
    assert R.verify(s,p,other,alt)['conditional_quorum_safety']
    assert c['roster']!=alt['roster']
    with pytest.raises(Reject,match='simultaneous'): R.build(s,p,[ids[8],ids[12],ids[10],ids[11]])


def test_two_relay_paths_bottleneck():
    links=[(i,8+i%2) for i in range(4)]+[(j,k) for j in (8,9) for k in (10,11)]+[(4,12),(5,12),(6,13),(7,13)]
    ids,b=make_bundle(14,links,range(10,14))
    s=R.verify_snapshot(CTX,b); p=R.policy(s,ids[:8],4,2,bad_roots=0,attack_edges=2)
    with pytest.raises(Reject,match='simultaneous'): R.build(s,p,ids[10:])


def test_1500_real_pq_aliases_do_not_multiply_three_routes():
    start=126; stop=start+1500
    links=[(i,93+i//3) for i in range(90)]
    links += [(90+i,123+i) for i in range(3)]
    links += [(j,k) for j in range(123,126) for k in range(start,stop)]
    ids,b=make_bundle(stop,links,[*range(93,123),*range(start,stop)])
    s=R.verify_snapshot(CTX,b)
    p=R.policy(s,ids[:93],31,3,bad_roots=0,attack_edges=3)
    r=ids[93:123]+[ids[start]]; c=R.build(s,p,r)
    assert R.verify(s,p,r,c)['assumed_max_byzantine']==1
    a=R.actual_cut(s,p,r,set(ids[123:]),c)
    assert a=={'bad_roots':0,'attack_edges':3,'malicious_seats':1,'cut_bound':1,'assumptions_hold':True}
    assert all(all((ids[j],ids[k]) in s.edges for j in range(123,126)) for k in range(start,stop))
    with pytest.raises(Reject,match='simultaneous'): R.build(s,p,ids[93:122]+ids[start:start+2])


def test_cross_view_different_roster_not_automatically_safe(small):
    ids,_,s,p,r,c=small
    alt=[ids[12],*r[1:]]; ac=R.build(s,p,alt)
    a=R.compare_views(s,p,r,c,s,p,alt,ac)
    assert a['minimum_quorum_intersection']==1
    assert not a['conditional_cross_view_safety']
    assert R.compare_views(s,p,r,c,s,p,r,c)['conditional_cross_view_safety']


def test_cross_view_same_roster_different_roots():
    links=[(i,8+i%4) for i in range(8)]
    ids,b=make_bundle(12,links,range(8,12)); s=R.verify_snapshot(CTX,b)
    pa=R.policy(s,ids[:4],4,1,bad_roots=0,attack_edges=1)
    pb=R.policy(s,ids[4:8],4,1,bad_roots=0,attack_edges=1)
    r=ids[8:]; ca=R.build(s,pa,r); cb=R.build(s,pb,r)
    a=R.compare_views(s,pa,r,ca,s,pb,r,cb)
    assert a['conditional_cross_view_safety'] and not a['global_agreement_proven']
    # Distinct key sets are not proof that the two root groups are independently owned.
    assert not set(pa.roots)&set(pb.roots)


def test_cli_audit_and_pinned_snapshot(tmp_path):
    import json
    from omunta_legacy import rioc_cli as C
    local,d=C.demo(); result=C.audit(local,d)
    assert result==C.audit(local,d,result['certificate'])
    path=tmp_path/'input.json'; path.write_text(json.dumps(d))
    assert C.audit(local,C.read(path))==result
    local['expected_snapshot']='00'*32
    with pytest.raises(Reject): C.audit(local,d)
    path.write_text('{"a":1,"a":2}')
    with pytest.raises(Reject): C.read(path)


def test_cli_missing_pin():
    from omunta_legacy import rioc_cli as C
    local,d=C.demo(); local['expected_snapshot']=None
    with pytest.raises(Reject): C.audit(local,d)


def test_cli_proposal_cannot_replace_local_policy():
    from omunta_legacy import rioc_cli as C
    local,d=C.demo(); d['policy']=local['policy']
    with pytest.raises(Reject,match='untrusted proposal'): C.audit(local,d)


def test_exact_structural_cut_without_knowing_actual_attacker(small):
    import itertools
    ids,_,s,p,r,c=small
    # Independent exhaustive enumeration of all possible compromised regions.
    costs=[]
    for mask in range(1<<len(ids)):
        bad={x for j,x in enumerate(ids) if mask>>j&1}
        costs.append((bad,len(bad&set(p.roots))+sum(a not in bad and b in bad for a,b in s.edges)))
    for targets in itertools.combinations(r,2):
        expected=min(cost for region,cost in costs if set(targets)<=region)
        result=R.minimum_target_cut(s,p,r,c,targets)
        assert result['minimum_structural_budget']==expected
        assert expected>=4 and not result['objective_independence_proven']
