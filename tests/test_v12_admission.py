"""Real PQ admission tests; synthetic states explicitly distinguished from signed history."""
import copy
import pytest
from omunta_legacy import pq, v11_ledger as L, v11_bft as B, v12_admission as A
from omunta_legacy.codec import Reject, encode, MAX_WIRE
from omunta_legacy.policy import INITIAL, ROUND_SECONDS, reward

class Case:
    def __init__(self,n=7):
        self.keys=[pq.keypair() for _ in range(n)]
        self.pays=[pq.keypair() for _ in range(n)]
        self.g=A.genesis([p for p,k in self.keys],[p for p,k in self.pays],start_unix=1000)
        self.pin=L.digest(self.g)
        self.state=L.validate_genesis(self.g,self.pin)
        # Synthetic eligible state for local rule tests; not a claimed ledger prefix.
        self.state['epoch']=A.COOLDOWN
        self.candidate=pq.keypair(); self.payout=pq.keypair()
    def application(self,slot=0):
        return A.make_application(self.pin,self.state,slot,self.candidate[0],self.payout[0])
    def proof(self,c=None,slots=None,keys=None):
        c=self.application() if c is None else c
        a=A.prove_application(c,self.candidate[1],self.payout[1]); slots=range(L.quorum(len(self.keys))) if slots is None else slots; keys=self.keys if keys is None else keys
        return A.attach(c,a,{str(i):A.endorse(c,a,str(i),keys[i][1]) for i in slots})
    def ready(self,c,slot=0):
        keys=list(self.keys); keys[slot]=self.candidate
        return {str(i):pq.sign(k,L.ready_msg(self.pin,self.state['id'],L.value(c))) for i,(p,k) in enumerate(keys[:L.quorum(len(keys))])}
    def checked(self,c): return L.check_core(self.g,self.pin,self.state,c)

@pytest.fixture(scope='module')
def case(): return Case()

@pytest.mark.parametrize('n',[4,7,16,31,61])
def test_real_pq_sponsor_quorum(n):
    w=Case(n); c=w.proof(); next_state=w.checked(c)[0]
    assert len(next_state['config']['roster'])==n
    assert next_state['epoch']==A.COOLDOWN and next_state['last_rotation_epoch']==A.COOLDOWN
    assert len(next_state['used_key_tags'])==2*n+2
    assert L.validate_body(w.g,w.pin,w.state,L.body(c,ready=w.ready(c)))==[next_state]
    assert len(encode(c))<MAX_WIRE
    print(f'N={n}: admission core {len(encode(c))} bytes, q={L.quorum(n)}')

@pytest.mark.parametrize('attack',['missing','few','duplicate_slot','bad_slot','unknown_slot','bool_slot','wrong_signature','wrong_candidate','wrong_payout','nonce','chain','parent','swap_sigs','application_mutation','wrong_role','outsiders','payout_redirect','multi_replace','expand','shrink','permute','payout_only','old_key_reuse','prior_key_reuse','cooldown','coin','legacy_body','immature_sponsors'])
def test_attack(case,attack):
    w=case; c=w.proof(); s=copy.deepcopy(w.state); a=c['admission']; sponsors=a['sponsors']; cfg=c['next']
    if attack=='missing': del c['admission']
    elif attack=='few': sponsors.pop('0')
    elif attack=='duplicate_slot': sponsors['1']=sponsors['0']
    elif attack=='bad_slot': sponsors['01']=sponsors.pop('1')
    elif attack=='unknown_slot': sponsors['1500']=sponsors.pop('1')
    elif attack=='bool_slot': sponsors[True]=sponsors.pop('1')
    elif attack=='wrong_signature': sponsors['0']='00'*pq.SIG_BYTES
    elif attack=='wrong_candidate': cfg['roster'][0]=pq.keypair()[0]
    elif attack=='wrong_payout': cfg['payouts'][0]=pq.keypair()[0]
    elif attack=='nonce': c['nonce']='99'*32
    elif attack=='chain': c['chain']='99'*64
    elif attack=='parent': c['input']='99'*64
    elif attack=='swap_sigs': sponsors['0'],sponsors['1']=sponsors['1'],sponsors['0']
    elif attack=='application_mutation': a['application']['payout']='00'*pq.SIG_BYTES
    elif attack=='wrong_role': a['application']['payout']=a['application']['candidate']
    elif attack=='outsiders': sponsors['0']=A.endorse(c,a['application'],'0',w.candidate[1])
    elif attack=='payout_redirect': cfg['payouts'][1]=pq.keypair()[0]
    elif attack=='multi_replace': cfg['roster'][1]=pq.keypair()[0]; cfg['payouts'][1]=pq.keypair()[0]
    elif attack=='expand': cfg['roster'] += [pq.keypair()[0] for _ in range(3)]; cfg['payouts'] += [pq.keypair()[0] for _ in range(3)]
    elif attack=='shrink': cfg['roster']=cfg['roster'][:4]; cfg['payouts']=cfg['payouts'][:4]
    elif attack=='permute': cfg['roster'][1],cfg['roster'][2]=cfg['roster'][2],cfg['roster'][1]
    elif attack=='payout_only': cfg['roster'][0]=s['config']['roster'][0]
    elif attack=='old_key_reuse': cfg['roster'][0]=s['config']['payouts'][0]
    elif attack=='prior_key_reuse': s['used_key_tags'].append(A.key_tag(w.candidate[0]))
    elif attack=='cooldown': s['epoch']-=1
    elif attack=='coin': s['kind']='coin'; s['units']=100; s['owner']=w.pays[0][0]
    elif attack=='legacy_body': c['admission']={}
    elif attack=='immature_sponsors': s['seat_since'][:3]=[s['epoch']]*3
    with pytest.raises(Reject): L.check_core(w.g,w.pin,s,c)

def test_direct_old_quorum_cannot_bypass_public_admission(case):
    w=case; c=w.application(); b=L.body(c,ready=w.ready(c)); v=L.value(c)
    q=B.mkqc('commit',0,v,{str(i):pq.sign(k,L.vote_msg(w.pin,w.state['id'],'commit',0,v)) for i,(p,k) in enumerate(w.keys[:5])})
    assert L.qc_ok(q,w.state,w.pin,'commit',v)
    with pytest.raises(Reject): L.validate_body(w.g,w.pin,w.state,b)

def test_1500_real_pq_candidate_keys_cannot_amplify_two_sponsors():
    w=Case(); attacker_keys=[pq.keypair() for _ in range(1500)]
    assert len({p for p,k in attacker_keys})==1500
    # Every candidate has possession of its own key and its payout; two old
    # seats endorse. Outsider signatures cannot fill the remaining old slots.
    for i,(p,k) in enumerate(attacker_keys):
        c=A.make_application(w.pin,w.state,0,p,w.payout[0]); app=A.prove_application(c,k,w.payout[1]); sponsors={str(j):A.endorse(c,app,str(j),w.keys[j][1]) for j in range(2)}
        if i%2: sponsors.update({str(j):A.endorse(c,app,str(j),attacker_keys[(i+j)%1500][1]) for j in range(2,5)})
        with pytest.raises(Reject): w.checked(A.attach(c,app,sponsors))
    # No creation of a seat or a reward happens for a rejected application.
    assert len(w.state['config']['roster'])==7


def certified(g,pin,l,keys,core,ready=None):
    b=L.body(core,ready=ready); v=L.value(core); s=l.unspent[core['input']]
    q=B.mkqc('commit',0,v,{str(i):pq.sign(k,L.vote_msg(pin,s['id'],'commit',0,v)) for i,(p,k) in enumerate(keys[:L.quorum(len(keys))])})
    r={'body':b,'commit':q}; l.apply(r); return r

@pytest.fixture(scope='module')
def history():
    w=Case(4); l=L.Ledger(w.g,w.pin)
    # Real signatures on 288 sequential emissions; fixture constructs QCs
    # directly, rather than running 288 live network consensus rounds.
    for i in range(A.COOLDOWN):
        s=next(x for x in l.unspent.values() if x['kind']=='mint')
        certified(w.g,w.pin,l,w.keys,L.make_core(w.pin,s,'mint'))
    w.state=next(x for x in l.unspent.values() if x['kind']=='mint')
    return w,l.records


def test_signed_288_round_history_rotation_and_rewards(history,tmp_path):
    w,records=history; l=L.Ledger(w.g,w.pin,records); c=w.proof(); nodes=[]
    try:
        for i,(p,k) in enumerate(w.keys+[w.candidate]):
            path=tmp_path/f'g{i}'; B.provision(path,w.pin,k); nodes.append(B.Guardian(path,w.g,w.pin,clock=lambda:1000+300*(A.COOLDOWN+1)))
        # New participant and old committee sign via real persistent BFT.
        new_nodes=[nodes[-1],*nodes[1:4]]
        rd=B.readiness(l,c,new_nodes); r=B.run_view(l,L.body(c,ready=rd),0,nodes[:4]); l.apply(r)
        s=next(x for x in l.unspent.values() if x['kind']=='mint')
        assert s['epoch']==A.COOLDOWN and l.total==A.COOLDOWN*INITIAL
        # No immediate second replacement, even with full current quorum.
        w2=Case(4); w2.g=w.g; w2.pin=w.pin; w2.state=s; w2.keys=[w.candidate,*w.keys[1:]]
        with pytest.raises(Reject,match='cooldown'): w2.checked(w2.proof())
        # New roster actually receives next reward; retired key not paid.
        m=L.make_core(w.pin,s,'mint'); r2=B.run_view(l,L.body(m),0,new_nodes); l.apply(r2)
        assert l.total==(A.COOLDOWN+1)*INITIAL and m['outputs'][0]['owner']==w.payout[0]
        assert all(o['owner']!=w.pays[0][0] for o in m['outputs'])
        assert L.Ledger(w.g,w.pin,l.records).manifest()==l.manifest()
        assert all(x['config']['roster']==s['config']['roster'] for x in l.unspent.values() if x['kind']=='mint')
        # A legacy coin cannot appoint a private guardian set; it may migrate
        # to an already certified registry version with owner and both QCs.
        coin=next(x for x in l.unspent.values() if x['kind']=='coin' and x['owner']==w.pays[0][0])
        ref=s['registry_ref']; migration=A.make_migration(l,coin,ref)
        with pytest.raises(Reject): l.inspect(L.body(migration))
        rd=B.readiness(l,migration,new_nodes)
        with pytest.raises(Reject): l.inspect(L.body(migration,ready=rd))
        b=L.body(migration,owner=w.pays[0][1],ready=rd)
        forged=copy.deepcopy(migration); forged['next']['roster'][0]=pq.keypair()[0]
        with pytest.raises(Reject): l.inspect(L.body(forged,owner=w.pays[0][1],ready=rd))
        r3=B.run_view(l,b,0,nodes[:4]); l.apply(r3)
        migrated=l.unspent[L.child_id(migration,0)]
        assert migrated['units']==coin['units'] and migrated['owner']==coin['owner'] and migrated['registry_version']==1
        with pytest.raises(Reject,match='rollback or repeat'): A.make_migration(l,migrated,next(iter(l.registry)))
        # Merge a prefix with an independent payment into the registry-dependent DAG.
        rebuilt=L.merge(L.Ledger(w.g,w.pin,records),l.records)
        assert rebuilt.manifest()==l.manifest() and rebuilt.registry==l.registry
        assert L.Ledger(w.g,w.pin,l.records).manifest()==l.manifest()
    finally:
        for n in nodes: n.close()


def test_public_ledger_rejects_signed_missing_proof(history):
    w,records=history; l=L.Ledger(w.g,w.pin,records); c=w.application(); b=L.body(c,ready=w.ready(c)); v=L.value(c)
    q=B.mkqc('commit',0,v,{str(i):pq.sign(k,L.vote_msg(w.pin,w.state['id'],'commit',0,v)) for i,(p,k) in enumerate(w.keys[:3])})
    with pytest.raises(Reject): l.apply({'body':b,'commit':q})
    assert len(l.records)==A.COOLDOWN


def test_existing_rpc_history_bound_is_explicit(history):
    w,records=history
    # Full-list legacy RPC cannot carry the admission history at the real cooldown.
    with pytest.raises(Reject,match='message too large'): encode(records)


def test_old_genesis_does_not_silently_enable_new_rules():
    w=Case(); g=L.genesis([p for p,k in w.keys],[p for p,k in w.pays]); pin=L.digest(g)
    assert pin!=w.pin and not A.is_enabled(g)
    with pytest.raises(Reject): L.validate_genesis(g,w.pin)
    assert 'last_rotation_epoch' not in L.validate_genesis(g,pin)


def test_colluding_quorum_can_admit_one_operator(case):
    # Deliberate counterexample: cryptography cannot know the candidate's owner.
    w=case; c=w.proof(); assert w.checked(c)[0]['config']['roster'][0]==w.candidate[0]


def test_ordinary_rpc_can_sync_large_history_in_pages(history,tmp_path):
    import threading
    from omunta_legacy import v11_rpc as R
    w,records=history; l=L.Ledger(w.g,w.pin,records); c=w.proof(); driver=pq.keypair(); nodes=[]; servers=[]; threads=[]; remotes=[]
    try:
        for i,(p,k) in enumerate(w.keys+[w.candidate]):
            path=tmp_path/f'g{i}'; B.provision(path,w.pin,k)
            n=B.Guardian(path,w.g,w.pin,clock=lambda:1000+300*(A.COOLDOWN+1)); nodes.append(n)
            server=R.Server(('127.0.0.1',0),n,[driver[0]]); servers.append(server)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); threads.append(thread)
            remotes.append(R.PagedRemoteGuardian(server.server_address,p,w.pin,driver[1]))
        # Old RPC cannot encode this history; new bounded sync does not trust a
        # server snapshot and validates each receipt before persisting it.
        rd=B.readiness(l,c,[remotes[-1],*remotes[1:4]])
        r=B.run_view(l,L.body(c,ready=rd),0,remotes[:4]); l.apply(r)
        B.disseminate(L.Ledger(w.g,w.pin,records),r,remotes)
        assert len(remotes[-1].history())==A.COOLDOWN+1
        assert L.Ledger(w.g,w.pin,remotes[-1].history()).manifest()==l.manifest()
        assert remotes[0].archive(c['input'])['final']==r
        assert remotes[0].archive(c['input'])['votes']
        # Repeated sync is idempotent and signed unknown/oversized pages rejected.
        remotes[0].sync_history(l.records); assert len(remotes[0].history())==len(l.records)
        with pytest.raises(Reject): remotes[0].call('history_page',0,B.SYNC_BATCH+1)
        with pytest.raises(Reject): remotes[0].call('ingest',[])
        print(f'paged TCP: {len(records)} signed emission receipts, rotation, five servers; history {sum(len(encode(r)) for r in records)} bytes')
    finally:
        for s in servers: s.shutdown(); s.server_close()
        for t in threads: t.join(timeout=3)
        for n in nodes: n.close()


def test_batch_ingest_is_atomic_and_rejects_missing_parent(history,tmp_path):
    w,records=history; path=tmp_path/'node'; B.provision(path,w.pin,w.keys[0][1]); n=B.Guardian(path,w.g,w.pin)
    try:
        with pytest.raises(Reject): n.ingest([records[1]])
        assert n.inventory()==[]
        bad=copy.deepcopy(records[1]); bad['commit']['sigs']['0']='00'*pq.SIG_BYTES
        with pytest.raises(Reject): n.ingest([records[0],bad])
        assert n.inventory()==[]
        assert n.ingest(records[:3])==3 and n.ingest(records[:3])==0
        assert n.history_page(1,2)==records[1:3]
    finally: n.close()


def test_coin_cannot_use_unregistered_roster(case):
    w=case; l=L.Ledger(w.g,w.pin); s=next(iter(l.unspent.values())); certified(w.g,w.pin,l,w.keys,L.make_core(w.pin,s,'mint'))
    coin=next(x for x in l.unspent.values() if x['kind']=='coin'); c=L.make_core(w.pin,coin,'rotate',next_config=w.application()['next']); c['registry_ref']='ef'*64
    with pytest.raises(Reject,match='unknown registry reference'): L.check_core(w.g,w.pin,coin,c,registry=l.registry)


def test_retired_keys_cannot_be_readmitted(case):
    w=Case(7); c=w.proof(); s=w.checked(c)[0]; s['epoch']+=A.COOLDOWN
    with pytest.raises(Reject,match='previously authorized key reuse'): A.make_application(w.pin,s,1,w.keys[0][0],pq.keypair()[0])
    with pytest.raises(Reject,match='previously authorized key reuse'): A.make_application(w.pin,s,1,pq.keypair()[0],w.pays[0][0])


def test_offline_application_cli_workflow(history,tmp_path):
    from omunta_legacy import v12_admission_cli as C
    from omunta_legacy.v11_lab import write
    w,records=history; l=L.Ledger(w.g,w.pin,records)
    gp=tmp_path/'genesis.json'; write(gp,encode(w.g)); hp=tmp_path/'receipts.jsonl'
    with hp.open('wb') as f:
        for r in records: f.write(encode(r)+b'\n')
    candidate=tmp_path/'candidate'; C.candidate_init(candidate)
    env=C.application(C.load(gp,w.pin,hp),0,candidate); es=[]
    for i,(p,k) in enumerate(w.keys[:3]):
        key=tmp_path/f'sponsor{i}.key'; write(key,k); es.append(C.endorsement(l,env,key))
    full=C.assemble(l,env,es); assert L.check_core(l.g,l.pin,w.state,full)
    with pytest.raises(Reject): C.assemble(l,env,es[:2])
    with pytest.raises(Reject): C.assemble(l,env,[es[0],es[0],es[2]])
    outsider=tmp_path/'outsider.key'; write(outsider,w.candidate[1])
    with pytest.raises(Reject): C.endorsement(l,env,outsider)
    assert (candidate/'candidate.key').stat().st_mode&0o077==0
    assert C.read_history(hp)==records


def test_historical_registry_compromise_remains_possible(history):
    # Deliberately sign both branches with retained old quorum keys. This is a
    # counterexample to unconditional historical security, not a BFT success.
    w,records=history; l1=L.Ledger(w.g,w.pin,records); l2=L.Ledger(w.g,w.pin,records)
    c1=w.proof(); r1=certified(w.g,w.pin,l1,w.keys,c1,w.ready(c1))
    alt=Case(4); alt.g=w.g; alt.pin=w.pin; alt.state=w.state; alt.keys=w.keys; alt.pays=w.pays
    c2=alt.proof(); r2=certified(w.g,w.pin,l2,w.keys,c2,alt.ready(c2))
    assert L.value(c1)!=L.value(c2) and len(l1.registry)==len(l2.registry)==2
    with pytest.raises(L.HistoricalConflict): L.merge(l1,l2.records)
    m=l1.manifest(); anchor=L.checkpoint_pin(l1)
    with pytest.raises(Reject): L.from_checkpoint(w.g,w.pin,m,anchor,l2.records)
    assert L.from_checkpoint(w.g,w.pin,m,anchor,l1.records).manifest()==m


def test_verified_prefix_invalidated_by_disk_rewrite(history, tmp_path):
    w, records = history
    folder = tmp_path/'prefix'
    B.provision(folder,w.pin,w.keys[0][1])
    node = B.Guardian(folder,w.g,w.pin)
    try:
        node.ingest(records[:2])
        local = node.history()
        local.clear()
        assert len(node.history()) == 2
        corrupted = copy.deepcopy(records[0])
        corrupted['commit']['sigs'] = {}
        node.db.execute('UPDATE known SET record=? WHERE obj=?',
                        (encode(corrupted),records[0]['body']['core']['input']))
        with pytest.raises(Reject):
            node.history()
    finally:
        node.close()
