#!/usr/bin/env python3
"""Experimental C3: authenticated broadcast + deterministic ledger. NOT production.
Requires Python 3.10+ and cryptography. Fixed tests use Ed25519; randomized tests
use ideal authenticated broadcast, with actual Ed25519 wallet signatures.
"""
from collections import defaultdict, Counter
from dataclasses import dataclass
from functools import lru_cache
import argparse, hashlib, json, random, time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
N,F=100,90
R=F+1
BAD=tuple(range(F)); HON=tuple(range(F,N)); EPOCH=1

def enc(obj): return json.dumps(obj,separators=(',',':'),sort_keys=True).encode()
def sha(data): return hashlib.sha256(data).hexdigest()

class Ledger:
    def __init__(self):
        keys={x:Ed25519PrivateKey.generate() for x in ('alice','attacker','vault','bob','carol')}
        self.genesis={'alice_coin':('alice',100),'attacker_coin':('attacker',40),'vault_coin':('vault',60)}
        self.txs={}; self.ids={}; self.valid={}
        for name,inp,dest,amount,signer in [
          ('PAY','alice_coin','bob',100,'alice'),('A','attacker_coin','bob',40,'attacker'),
          ('B','attacker_coin','carol',40,'attacker'),('STEAL','vault_coin','attacker',60,'attacker'),
          ('MINT','attacker_coin','attacker',400000,'attacker')]:
            msg=enc(['C3/tx/v1',inp,dest,amount]); sig=keys[signer].sign(msg)
            tid=sha(msg+sig); self.txs[tid]=(name,inp,dest,amount); self.ids[name]=tid
            owner,value=self.genesis[inp]
            try:
                keys[owner].public_key().verify(sig,msg)
                self.valid[tid]=0<amount==value
            except InvalidSignature: self.valid[tid]=False
    def batch(self,*names): return tuple(sorted(self.ids[x] for x in names))
    @lru_cache(maxsize=1024)
    def apply(self,ids):
        utxo=dict(self.genesis); accepted=[]
        for tid in sorted(set(ids)):
            if not self.valid.get(tid,False): continue
            name,inp,dest,amount=self.txs[tid]
            if inp not in utxo: continue
            del utxo[inp]; utxo[tid]=(dest,amount); accepted.append(name)
        return sha(enc(utxo)),tuple(accepted),sum(v for _,v in utxo.values()),utxo['vault_coin'][0]

@dataclass(frozen=True)
class Chain:
    epoch:int; sender:int; batch:tuple; signers:tuple=(); sigs:tuple=()
    def prefix(self,k): return Chain(self.epoch,self.sender,self.batch,self.signers[:k],self.sigs[:k])
    def payload(self,i): return enc(['C3/broadcast/v1',self.epoch,self.sender,self.batch,self.signers,i,[s.hex() for s in self.sigs]])

class Auth:
    def __init__(self,real):
        self.real=real; self.keys=[Ed25519PrivateKey.generate() for _ in range(N)] if real else []
        self.pub=[k.public_key() for k in self.keys]; self.issued=set(); self.cache={}; self.signed={}
    def extend(self,c,i,evil=False):
        if evil and i not in BAD: raise ValueError('attacker cannot sign as honest node')
        if (c,i) in self.signed: return self.signed[c,i]
        sig=self.keys[i].sign(c.payload(i)) if self.real else b'ideal-signature'
        d=Chain(c.epoch,c.sender,c.batch,c.signers+(i,),c.sigs+(sig,))
        self.issued.add(d); self.signed[c,i]=d; return d
    def check(self,c,r):
        if c.epoch!=EPOCH or len(c.signers)!=r or len(c.sigs)!=r or not c.signers or c.signers[0]!=c.sender: return False
        if len(set(c.signers))!=r or any(i<0 or i>=N for i in c.signers): return False
        if len(c.batch)>5 or tuple(sorted(set(c.batch)))!=c.batch: return False
        if c in self.cache: return self.cache[c]
        if self.real:
            k=r
            while k>0 and c.prefix(k) not in self.cache: k-=1
            ok=k==0 or self.cache[c.prefix(k)]
            for i in range(k,r):
                if ok:
                    try: self.pub[c.signers[i]].verify(c.sigs[i],c.prefix(i).payload(c.signers[i]))
                    except InvalidSignature: ok=False
                self.cache[c.prefix(i+1)]=ok
        else:
            ok=all(c.prefix(i) in self.issued for i in range(1,r+1)); self.cache[c]=ok
        return ok

class Sim:
    def __init__(self,L,real=False,partition=False):
        self.L=L; self.auth=Auth(real); self.events=defaultdict(list); self.partition=partition
        self.seen={i:defaultdict(set) for i in HON}; self.stats=Counter()
        for i in HON:
            b=L.batch('PAY') if i==90 else ()
            self.send(1,self.auth.extend(Chain(EPOCH,i,b),i),HON)
    def send(self,r,c,targets):
        if targets:self.events[r].append((c,tuple(targets)))
    def bad_chain(self,s,b,r,epoch=EPOCH,rng=None):
        others=[i for i in BAD if i!=s]
        if rng:rng.shuffle(others)
        c=Chain(epoch,s,b)
        for i in [s]+others[:r-1]:c=self.auth.extend(c,i,evil=True)
        return c
    def inject(self,s,b,r,targets,rng=None):self.send(r,self.bad_chain(s,b,r,rng=rng),targets)
    def run(self):
        for r in range(1,R+1):
            for c,targets in self.events.pop(r,[]):
                if not self.auth.check(c,r): self.stats['rejected_messages']+=len(targets);continue
                for i in targets:
                    self.stats['delivered_messages']+=1
                    seen=self.seen[i][c.sender]
                    if c.batch in seen or len(seen)>=2:continue
                    seen.add(c.batch)
                    if r<R and i not in c.signers:
                        nxt=self.auth.extend(c,i)
                        # One honest relay is delayed beyond the final deadline in the negative test.
                        if self.partition and r+1==R and i==90:self.stats['delayed_messages']+=len(HON)-1
                        else:self.send(r+1,nxt,[j for j in HON if j!=i])
        out=[]; vectors=[]
        for i in HON:
            v=tuple((s,next(iter(b))) for s,b in sorted(self.seen[i].items()) if len(b)==1)
            vectors.append(v); ids=tuple(sorted({t for _,b in v for t in b}));out.append(self.L.apply(ids))
        return {'agreement':len({x[0] for x in out})==1,'broadcast_vector_agreement':len(set(vectors))==1,
                'pay_included_all':all('PAY' in x[1] for x in out),
                'no_double_spend':all(not ('A' in x[1] and 'B' in x[1]) for x in out),
                'no_global_double_spend':not ({'A','B'} <= {t for x in out for t in x[1]}),
                'no_theft':all(x[3]=='vault' and 'STEAL' not in x[1] for x in out),
                'no_inflation':all(x[2]==200 and 'MINT' not in x[1] for x in out),
                'distinct_state_roots':len({x[0] for x in out}),
                'accepted_by_honest_node':{str(i):list(x[1]) for i,x in zip(HON,out)},'stats':dict(self.stats)}

def fixed(L,name):
    s=Sim(L,True,name in ('deadline_violation','deadline_double_spend'))
    if name=='silence':pass
    elif name=='double_spend':
        s.inject(0,L.batch('A'),1,HON[:5]);s.inject(1,L.batch('B'),1,HON[5:])
    elif name=='equivocation':
        s.inject(0,L.batch('A'),1,HON[:5]);s.inject(0,L.batch('B'),1,HON[5:])
    elif name=='theft_inflation':
        for i in BAD:s.inject(i,L.batch('STEAL','MINT'),1,HON)
    elif name in ('late_reveal','deadline_violation'):s.inject(0,L.batch('A'),F,[90])
    elif name=='deadline_double_spend':
        # The canonical winner is withheld until round 90; the other spend is public.
        winner,loser=sorted(('A','B'),key=lambda k:L.ids[k])
        s.inject(1,L.batch(loser),1,HON);s.inject(0,L.batch(winner),F,[90])
    elif name=='late_equivocation':s.inject(0,L.batch('A'),1,HON);s.inject(0,L.batch('B'),F,[90])
    elif name=='forgery_replay_sybil':
        c=s.bad_chain(0,L.batch('A'),F)
        s.send(R,Chain(c.epoch,c.sender,c.batch,c.signers+(90,),c.sigs+(b'fake',)),[90])
        s.send(1,s.bad_chain(1,L.batch('B'),1,epoch=0),HON)
        s.send(1,Chain(EPOCH,10000,L.batch('A'),(10000,),(b'fake',)),HON)
        s.send(R,c,[91])
    elif name=='all_90_collude':
        for i in BAD:
            s.inject(i,L.batch('STEAL','MINT','A'),1,HON[:5]);s.inject(i,L.batch('B'),2,HON[5:])
    else:raise ValueError(name)
    return s.run()

def random_case(L,seed):
    rng=random.Random(seed);s=Sim(L)
    for i in BAD:
        mode=rng.choices([0,1,2],weights=[5,3,2])[0]
        for _ in range(mode):
            r=rng.choice([1,2,3,F-1,F]) if rng.random()<.08 else rng.randint(1,8)
            vals=rng.sample(['PAY','A','B','STEAL','MINT'],rng.randint(0,3))
            s.inject(i,L.batch(*vals),r,rng.sample(HON,rng.randint(1,len(HON))),rng)
    return s.run()

CHECKS=('agreement','broadcast_vector_agreement','pay_included_all','no_double_spend','no_global_double_spend','no_theft','no_inflation')
def success(x):return all(x[k] for k in CHECKS)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--trials',type=int,default=200);ap.add_argument('--output');a=ap.parse_args()
    start=time.monotonic();L=Ledger();cases=['silence','double_spend','equivocation','theft_inflation','late_reveal','late_equivocation','forgery_replay_sybil','all_90_collude','deadline_violation','deadline_double_spend']
    fr={}
    for name in cases:
        x=fixed(L,name);fr[name]=x;print(name,'PASS' if success(x) else 'FAIL','roots=',x['distinct_state_roots'],flush=True)
    counts=Counter();failures=[]
    for seed in range(a.trials):
        x=random_case(L,seed)
        for k in CHECKS:counts[k]+=int(x[k])
        counts['all_invariants']+=int(success(x))
        if not success(x):failures.append({'seed':seed,'result':x})
    quorums=[{'threshold':q,'minimum_intersection':max(0,2*q-N),'safe_against_conflicting_certificates':2*q-N>F,'can_progress_if_all_bad_silent':q<=N-F} for q in range(1,N+1)]
    result={'quorum_tradeoff':{'minimum_safe_threshold':next(x['threshold'] for x in quorums if x['safe_against_conflicting_certificates']),'maximum_live_threshold_when_bad_silent':N-F,'thresholds_satisfying_both':[x['threshold'] for x in quorums if x['safe_against_conflicting_certificates'] and x['can_progress_if_all_bad_silent']]},'nodes':N,'malicious':F,'honest':N-F,'rounds':R,'fixed_real_ed25519':fr,'random_ideal_auth':{'trials':a.trials,'seed_range':[0,a.trials-1],'passes':dict(counts),'failures':failures},'elapsed_seconds':round(time.monotonic()-start,3),'limitations':['Static pre-known identities; synchronous honest-to-honest communication except negative test.','Scripted attacks, not exhaustive; malicious nodes modeled by a colluding scheduler; honest relays delivered on time.','One epoch and one-input/one-output UTXOs; full payload availability; wallet verification from fixed genesis. No Sybil admission, sockets, persistent history, resource stress, PQ or privacy.','Random runs abstract broadcast signatures; fixed tests and all wallet signatures use actual Ed25519.','No new consensus or proof claim.']}
    print(json.dumps({k:v for k,v in result.items() if k not in ('fixed_real_ed25519','limitations')},indent=2),flush=True)
    if a.output:
        with open(a.output,'w') as f:json.dump(result,f,indent=2)
    assert all(success(fr[k]) for k in cases[:-2])
    assert not fr['deadline_violation']['agreement']
    assert not fr['deadline_double_spend']['agreement'] and not fr['deadline_double_spend']['no_global_double_spend']
    assert counts['all_invariants']==a.trials
if __name__=='__main__':main()
