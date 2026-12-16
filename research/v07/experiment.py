#!/usr/bin/env python3
"""Omunta v0.7 research: signed single-instance view-change and seal model.
No network, no durable storage, no actual secure erasure; not production BFT.
View change is PBFT-inspired, not a fully implemented PBFT protocol/pacemaker.
"""
import argparse, itertools as it, json, hashlib, math, random
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.exceptions import InvalidSignature

N,Q,F=7,5,2
U=set(range(N))
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def H(x): return hashlib.sha256(enc(x)).hexdigest()
def key(): return Ed25519PrivateKey.generate()
def pub(k): return k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex()
def sign(k,m): return k.sign(enc(m)).hex()
def verify(p,m,s):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(p)).verify(bytes.fromhex(s),enc(m)); return True
    except (ValueError,TypeError,InvalidSignature): return False

def genesis(phase,seal,reward=64,interval=4):
    return {'version':'OMUNTA-test-v07','network':'research-only','phase':phase,'seal':seal,'initial_units':0,'reward':reward,'halving_interval':interval}

class Instance:
    def __init__(self,chain,instance,phase,seal,valid):
        assert len(phase)==len(seal)==N and len(set(phase+seal))==2*N
        self.chain,self.id,self.phase,self.seal,self.valid=chain,instance,phase,seal,valid
    def msg(self,typ,r,v): return ['OMUNTA/v07',self.chain,self.id,typ,r,v]
    def vote(self,k,typ,r,v): return sign(k,self.msg(typ,r,v))
    def cert(self,typ,r,v,sigs): return {'phase':typ,'view':r,'value':v,'sigs':sigs}
    def qc(self,c,typ):
        try:
            if set(c)!= {'phase','view','value','sigs'} or c['phase']!=typ or type(c['view']) is not int or c['view']<0 or not self.valid(c['value']): return False
            s=c['sigs']; return type(s) is dict and Q<=len(s)<=N and all(type(i) is int and i in U and verify(self.phase[i],self.msg(typ,c['view'],c['value']),sig) for i,sig in s.items())
        except (ValueError,TypeError,KeyError): return False
    def change_msg(self,r,prepared):
        # Certs have integer map keys; canonical encoding is identical at all nodes in this local model.
        return self.msg('view-change',r,prepared)
    def newview(self,r,changes,value):
        if r==0: return changes=={} and self.valid(value)
        if type(r) is not int or r<1 or type(changes) is not dict or not Q<=len(changes)<=N or not self.valid(value): return False
        locks=[]
        try:
            for i,(p,sig) in changes.items():
                if type(i) is not int or i not in U or not verify(self.phase[i],self.change_msg(r,p),sig): return False
                if p is not None:
                    if not self.qc(p,'prepare') or p['view']>=r: return False
                    locks.append(p)
            if not locks: return True
            highest=max(p['view'] for p in locks)
            return {p['value'] for p in locks if p['view']==highest}=={value}
        except (ValueError,TypeError,KeyError): return False
    def sealmsg(self,value): return self.msg('irreversible-seal',0,value)
    def sealed(self,value,sigs):
        return self.valid(value) and type(sigs) is dict and Q<=len(sigs)<=N and all(type(i) is int and i in U and verify(self.seal[i],self.sealmsg(value),s) for i,s in sigs.items())
    def receipt(self,commit,seals):
        return self.qc(commit,'commit') and self.sealed(commit['value'],seals)
    def statusmsg(self,nonce): return self.msg('status-unsealed',0,nonce)
    def fresh(self,nonce,sigs):
        return isinstance(nonce,str) and len(nonce)==64 and type(sigs) is dict and Q<=len(sigs)<=N and all(type(i) is int and i in U and verify(self.seal[i],self.statusmsg(nonce),s) for i,s in sigs.items())

class Witness:
    def __init__(self,p,i,k,s): self.p,self.i,self.k,self.s=p,i,k,s; self.view=0; self.prepared=None; self.votes={}; self.done=None
    def change(self,r):
        if r<=self.view: return None
        self.view=r
        return self.prepared,sign(self.k,self.p.change_msg(r,self.prepared))
    def prepare(self,r,v,changes):
        if r!=self.view or not self.p.newview(r,changes,v): return None
        if r in self.votes and self.votes[r]!=v: return None
        self.votes[r]=v
        return self.p.vote(self.k,'prepare',r,v)
    def commit(self,c):
        if not self.p.qc(c,'prepare') or c['view']!=self.view: return None
        # Accept a valid prepared certificate even if our own prepare was lost.
        if self.prepared and self.prepared['view']==c['view'] and self.prepared['value']!=c['value']: return None
        self.prepared=c
        return self.p.vote(self.k,'commit',c['view'],c['value'])
    def seal(self,c):
        if not self.p.qc(c,'commit'): return None
        v=c['value']
        if self.done: return self.done[1] if self.done[0]==v else None
        sig=sign(self.s,self.p.sealmsg(v))
        # Ideal atomic durable cache + erasure; no physical erasure or crash simulation.
        self.done=(v,sig); self.s=None
        return sig
    def status(self,nonce): return sign(self.s,self.p.statusmsg(nonce)) if self.s is not None else None

def setup(instance='coin',valid=lambda x:x in ('A','B')):
    pk=[key() for _ in U]; sk=[key() for _ in U]; g=genesis([pub(k) for k in pk],[pub(k) for k in sk]); p=Instance(H(g),instance,g['phase'],g['seal'],valid)
    return g,p,[Witness(p,i,pk[i],sk[i]) for i in U],pk,sk

def signatures(p,keys,typ,r,v,ids): return {i:p.vote(keys[i],typ,r,v) for i in ids}
def collect(ids,fn): return {i:s for i in ids if (s:=fn(i)) is not None}
def view(w,r,ids): return collect(ids,lambda i:w[i].change(r))
def round_qc(p,w,r,v,changes,ids):
    pc=p.cert('prepare',r,v,collect(ids,lambda i:w[i].prepare(r,v,changes)))
    return pc,p.cert('commit',r,v,collect(ids,lambda i:w[i].commit(pc)))

# Abstract admission rule: seven capped trust lineages with 5 signed cross-approvals.
# A nomination is pre-authorized by a lineage's local, externally verified policy.
# It does not prove that the local policy reflects independent real operators.
def admission_message(chain,epoch,old,new,slot): return ['OMUNTA/v07/admit',chain,epoch,old,new,slot]
def admission_ok(chain,epoch,roster,new,slot,sigs,pop):
    if type(slot) is not int or slot not in U or new in roster or not Q<=len(sigs)<=N: return False
    m=admission_message(chain,epoch,roster[slot],new,slot)
    return verify(new,['OMUNTA/v07/pop',m],pop) and all(type(i) is int and i in U and verify(roster[i],m,s) for i,s in sigs.items())


# A handoff is an ordinary competing decision of the parent instance.
# Readiness is acquired before old commit; it is not an authorization to spend.
def handoff_body(chain,source,new_phase,new_seal,owner,amount):
    return {'chain':chain,'source':source,'kind':'handoff','phase':new_phase,'seal':new_seal,'owner':owner,'amount':amount}
def ready_msg(body): return ['OMUNTA/v07/handoff-ready',H(body)]
def ready_ok(body,ready):
    try:
        a,b=body['phase'],body['seal']
        if set(body)!= {'chain','source','kind','phase','seal','owner','amount'} or body['kind']!='handoff' or len(a)!=N or len(b)!=N or len(set(a+b))!=2*N: return False
        return type(ready) is dict and Q<=len(ready)<=N and all(type(i) is int and i in U and verify(a[i],ready_msg(body),pair[0]) and verify(b[i],ready_msg(body),pair[1]) for i,pair in ready.items())
    except (ValueError,TypeError,KeyError,IndexError): return False

def activate(parent,body,ready,commit,seals,owner,amount):
    # Parent owner and amount come from an authenticated parent state; admission is external.
    if body.get('chain')!=parent.chain or body.get('source')!=parent.id or body.get('owner')!=owner or type(body.get('amount')) is not int or body['amount']!=amount or not ready_ok(body,ready): return None
    if commit.get('value')!=H(body) or not parent.receipt(commit,seals): return None
    return H(['OMUNTA/v07/child',H(body)])

def infiltration(p,epochs):
    # Markov illustration, not an estimate of actual takeover probabilities.
    # One random slot is replaced per epoch. Replacement is malicious with p.
    # State 3 is absorbing (first breach), even if later rotations restore honesty.
    states=[1.,0.,0.,0.]
    for _ in range(epochs):
        new=[0.,0.,0.,states[3]]
        for k in range(3):
            up=(7-k)/7*p; down=k/7*(1-p)
            new[k+1]+=states[k]*up
            if k: new[k-1]+=states[k]*down
            new[k]+=states[k]*(1-up-down)
        states=new
    return states[3]

# Issuance rounds are a separate serial object. Amount in integer atomic units.
def reward(initial,interval,epoch):
    if type(epoch) is not int or epoch<0: raise ValueError('bad epoch')
    return initial >> min(epoch//interval, initial.bit_length())
def cap(initial,interval): return interval*sum(initial>>i for i in range(initial.bit_length()))
def allocation(initial,interval,epoch):
    amount=reward(initial,interval,epoch); base,rem=divmod(amount,N)
    return [base+int((i-epoch)%N<rem) for i in range(N)]
def mint_body(g,epoch): return {'chain':H(g),'epoch':epoch,'payouts':allocation(g['reward'],g['halving_interval'],epoch)}
def mint_ok(g,body,next_epoch,max_epoch):
    try:
        return type(body) is dict and type(body['epoch']) is int and body['epoch']==next_epoch and next_epoch<=max_epoch and reward(g['reward'],g['halving_interval'],next_epoch)>0 and body==mint_body(g,next_epoch) and all(type(x) is int for x in body['payouts'])
    except (ValueError,TypeError,KeyError): return False


def run():
    tests={}
    def check(name,x,negative=False):
        assert x,name
        tests[name]={'result':'counterexample reproduced' if negative else 'assertion satisfied'}
    honest=list(range(5)); bad=[5,6]
    g,p,w,pk,sk=setup()
    # 90% bad transport nodes have no automatic vote. In roster only 2 are bad.
    candidates=[key() for _ in range(90)]
    m=p.msg('prepare',0,'A'); fake={i:sign(candidates[i],m) for i in range(5)}
    check('90_sybil_keys_do_not_grant_votes',not p.qc(p.cert('prepare',0,'A',fake),'prepare'))
    check('no_genesis_balance',g['initial_units']==0)
    other=dict(g,initial_units=1000)
    check('modified_genesis_different_pinned_hash',H(other)!=H(g))
    # Legacy one-shot locking can permanently block an honest quorum.
    old_locks=['A','A','A','B','B']
    check('legacy_split_lock_no_quorum_with_two_silent',max(old_locks.count('A'),old_locks.count('B'))<Q,True)
    # First view divided before any prepare QC. New view has 5 honest and can recover.
    for i in range(5): w[i].prepare(0,old_locks[i],{})
    vc=view(w,1,honest); pc,cc=round_qc(p,w,1,'A',vc,honest)
    check('view_change_recovers_without_bad_nodes',p.qc(pc,'prepare') and p.qc(cc,'commit'))
    check('old_view_rejected_after_view_change',w[0].prepare(0,'B',{}) is None)
    # Seal only after commit QC, not during prepare, avoiding early erasure deadlock.
    check('prepare_certificate_not_enough_to_erase',w[0].seal(pc) is None and w[0].s is not None)
    seals=collect(honest,lambda i:w[i].seal(cc))
    check('honest_quorum_finalizes_without_bad_nodes',p.receipt(cc,seals))
    check('seal_retransmitted_after_ideal_erasure',w[0].seal(cc)==seals[0])
    # Certified preparation in old view must be preserved if reported.
    g,p,w,pk,sk=setup(); pc,cc=round_qc(p,w,0,'A',{},honest)
    check('view0_commit_exists',p.qc(cc,'commit'))
    vc=view(w,1,[0,1,2,5,6])
    check('new_view_cannot_replace_committed_value',not p.newview(1,vc,'B'))
    check('new_view_can_repropose_committed_value',p.newview(1,vc,'A'))
    check('unsigned_or_incomplete_view_change_rejected',not p.newview(1,{i:vc[i] for i in [0,1,2]},'B'))
    check('old_prepared_qc_bound_to_instance',not Instance(p.chain,'other',p.phase,p.seal,p.valid).qc(pc,'prepare'))
    # Prepared-but-not-committed: one honest node saw A's prepare QC, no decision.
    # New view may legitimately choose B if the reporting quorum omits that node.
    g,p,w,pk,sk=setup(); a_ids=[0,1,2,5,6]
    pc=p.cert('prepare',0,'A',collect(a_ids,lambda i:w[i].prepare(0,'A',{})))
    partial=w[0].commit(pc)
    vc=view(w,1,[1,2,3,4,5]); pc2,cc2=round_qc(p,w,1,'B',vc,[1,2,3,4,5])
    check('uncommitted_prepared_value_can_be_replaced_safely',partial is not None and p.qc(cc2,'commit'))
    check('late_old_prepare_qc_cannot_obtain_new_commit_votes',all(w[i].commit(pc) is None for i in [1,2,3,4,5]))
    check('old_partial_commit_cannot_be_sealed',w[0].seal(p.cert('commit',0,'A',{0:partial})) is None)
    # Build worst-case old receipt 3 honest + 2 bad. Ideal erasure only for honest signers.
    g,p,w,pk,sk=setup(); ids=[0,1,2,5,6]; pc,cc=round_qc(p,w,0,'A',{},ids)
    seals=collect([0,1,2],lambda i:w[i].seal(cc)); seals.update({i:sign(sk[i],p.sealmsg('A')) for i in bad})
    check('worst_case_original_receipt',p.receipt(cc,seals))
    # Later leak of ALL phase keys creates a fake commit, but not a sealed receipt.
    forged_cc=p.cert('commit',1,'B',signatures(p,pk,'commit',1,'B',U))
    remaining=[3,4,5,6]; forged={i:sign(sk[i],p.sealmsg('B')) for i in remaining}
    check('old_commit_keys_alone_cannot_rewrite_sealed_history',p.qc(forged_cc,'commit') and not p.receipt(forged_cc,forged))
    # Snapshots defeat the ideal deletion assumption: retained secret is deliberate.
    forged[0]=sign(sk[0],p.sealmsg('B'))
    check('one_retained_erased_key_breaks_worst_case_history',p.receipt(forged_cc,forged),True)
    check('seal_not_replayable_for_other_value',not p.sealed('B',seals))
    # Status challenges are NOT spend finality or proof of current global tip.
    nonce='12'*32; nonce2='34'*32
    check('retired_state_cannot_answer_fresh_challenge_under_erasure',not p.fresh(nonce,{i:sign(sk[i],p.statusmsg(nonce)) for i in remaining}))
    g,p,w,pk,sk=setup(); status=collect(honest,lambda i:w[i].status(nonce))
    check('live_roster_answers_challenge',p.fresh(nonce,status))
    check('old_status_cannot_be_replayed_for_new_nonce',not p.fresh(nonce2,status))
    check('status_not_a_payment_certificate',not p.sealed('A',status))
    # Two real quorums with 3 equivocators demonstrate exact boundary.
    g,p,w,pk,sk=setup(); a={0,1,2,3,4}; b={0,1,2,5,6}
    a_cc=p.cert('commit',0,'A',signatures(p,pk,'commit',0,'A',a)); b_cc=p.cert('commit',0,'B',signatures(p,pk,'commit',0,'B',b))
    a_s={i:sign(sk[i],p.sealmsg('A')) for i in a}; b_s={i:sign(sk[i],p.sealmsg('B')) for i in b}
    check('three_byzantine_slots_can_create_two_receipts',p.receipt(a_cc,a_s) and p.receipt(b_cc,b_s),True)
    # Admission and independent domains: signatures certify authorization, not independence.
    k=key(); new=pub(k); msg=admission_message(p.chain,1,p.phase[0],new,0); pop=sign(k,['OMUNTA/v07/pop',msg]); adm={i:sign(pk[i],msg) for i in honest}
    check('five_admissions_authorize_exact_slot',admission_ok(p.chain,1,p.phase,new,0,adm,pop))
    check('two_bad_slots_cannot_admit_alone',not admission_ok(p.chain,1,p.phase,new,0,{i:sign(pk[i],msg) for i in bad},pop))
    check('admission_cannot_be_replayed_in_other_epoch',not admission_ok(p.chain,2,p.phase,new,0,adm,pop))
    check('admission_requires_new_key_possession',not admission_ok(p.chain,1,p.phase,new,0,adm,'00'*64))
    # Same observable signatures even if new candidate is covertly controlled by adversary.
    check('deceived_endorsers_can_admit_covert_attacker',admission_ok(p.chain,1,p.phase,new,0,{i:sign(pk[i],msg) for i in [0,1,2,5,6]},pop),True)
    # Complete old-to-new handoff certificate, disjoint phase and seal keys.
    old_phase=[key() for _ in U]; old_seal=[key() for _ in U]
    new_phase=[key() for _ in U]; new_seal=[key() for _ in U]
    g=genesis([pub(k) for k in old_phase],[pub(k) for k in old_seal]); chain=H(g)
    owner=pub(key()); amount=40; body=handoff_body(chain,'parent',[pub(k) for k in new_phase],[pub(k) for k in new_seal],owner,amount); hv=H(body)
    ready={i:(sign(new_phase[i],ready_msg(body)),sign(new_seal[i],ready_msg(body))) for i in honest}
    check('five_new_slots_prove_readiness',ready_ok(body,ready))
    old=Instance(chain,'parent',g['phase'],g['seal'],lambda v:v==hv and ready_ok(body,ready))
    ow=[Witness(old,i,old_phase[i],old_seal[i]) for i in U]
    check('new_ready_alone_cannot_activate',activate(old,body,ready,{}, {},owner,amount) is None)
    pc,cc=round_qc(old,ow,0,hv,{},honest); ss=collect(honest,lambda i:ow[i].seal(cc))
    child=activate(old,body,ready,cc,ss,owner,amount)
    check('old_sealed_decision_activates_disjoint_new_roster',child is not None and not set(old.phase+old.seal)&set(body['phase']+body['seal']))
    check('handoff_cannot_change_parent_owner_or_amount',activate(old,body,ready,cc,ss,pub(key()),amount) is None and activate(old,body,ready,cc,ss,owner,amount+1) is None)
    check('missing_new_readiness_rejects_activation',activate(old,body,{},cc,ss,owner,amount) is None)
    changed=dict(body,source='another-parent')
    check('handoff_cannot_be_replayed_for_other_parent',not ready_ok(changed,ready) and activate(old,changed,ready,cc,ss,owner,amount) is None)
    np=Instance(chain,child,body['phase'],body['seal'],lambda v:v=='pay')
    nw=[Witness(np,i,new_phase[i],new_seal[i]) for i in U]
    pc2,cc2=round_qc(np,nw,0,'pay',{},honest); ss2=collect(honest,lambda i:nw[i].seal(cc2))
    check('new_roster_can_finalize_after_handoff',np.receipt(cc2,ss2))
    check('new_roster_certificate_not_valid_for_old_state',not old.receipt(cc2,ss2))
    # Two isolated groups cannot each produce a valid 5-slot certificate.
    g,p,w,pk,sk=setup(); left={0,1,2}; right={3,4}
    la=p.cert('commit',0,'A',signatures(p,pk,'commit',0,'A',left|{5,6}))
    rb=p.cert('commit',0,'B',signatures(p,pk,'commit',0,'B',right|{5,6}))
    check('three_vs_two_partition_cannot_both_certify_even_with_two_equivocators',p.qc(la,'commit') and not p.qc(rb,'commit'))
    # A hypothetical timeout fallback to 4-of-7 would accept both (3+1 bad vs 2+2 bad).
    l4=signatures(p,pk,'commit',0,'A',left|{5}); r4=signatures(p,pk,'commit',0,'B',right|{5,6})
    def unsafe_timeout_cert(v,s): return len(s)>=4 and all(verify(p.phase[i],p.msg('commit',0,v),sig) for i,sig in s.items())
    check('lowering_threshold_on_timeout_allows_conflict',unsafe_timeout_cert('A',l4) and unsafe_timeout_cert('B',r4),True)
    # Conditional takeover risks under independent random replacement. No empirical p assumed.
    risk={str(p):{str(t):infiltration(p,t) for t in (10,100,1000,10000)} for p in (0.01,0.05,0.1)}
    check('even_small_admission_error_accumulates_over_rotations',risk['0.05']['10000']>risk['0.05']['100']>0)
    # Test mint rules and certificate binding (rounds are not a fully implemented chain).
    g,p,w,pk,sk=setup(); max_epoch=1000; total=0; issued=0
    for e in range(100):
        b=mint_body(g,e)
        if reward(g['reward'],g['halving_interval'],e)==0:
            check('zero_reward_epoch_cannot_mint',not mint_ok(g,b,e,max_epoch)); break
        assert mint_ok(g,b,e,max_epoch)
        assert sum(b['payouts'])==reward(g['reward'],g['halving_interval'],e)
        total+=sum(b['payouts']);issued+=1
    check('total_issuance_equals_formula',total==cap(g['reward'],g['halving_interval'])==508)
    b=mint_body(g,0)
    check('duplicate_epoch_rejected',not mint_ok(g,b,1,max_epoch))
    check('skipped_epoch_rejected',not mint_ok(g,mint_body(g,2),1,max_epoch))
    check('future_epoch_rejected_by_local_bound',not mint_ok(g,mint_body(g,2),2,1))
    invalid=dict(b,payouts=[64]*7)
    check('inflation_rejected',not mint_ok(g,invalid,0,max_epoch))
    # Monetary instance uses hash of exact deterministic body and witness quorum.
    mp=Instance(H(g),'mint:0',g['phase'],g['seal'],lambda v:v==H(b) and mint_ok(g,b,0,0)); mw=[Witness(mp,i,pk[i],sk[i]) for i in U]
    pc,cc=round_qc(mp,mw,0,H(b),{},honest); ss=collect(honest,lambda i:mw[i].seal(cc))
    check('mint_round_requires_valid_signed_sealed_decision',mp.receipt(cc,ss))
    check('receipt_not_reusable_in_other_epoch',not Instance(H(g),'mint:1',g['phase'],g['seal'],lambda v:True).receipt(cc,ss))
    # Exhaustive combinatorial checks of the specific view-change intersection lemma.
    quorums=[set(x) for x in it.combinations(U,Q)]; faults=[set(x) for f in range(F+1) for x in it.combinations(U,f)]
    combinations=0; minimum=N
    for a,b,f in it.product(quorums,quorums,faults):
        shared=len((a&b)-f); minimum=min(minimum,shared); combinations+=1
        assert shared>=1
    # Exhaustive 5-signature seal fault sets, including all 0..2 faults.
    sealcases=0; maxremaining=0
    for a,f in it.product(quorums,faults):
        avail=N-len(a-f); maxremaining=max(avail,maxremaining); sealcases+=1; assert avail<Q
    # Exhaustive partition availability: count reachable honest among 5, 2 silent.
    parts={str(k):math.comb(5,k) for k in range(6)}
    # Uniformly random selection of seven out of a global 100 vs fixed roles.
    random_prob=sum(math.comb(90,j)*math.comb(10,7-j) for j in range(3))/math.comb(100,7)
    # All choices of faulty subsets in seven are assessed for safety/liveness, no sampling.
    table=[]
    for f in range(8):
        table.append({'bad_slots':f,'safety_quorum_intersection':2*Q-N>f,'liveness_if_bad_silent':N-f>=Q})
    return {'tests':tests,'summary':{'assertions':len(tests),'positive':sum(v['result']=='assertion satisfied' for v in tests.values()),'counterexamples':sum(v['result']=='counterexample reproduced' for v in tests.values()),'quorum_viewchange_cases':combinations,'minimum_honest_intersection':minimum,'seal_cases':sealcases,'max_remaining_seal_keys':maxremaining,'random_global_roster_safe_probability':random_prob,'mint_rounds':issued,'test_total_atomic_units':total},'fault_table':table,'illustrative_rotation_takeover_probability':risk,'honest_reachability_subsets_by_size':parts,'limitations':['No live network or scheduler; the view-change implementation illustrates safety rules, not a full BFT proof or liveness implementation.','Ideal erasure and honest persistent state; no rollback-proof storage. All secret keys retained in harness for explicit negative tests; not an erasure implementation.','Independent trust lineages are external assumptions; no permissionless Sybil proof.','No integrated UTXO ledger, multi-input atomicity, production mint chain, real time or peer discovery. Ed25519 is not post-quantum.','Status nonce proves a fresh quorum response, not global latest state or absence of concurrent spends.']}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=Path(__file__).with_name('results.json'));a=ap.parse_args(); r=run();a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r['summary'],indent=2))
