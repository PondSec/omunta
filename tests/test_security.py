import copy,itertools,pickle,os,subprocess,sys,json
import pytest
from omunta_legacy.codec import *
from omunta_legacy.secure import SealKey
from omunta_legacy.ledger import *
from omunta_legacy.witness import Witness,new_view_ok
from omunta_legacy.client import *
from omunta_legacy.graph import edge,admission


def test_native_zeroization():
    k=SealKey('ab'*32,'cd'*32); p=k.public; m=seal_msg('ef'*32,'cd'*32,'aa'*32)
    s=k.sign(m); assert verify(p,m,s) and k.sign(m)==s
    with pytest.raises(Reject): k.sign(seal_msg('ef'*32,'cd'*32,'bb'*32))
    with pytest.raises(Reject): k.sign(status_msg('ef'*32,'cd'*32,'bb'*32))
    for f in [copy.copy,copy.deepcopy,pickle.dumps]:
        with pytest.raises(TypeError): f(k)
    k.destroy(); assert k.wiped and not k.alive and k._ptr is None
    k.destroy()
    with pytest.raises(Reject): k.sign(m)

def test_key_domains():
    k=SealKey('ab'*32,'cd'*32)
    try:
        for m in [msg('vote','ab'*32,'cd'*32,'aa'*32),seal_msg('ef'*32,'ff'*32,'aa'*32),enroll_pop('ff'*32,'cd'*32,k.public)]:
            with pytest.raises(Reject): k.sign(m)
        assert verify(k.public,enroll_pop('ab'*32,'cd'*32,k.public),k.sign(enroll_pop('ab'*32,'cd'*32,k.public)))
    finally: k.destroy()

def test_genesis_pin_and_zero(lab):
    assert lab.ledger().total==0
    g=copy.deepcopy(lab.g); g['base']['initial_units']=1
    with pytest.raises(Reject): Ledger(g,lab.pin)
    with pytest.raises(Reject): Ledger(g,H(g))

def test_supply_and_double_spend(lab):
    lab.mint(); s=lab.coin(); a=lab.spend(s); b=lab.spend(s,2)
    old=list(lab.records); r=finalize(lab.g,old,a,lab.nodes); lab.records.append(r)
    assert lab.ledger().total==INITIAL
    assert s['id'] not in lab.ledger().unspent
    with pytest.raises(Reject): finalize(lab.g,old,b,lab.nodes)
    with pytest.raises(Reject): Ledger(lab.g,lab.pin,old+[r,r])
    assert fresh(lab.g,old,s['id'],lab.nodes)['state']=='VERIFIED_PREFIX'

@pytest.mark.parametrize('tamper',['amount','owner','chain','nonce','owner_sig','bundle','duplicate_seal','history','commit','seal','view'])
def test_tampering(lab,tamper):
    lab.mint(); s=lab.coin(); b=lab.spend(s); rec=finalize(lab.g,lab.records,b,lab.nodes); r=copy.deepcopy(rec); c=r['body']['core']
    if tamper=='amount': c['outputs'][0]['units']+=1
    elif tamper=='owner': c['outputs'][0]['owner']=pub(lab.wallets[3])
    elif tamper=='chain': c['chain']='11'*32
    elif tamper=='nonce': c['nonce']='11'*32
    elif tamper=='owner_sig': r['body']['owner_sig']='00'*64
    elif tamper=='bundle': r['body']['bundles'][0][0]['pop']='00'*64
    elif tamper=='duplicate_seal': r['body']['bundles'][0][1]=r['body']['bundles'][0][0]
    elif tamper=='history': r['body']['core']['input']='22'*32
    elif tamper=='commit': r['receipt']['commit']['sigs'].pop('0'); r['receipt']['commit']['sigs'].pop('1'); r['receipt']['commit']['sigs'].pop('2')
    elif tamper=='seal': r['receipt']['seals']['0']='00'*64
    elif tamper=='view': r['receipt']['commit']['view']=1
    with pytest.raises(Reject): Ledger(lab.g,lab.pin,lab.records+[r])

def test_five_live_enroll_and_two_steps(lab):
    lab.mint(); s=lab.coin(); honest=lab.nodes[:5]; b=lab.spend(s,peers=honest)
    assert all(sum(x is not None for x in bundle)==5 for bundle in b['bundles'])
    lab.records.append(finalize(lab.g,lab.records,b,honest)); s=next(x for x in lab.ledger().unspent.values() if x['id']==child_id(b['core'],0))
    c=lab.spend(s,2,peers=honest,owner=lab.wallets[1]); lab.records.append(finalize(lab.g,lab.records,c,honest))
    assert lab.ledger().total==INITIAL

def test_four_live_no_finality(lab):
    lab.mint(); s=lab.coin(); b=lab.spend(s)
    with pytest.raises(Reject): finalize(lab.g,lab.records,b,lab.nodes[:4])
    with pytest.raises(Reject): lab.spend(s,peers=lab.nodes[:4])

def test_time_gate(lab):
    lab.mint(); s=next(x for x in lab.ledger().unspent.values() if x['kind']=='mint'); b=make_body(lab.g,s,make_core(lab.g,s,'mint'),lab.nodes)
    for dt in [0,299]:
        lab.now=lab.g['base']['start_unix']+dt
        with pytest.raises(Reject): finalize(lab.g,lab.records,b,lab.nodes,max_epoch=1)
    lab.now=lab.g['base']['start_unix']+300
    lab.records.append(finalize(lab.g,lab.records,b,lab.nodes,max_epoch=1)); assert lab.ledger().total==2*INITIAL

def test_split_conservation(lab):
    lab.mint(); s=lab.coin(); b=make_body(lab.g,s,make_core(lab.g,s,'spend',[{'owner':pub(lab.wallets[1]),'units':s['units']-1},{'owner':s['owner'],'units':1}]),lab.nodes,lab.wallets[0]); lab.records.append(finalize(lab.g,lab.records,b,lab.nodes)); assert lab.ledger().total==INITIAL and sum(x['units'] for x in lab.ledger().unspent.values() if x['kind']=='coin')==INITIAL

def q_prepare(lab,b,peers=None,view=0,changes=None):
    peers=lab.nodes[:7] if peers is None else peers; changes={} if changes is None else changes
    a={}
    for w in peers:
        x=w.prepare(lab.g,lab.pin,lab.records,b,view,changes,0); a[x['slot']]=x['sig']
    return qc('prepare',view,decision(b),a)
def q_commit(lab,b,pc,peers=None):
    a={}
    for w in lab.nodes[:7] if peers is None else peers:
        x=w.commit(lab.g,lab.pin,lab.records,b,pc,0); a[x['slot']]=x['sig']
    return qc('commit',pc['view'],decision(b),a)

def test_view_change_unblocks_split_votes(lab):
    lab.mint(); s=lab.coin(); a=lab.spend(s); b=lab.spend(s,2)
    q_prepare(lab,a,lab.nodes[:3]); q_prepare(lab,b,lab.nodes[3:5]);
    changes=change_view(lab.g,lab.records,s['id'],1,lab.nodes[:5]); assert len(changes)==5
    lab.records.append(finalize(lab.g,lab.records,a,lab.nodes[:5],view=1,changes=changes)); assert lab.ledger().total==INITIAL

def test_view_change_preserves_prepared(lab):
    lab.mint(); s=lab.coin(); a=lab.spend(s); b=lab.spend(s,2)
    pc=q_prepare(lab,a,lab.nodes[:5]); q_commit(lab,a,pc,lab.nodes[:3]); changes=change_view(lab.g,lab.records,s['id'],1,lab.nodes[:5]); assert len(changes)==5
    assert not new_view_ok(changes,s,lab.pin,1,decision(b))
    with pytest.raises(Reject): finalize(lab.g,lab.records,b,lab.nodes[:5],view=1,changes=changes)
    lab.records.append(finalize(lab.g,lab.records,a,lab.nodes[:5],view=1,changes=changes))

@pytest.mark.parametrize('stage',['before_stage','after_stage','after_wipe','after_release'])
def test_fault_and_retry(lab,stage):
    lab.mint(); s=lab.coin(); b=lab.spend(s); pc=q_prepare(lab,b); cc=q_commit(lab,b,pc); w=lab.nodes[0]; old=w.keys[s['id']]
    def fault(point):
        if point==stage: raise RuntimeError('injected')
    w.fault=fault
    with pytest.raises(RuntimeError): w.seal(lab.g,lab.pin,lab.records,b,cc,0)
    w.fault=None; x=w.seal(lab.g,lab.pin,lab.records,b,cc,0); y=w.seal(lab.g,lab.pin,lab.records,b,cc,0)
    assert x==y and old.wiped and not old.alive and w._row(s['id'])['released']
    lab.records.append(recover(lab.g,lab.records,b,lab.nodes)); assert lab.ledger().total==INITIAL

def test_recovery_after_restart(lab):
    lab.mint(); s=lab.coin(); b=lab.spend(s); pc=q_prepare(lab,b); cc=q_commit(lab,b,pc)
    for w in lab.nodes[:3]: w.seal(lab.g,lab.pin,lab.records,b,cc,0)
    w=lab.nodes[0]; p=w.path; w.close(); lab.nodes[0]=Witness(p,clock=lambda:lab.now)
    r=recover(lab.g,lab.records,b,lab.nodes); lab.records.append(r); assert lab.ledger().total==INITIAL
    with pytest.raises(Reject): lab.nodes[0].enroll(lab.pin,s['id'])

def test_no_recreate_lost_key(lab):
    s=next(iter(lab.ledger().unspent.values())); w=lab.nodes[0]; p=w.path; w.close(); lab.nodes[0]=Witness(p,clock=lambda:lab.now)
    with pytest.raises(Reject): lab.nodes[0].enroll(H(lab.g['base']),s['id'])
    assert not lab.nodes[0].keys

def proof(lab,s,new,slot=0,n=5):
    paths=[]
    for w in lab.nodes[:n]:
        ks=[w.public,new.public]; paths.append({'keys':ks,'sigs':[sign(w.identity,edge(lab.pin,s['id'],slot,new.public,*ks))]})
    return paths

def test_coin_and_mint_handoff(lab):
    lab.mint(); s=lab.coin(); new=lab.add(); new_pay=Ed25519PrivateKey.generate(); peers=lab.nodes[1:]; p=proof(lab,s,new)
    core=make_core(lab.g,s,'handoff',replacement={'slot':0,'candidate':new.public,'proof':p,'payout':None})
    body=make_body(lab.g,s,core,peers); old=list(lab.records); lab.records.append(finalize(lab.g,old,body,lab.nodes[:7])); t=lab.coin(); assert t['units']==s['units'] and t['roster'][0]==new.public
    with pytest.raises(Reject): admission(lab.pin,t['id'],0,new.public,s['roster'],p)
    b=lab.spend(t,peers=peers); lab.records.append(finalize(lab.g,lab.records,b,peers)); assert lab.ledger().total==INITIAL
    m=next(x for x in lab.ledger().unspent.values() if x['kind']=='mint'); core=make_core(lab.g,m,'mint_handoff',replacement={'slot':0,'candidate':new.public,'proof':proof(lab,m,new),'payout':pub(new_pay)})
    body=make_body(lab.g,m,core,peers); lab.records.append(finalize(lab.g,lab.records,body,lab.nodes[:7])); t=next(x for x in lab.ledger().unspent.values() if x['kind']=='mint'); assert t['epoch']==m['epoch'] and lab.ledger().total==INITIAL and t['payouts'][0]==pub(new_pay)
    lab.now+=300; lab.mint(peers,max_epoch=1); assert lab.ledger().total==2*INITIAL and any(x.get('owner')==pub(new_pay) for x in lab.ledger().unspent.values())

def test_tap_bad_paths(lab):
    s=next(iter(lab.ledger().unspent.values())); new=lab.add(); p=proof(lab,s,new)
    admission(lab.pin,s['id'],0,new.public,s['roster'],p)
    for bad in [p[:4],p[:4]+[p[0]],p[:4]+[{'keys':p[4]['keys'],'sigs':['00'*64]}]]:
        with pytest.raises(Reject): admission(lab.pin,s['id'],0,new.public,s['roster'],bad)

class Liar:
    def __init__(self,w): self.public=w.public
    def __getattr__(self,name): return lambda *a:{'slot':'0','sig':'00'*64}
def test_byzantine_reply_cannot_poison_quorum(lab):
    lab.mint(); s=lab.coin(); b=lab.spend(s,peers=lab.nodes[:5]+[Liar(w) for w in lab.nodes[5:7]])
    r=finalize(lab.g,lab.records,b,lab.nodes[:5]+[Liar(w) for w in lab.nodes[5:7]]); assert len(r['receipt']['seals'])==5

def test_independent_branches_order_independent_even_with_bad_key_reuse(lab):
    lab.mint(); a,b=lab.coin(0),lab.coin(1); old=list(lab.records)
    x=lab.spend(a,2,peers=lab.nodes[:5]); y=lab.spend(b,3,peers=lab.nodes[:5],owner=lab.wallets[1])
    reused=Ed25519PrivateKey.generate(); pk=pub(reused); bad=lab.nodes[5].identity
    for body in [x,y]:
        oid=child_id(body['core'],0)
        body['bundles'][0][5]={'key':pk,'sig':sign(bad,enroll_msg(lab.pin,oid,pk)),'pop':sign(reused,enroll_pop(lab.pin,oid,pk))}
    r1=finalize(lab.g,old,x,lab.nodes[:5]); r2=finalize(lab.g,old,y,lab.nodes[:5]);
    l1=Ledger(lab.g,lab.pin,old+[r1,r2]); l2=Ledger(lab.g,lab.pin,old+[r2,r1]);
    assert l1.unspent==l2.unspent and l1.total==l2.total==INITIAL and l1.reuse_warnings==l2.reuse_warnings=={pk}

def test_bootstrap_90_malicious_logical_relays(lab):
    # The 90 identities cannot vote. 30 give alternate genesis, 30 corrupt receipts,
    # 30 valid but stale prefixes. Ten honest relays provide the current history.
    root=next(iter(lab.ledger().unspent.values())); lab.mint(); latest=lab.records; bad_g=copy.deepcopy(lab.g); bad_g['base']['nonce']='00'*32
    bad_r=copy.deepcopy(latest); bad_r[0]['receipt']['seals']['0']='00'*64
    rejected=stale=current=0
    for i in range(100):
        g=bad_g if i<30 else lab.g; records=bad_r if 30<=i<60 else [] if 60<=i<90 else latest
        try: state=Ledger(g,lab.pin,records)
        except Reject: rejected+=1; continue
        if state.total==0: stale+=1
        elif state.total==INITIAL: current+=1
        else: raise AssertionError('unexpected supply')
    assert (rejected,stale,current)==(60,30,10)
    assert fresh(lab.g,[],root['id'],lab.nodes)['state']=='VERIFIED_PREFIX'

def test_two_fast_clocks_cannot_mint_early(lab):
    lab.mint(); s=next(x for x in lab.ledger().unspent.values() if x['kind']=='mint'); b=make_body(lab.g,s,make_core(lab.g,s,'mint'),lab.nodes)
    for w in lab.nodes[5:7]: w.clock=lambda:lab.now+1000000
    with pytest.raises(Reject): finalize(lab.g,lab.records,b,lab.nodes,max_epoch=1)
    lab.now+=300; lab.records.append(finalize(lab.g,lab.records,b,lab.nodes,max_epoch=1)); assert lab.ledger().total==2*INITIAL

def test_five_key_child_one_lost_cannot_be_unsafely_reset(lab):
    lab.mint(); s=lab.coin(); b=lab.spend(s,peers=lab.nodes[:5]); lab.records.append(finalize(lab.g,lab.records,b,lab.nodes[:5])); child=lab.ledger().unspent[child_id(b['core'],0)]
    w=lab.nodes[0]; p=w.path; w.close(); lab.nodes[0]=Witness(p,clock=lambda:lab.now)
    c=lab.spend(child,2,owner=lab.wallets[1]);
    with pytest.raises(Reject): finalize(lab.g,lab.records,c,lab.nodes)
    assert fresh(lab.g,lab.records,child['id'],lab.nodes)['state']=='VERIFIED_PREFIX'
