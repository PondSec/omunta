import itertools
import random
from dataclasses import replace
from types import SimpleNamespace
import pytest
from omunta_legacy import resilience as R, hybrid_quorum as H, regional_quorum as A, pq, policy
from omunta_legacy.codec import Reject


def oracle(p, actions, goal):
    n=p.n
    quorums=[x for x in range(1<<n) if p.quorum(i for i in range(n) if x>>i&1)]
    # Keep only minimal quorums: all supersets have >= their intersection.
    minimal=[q for q in quorums if not any((q^(1<<k)) in quorums for k in range(n) if q>>k&1)]
    splits={a&b for a in minimal for b in minimal}
    best=None
    for mask in range(1<<len(actions)):
        sel=[a for i,a in enumerate(actions) if mask>>i&1];cost=sum(a.cost for a in sel)
        if best is not None and cost>=best: continue
        bad={k for a in sel for k in a.keys};bits=sum(1<<k for k in bad)
        if goal=='safety': ok=any((bits&s)==s for s in splits)
        else: ok=not p.capacity(bad)
        if ok: best=cost
    return best


def singles(n,cost=1):return [R.Action(f'key{i}',(i,),cost,'key') for i in range(n)]

def check_result(p,res,actions,goal):
    if res['status']=='model_infeasible': assert res['minimum'] is None;return
    assert res['status']=='solver_optimal'
    w=res['witness']; selected=[a for a in actions if a.name in w['actions']]
    bad={k for a in selected for k in a.keys}
    assert w['cost']==res['minimum']==sum(a.cost for a in selected)
    assert set(w['affected_keys'])==bad
    if goal=='safety':
        a=set(w['first']);b=set(w['second']);assert p.quorum(a) and p.quorum(b) and a&b<=bad
    else: assert not p.capacity(bad)


@pytest.mark.parametrize('sizes,mode,safety,blocking',[
    ([31]*7,'regional',33,33),([31]*7,'flat',73,73),([31]*7,'hybrid',73,33),
    ([90,4,3,3],'regional',5,2),([90,4,3,3],'flat',34,34),([90,4,3,3],'hybrid',34,2),
    ([7]*4,'regional',6,6),([7]*4,'hybrid',10,6),([1],'flat',1,1),([4]*4,'hybrid',6,4),
])
def test_independent_minima(sizes,mode,safety,blocking):
    p=R.shape(sizes,mode);bound=R.independent_bounds(p)
    assert bound['safety_lower_keys']<=safety
    assert bound['blocking_exact_keys']==blocking
    x=R.independent_minimum(p);assert x['minimum']==safety
    w=x['witness'];assert p.quorum(w['first']) and p.quorum(w['second'])
    assert set(w['intersection'])<=set(w['affected_keys'])


@pytest.mark.parametrize('seed',range(24))
def test_overlapping_cost_oracle(seed):
    rng=random.Random(1616+seed);sizes=[rng.randrange(1,4) for _ in range(rng.randrange(1,4))]
    p=R.shape(sizes,('flat','regional','hybrid')[seed%3]);actions=[]
    for i in range(rng.randrange(1,8)):
        keys=tuple(k for k in range(p.n) if rng.random()<.45)
        if keys: actions.append(R.Action(f'domain{i}',keys,rng.randrange(1,8),'domain'))
    for goal in ('safety','blocking'):
        actual=R.minimum_attack(p,actions,goal);assert actual['minimum']==oracle(p,actions,goal)
        check_result(p,actual,actions,goal)


@pytest.mark.parametrize('mode',['flat','regional','hybrid'])
def test_shared_owner_counterexample(mode):
    p=R.shape([31]*7,mode); actions=singles(p.n,100)+[R.Action('one-owner',tuple(range(p.n)),1,'operator')]
    for g in ('safety','blocking'):
        result=R.minimum_attack(p,actions,g); assert result['minimum']==1
        check_result(p,result,actions,g)


def test_overlapping_actions_no_double_count():
    p=R.shape([7],'flat'); a=[R.Action('one',(0,1),1),R.Action('two',(1,2),1)]
    assert R.minimum_attack(p,a,'safety')['minimum']==2
    assert R.minimum_attack(p,[R.Action('one',(0,1),1),R.Action('two',(0,1),1)],'safety')['status']=='model_infeasible'


def test_uncovered_model_infeasible_not_general_security():
    p=R.shape([7]);assert R.minimum_attack(p,[],'safety')['status']=='model_infeasible'
    assert R.minimum_attack(p,[],'blocking')['status']=='model_infeasible'


@pytest.mark.parametrize('make',[
    lambda:R.Shape((4,),(2,),1,0),lambda:R.Shape((4,),(3,),0,2),lambda:R.Shape((4,),(3,),0,0),
    lambda:R.Shape((4,),(3,),True,3),lambda:R.shape([]),lambda:R.Action('x',(1,1),1),
    lambda:R.Action('x',(1,),0),lambda:R.Action('x',(True,),1),lambda:R.Action('x',(2,1),1),
])
def test_strict_inputs(make):
    with pytest.raises(Reject):make()


def test_duplicate_action_and_scope():
    p=R.shape([4]);a=R.Action('a',(0,),1)
    for invalid in ([a,a],[R.Action('b',(4,),1)]):
        with pytest.raises(Reject):R.minimum_attack(p,invalid)


def test_growth_gate_good_and_bad():
    p=R.shape([4]);new=R.shape([7]);old_actions=singles(4)
    ok=R.transition_gate(p,new,old_actions,singles(7),safety_floor=2,blocking_floor=2)
    assert ok['meets_modeled_gate'] and not ok['admission_authorized']
    bad=R.transition_gate(p,new,old_actions,singles(7)+[R.Action('new-common-owner',tuple(range(7)),1)],safety_floor=2,blocking_floor=2)
    assert not bad['meets_modeled_gate'];assert len(bad['reasons'])==2
    for changed in (singles(7,2),singles(7)[1:]):
        with pytest.raises(Reject):R.transition_gate(p,new,old_actions,changed,safety_floor=1,blocking_floor=1)


def test_growth_gate_no_proof_for_incomplete_model():
    p=R.shape([4]);a=[R.Action('a',(0,),1)]
    assert not R.transition_gate(p,p,a,a,safety_floor=1,blocking_floor=1)['meets_modeled_gate']


def test_timeout_never_counted_as_minimum(monkeypatch):
    p=R.shape([4]);monkeypatch.setattr(R._MILP,'solve',lambda *args:SimpleNamespace(status=1,x=None))
    assert R.independent_minimum(p)['status']=='unknown'
    assert not R.transition_gate(p,p,singles(4),singles(4),safety_floor=1,blocking_floor=1)['meets_modeled_gate']


def test_reward_conservation_and_halving():
    start=policy.HALVING-2;rounds=5;seats=31
    amounts=[R.reward_exposure(start,rounds,seats,k)['nominal_future_atoms'] for k in range(seats)]
    assert sum(amounts)==sum(policy.reward(e) for e in range(start,start+rounds))
    assert max(amounts)-min(amounts)<=rounds
    a=R.reward_exposure(0,288,31,0,5000,5000)
    assert a['expected_owner_loss_atoms_floor']==a['nominal_future_atoms']//4
    assert a['guaranteed_attacker_loss_atoms']==0
    assert R.reward_exposure(0,288,31,0,0,10000)['expected_owner_loss_atoms_floor']==0


CHAIN='ab'*32; OBJ='cd'*32; PIN='ef'*32; X='01'*32;Y='02'*32


def make(sizes,epoch=0):
    pairs=[[pq.keypair() for _ in range(n)] for n in sizes]
    p=A.policy(epoch,[A.region(f'r{i:02}',[pk for pk,sk in ps]) for i,ps in enumerate(pairs)])
    return p,{pk:sk for ps in pairs for pk,sk in ps}


def keys(p):return [k for region in p.regions for k in region.keys]

def signed(s,pr,secrets,ids,role='commit',successor=None):
    p=s.policy if role=='commit' else successor;ks=keys(p)
    return [H.vote(secrets[ks[i]],s,pr,role,successor) for i in ids]


@pytest.fixture(scope='module')
def real():
    p,ss=make([31]*7);return p,ss,H.initial_state(CHAIN,OBJ,PIN,p)


def test_real_regional_33_attack_blocked_hybrid(real):
    p,ss,s=real;reg=A.initial_state(CHAIN,OBJ,PIN,p)
    ids=A.certificate_witness([31]*7,[21]*7,5,[11,11,11,0,0,0,0]);a,b=ids
    def rcert(pr,idx):return [A.vote(ss[p.regions[i].keys[j]],reg,pr) for i,j in sorted(idx)]
    pa=A.proposal(reg,X);pb=A.proposal(reg,Y)
    av=rcert(pa,a);bv=rcert(pb,b)
    assert A.verify_certificate(reg,pa,av) and A.verify_certificate(reg,pb,bv)
    ha=H.proposal(s,X);hb=H.proposal(s,Y)
    for pr,ix in ((ha,a),(hb,b)):
        with pytest.raises(Reject): H.verify_certificate(s,pr,signed(s,pr,ss,[i*31+j for i,j in sorted(ix)]))
    # A true 73-key conflict is still possible. Show rather than conceal it.
    w=R.independent_minimum(H.shape(p))['witness'];assert len(w['intersection'])==73
    x=signed(s,ha,ss,w['first']);y=signed(s,hb,ss,w['second'])
    assert H.verify_certificate(s,ha,x) and H.verify_certificate(s,hb,y)
    dx={v['key']:v for v in x};dy={v['key']:v for v in y}
    k=next(iter(dx.keys()&dy.keys()));eid=H.equivocation(s,ha,dx[k],hb,dy[k])
    assert eid==H.equivocation(s,hb,dy[k],ha,dx[k])
    with pytest.raises(Reject): H.equivocation(s,ha,dx[k],ha,dx[k])


def test_real_hybrid_rejects_flat_only_and_cross_protocol(real):
    p,ss,s=real;pr=H.proposal(s,X)
    # 145 votes but only four regions reach 21 (4*31+21 distributed as 11+10).
    idx=list(range(124))+list(range(124,135))+list(range(155,165))
    assert len(idx)==145
    with pytest.raises(Reject):H.verify_certificate(s,pr,signed(s,pr,ss,idx))
    reg=A.initial_state(CHAIN,OBJ,PIN,p);rp=A.proposal(reg,X)
    # A 145-vote ARQ certificate cannot be replayed into the new domain.
    rids=range(145);ks=keys(p);rv=[A.vote(ss[ks[i]],reg,rp) for i in rids]
    with pytest.raises(Reject):H.verify_certificate(s,pr,rv)


def test_real_rotation_and_fraud():
    p,ss=make([4]*4);s=H.initial_state(CHAIN,OBJ,PIN,p);new,ns=make([4]*7,1)
    pr=H.proposal(s,X,new);old=signed(s,pr,ss,range(16),successor=new);ready=signed(s,pr,ns,range(28),'ready',new)
    state=H.verify_transition(s,pr,old,new,ready);assert state.policy==new and state.step==1
    with pytest.raises(Reject):H.verify_transition(s,pr,old,new,ready[:9])
    with pytest.raises(Reject):H.verify_transition(s,pr,old,new,old)
    with pytest.raises(Reject):H.verify_certificate(s,pr,old[:-1]+old[:1],successor=new)
    with pytest.raises(Reject):H.verify_certificate(replace(s,step=1),pr,old,successor=new)
    with pytest.raises(Reject):H.verify_certificate(s,pr,old[:-1]+[dict(old[-1],sig='00'*3309)],successor=new)
    pr2=H.proposal(state,Y);assert H.verify_transition(state,pr2,signed(state,pr2,ns,range(28))).step==2
    with pytest.raises(Reject):H.verify_certificate(state,pr2,old)


def test_distinct_growth_cost_models():
    p=R.shape([4]);q=R.shape([7]);old=singles(4);new=singles(7)
    s=R.growth_gate(p,q,old,new,old,new+[R.Action('all-offline',tuple(range(7)),1)],safety_floor=2,blocking_floor=2)
    assert s['results']['safety']['new']['minimum']==3
    assert s['results']['blocking']['new']['minimum']==1
    assert not s['meets_modeled_gate'] and len(s['reasons'])==1


def test_cli_audit_strict_scenario(tmp_path,capsys):
    import json
    from omunta_legacy.resilience_cli import main,load
    p=R.shape([4]);path=tmp_path/'scenario.json'
    data={'shape':p.wire(),'safety_actions':[dict(name=a.name,keys=list(a.keys),cost=a.cost,kind=a.kind) for a in singles(4)],
          'blocking_actions':[dict(name='provider',keys=[0,1,2,3],cost=1,kind='offline')]}
    path.write_text(json.dumps(data));main(['audit',str(path)])
    got=json.loads(capsys.readouterr().out);assert got['safety']['minimum']==2 and got['blocking']['minimum']==1
    assert not got['admission_authorized']
    data['invented']=True;path.write_text(json.dumps(data))
    with pytest.raises(Reject):load(path)


def test_churn_limit_and_delay():
    from omunta_legacy.admission_pacing import Pace,audit_transition,entry_only_delay
    p,ss=make([4]*4);new,ns=make([4]*4,1)
    k,_=pq.keypair();r0=A.region(p.regions[0].name,list(p.regions[0].keys[1:])+[k]);p2=A.policy(1,[r0,*p.regions[1:]])
    def audit(q,now,pace=Pace()):return audit_transition(p,q,last_certified_round=0,verified_round=now,pace=pace)
    assert audit(p2,288)['meets_pacing_gate']
    assert not audit(p2,287)['meets_pacing_gate']
    assert not audit(new,999999)['meets_pacing_gate'] # cannot accumulate unused seats
    assert not audit(A.policy(1,p.regions),288)['meets_pacing_gate']
    # Moving a key across two labels consumes churn even if no key is new.
    r1,r2=p.regions[:2];swap=A.policy(1,[A.region(r1.name,[r2.keys[0],*r1.keys[1:]]),A.region(r2.name,[r1.keys[0],*r2.keys[1:]]),*p.regions[2:]])
    assert audit(swap,288)['moved']==2 and not audit(swap,288)['meets_pacing_gate']
    assert audit(swap,288,Pace(max_changes=2))['meets_pacing_gate']
    assert entry_only_delay(11,0)['minimum_finalized_rounds']==3168
    assert entry_only_delay(11,10)['minimum_finalized_rounds']==288
    assert entry_only_delay(11,11)['minimum_finalized_rounds']==0
    assert not entry_only_delay(11,0)['existing_key_compromise_delay_guaranteed']


def test_certificate_size_and_budget():
    from omunta_legacy.codec import encode
    p=R.shape([31]*7);b=R.certificate_budget(p)
    assert b['minimum_votes']==145
    assert b['raw_signature_bytes']==145*3309
    assert b['minimum_vote_array_json_bytes']==len(encode([{'key':'0'*64,'sig':'0'*6618}]*145))
    assert b['within_native_roster_limits'] and b['within_legacy_wire_limit']
    big=R.certificate_budget(R.shape([301]*301))
    assert big['minimum_votes']==60401 and not big['within_native_roster_limits'] and not big['within_legacy_wire_limit']


def test_deterrence_is_not_guaranteed():
    r=R.minimum_attack(R.shape([7]),singles(7,10))
    assert r['minimum']==30
    assert R.deterrence_margin(r,10,2)['model_cost_exceeds_target']
    assert not R.deterrence_margin(r,10,3)['model_cost_exceeds_target']
    assert not R.deterrence_margin(r,10,2)['economic_security_proven']
    assert not R.deterrence_margin(R.minimum_attack(R.shape([7]),[]),10)['model_cost_exceeds_target']
