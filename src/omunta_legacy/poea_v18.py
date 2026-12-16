"""V18 research-only earned accountability: conserved recycling, identity lineage,
probation, and certificate-gated membership. Not integrated with spendable UTXOs.
All amounts are integer atoms; no authority or transfer API for the pool.
"""
from dataclasses import dataclass
from copy import deepcopy
from . import policy, poea as old, pq, hybrid_quorum as hq, regional_quorum as arq
from .codec import H, encode, fields, integer, hexstr, require

DOMAIN = 'OMUNTA/research/PoEA-recycling/v18'
LOCK = old.LOCK_ROUNDS
RECYCLE = 2 * LOCK
MAX_IDENTITIES = 512  # research bound, includes historical keys
MAX_PROOFS = old.MAX_PROOFS
MAX_GUARDIANS = old.MAX_GUARDIANS
RESERVE = 46


def shares(amount, epoch, seats):
    q, r = divmod(amount, len(seats))
    return {s: q + int((i-epoch) % len(seats) < r) for i,s in enumerate(seats)}


def scheduled_between(start, end):
    """Sum the exact halving schedule over [start,end), without looping per tick."""
    require(integer(start) and integer(end, start), 'schedule interval')
    result = 0
    while start < end and policy.reward(start):
        stop = min(end, (start//policy.HALVING+1)*policy.HALVING)
        result += (stop-start)*policy.reward(start); start = stop
    return result


@dataclass
class Account:
    seat: str
    key: str
    status: str
    admitted: int
    minted: int = 0
    recycled: int = 0
    available: int = 0
    locked: int = 0
    penalty: int = 0
    service: int = 0
    exit_until: int = 0


@dataclass
class Tranche:
    start: int
    total: int
    elapsed: int = 0


class Book:
    """Deterministic accounting independent of cryptographic admission. Only
    Ledger may call these transitions in protocol use. Book is a model, not an API
    for moving actual wallet funds. One slot pays at most one recipient per tick.
    """
    def __init__(self, seats, lock_rounds=LOCK, probation_rounds=LOCK,
                 recycle_rounds=RECYCLE, min_reserve=policy.ATOMS,
                 recycle_cap=policy.INITIAL):
        self.seats=tuple(sorted(seats))
        require(self.seats and len(set(self.seats))==len(self.seats), 'distinct seats')
        require(integer(lock_rounds,1,10*LOCK) and integer(probation_rounds,1,10*LOCK)
                and integer(recycle_rounds,1,10*RECYCLE) and integer(min_reserve,1,policy.cap())
                and integer(recycle_cap,1,policy.INITIAL), 'accounting parameters')
        self.lock_rounds=lock_rounds; self.probation_rounds=probation_rounds
        self.recycle_rounds=recycle_rounds; self.min_reserve=min_reserve; self.recycle_cap=recycle_cap
        self.accounts={s:Account(s,s,'active',0) for s in self.seats}
        self.occupants={s:s for s in self.seats}; self.candidates={}
        self.key_owner={s:s for s in self.seats}
        self.epoch=0; self.issued=0; self.scheduled=0
        self.pool=0; self.ready_by_seat=dict.fromkeys(self.seats,0); self.tranches=[]; self.maturities={}

    @property
    def ready(self): return sum(self.ready_by_seat.values())

    def active(self, op):
        return op in self.accounts and self.accounts[op].status=='active'

    def authorized(self, key):
        op=self.key_owner.get(key)
        return self.active(op) and self.accounts[op].key==key

    def earners(self):
        return {s:(self.occupants[s] if self.active(self.occupants[s]) else self.candidates.get(s))
                for s in self.seats}

    def eligible(self, key):
        op=self.key_owner.get(key)
        return op in self.accounts and self.accounts[op].key==key and op in self.earners().values()

    def nominate(self, seat, key):
        require(seat in self.occupants and not self.active(self.occupants[seat])
                and seat not in self.candidates, 'no vacant unassigned seat')
        require(key not in self.key_owner and len(self.key_owner)<MAX_IDENTITIES, 'known key or history limit')
        self.accounts[key]=Account(seat,key,'candidate',self.epoch)
        self.key_owner[key]=key; self.candidates[seat]=key

    def rotate(self, op, newkey):
        require(op in self.accounts and self.accounts[op].status in ('active','candidate'), 'not rotatable')
        require(newkey not in self.key_owner and len(self.key_owner)<MAX_IDENTITIES, 'known key or history limit')
        self.accounts[op].key=newkey; self.key_owner[newkey]=op

    def retire(self, op):
        require(op in self.accounts and self.accounts[op].status in ('active','candidate'), 'not retireable')
        a=self.accounts[op]
        if a.status=='candidate': del self.candidates[a.seat]
        a.status='retired'; a.exit_until=self.epoch+self.lock_rounds

    def target(self):
        # 80% of 46% of the nominal equal seat share over the latest reserve
        # window, plus a nonzero absolute floor. No fee/price oracle.
        start=max(0,self.epoch-self.lock_rounds)
        nominal=scheduled_between(start,self.epoch)
        return max(self.min_reserve,nominal*RESERVE*80//(100*100*len(self.seats)))

    def mature(self, op):
        a=self.accounts.get(op)
        return (a is not None and a.status=='candidate' and self.epoch-a.admitted>=self.probation_rounds
                and a.service*10>=self.probation_rounds*9 and a.locked>=self.target())

    def activate(self, op):
        require(self.mature(op), 'probation or earned reserve insufficient')
        a=self.accounts[op]; require(self.candidates.get(a.seat)==op and not self.active(self.occupants[a.seat]), 'candidate seat')
        self.occupants[a.seat]=op; del self.candidates[a.seat]; a.status='active'

    def slash(self, op):
        require(op in self.accounts and self.accounts[op].status!='banned', 'already banned or unknown operator')
        a=self.accounts[op]; n=a.locked
        if a.status=='candidate': del self.candidates[a.seat]
        a.status='banned'; a.locked=0; a.penalty+=n
        self.pool+=n
        if n: self.tranches.append(Tranche(self.epoch+1,n))
        self.invariant(); return n

    def _credit(self, op, fresh, recycled, bucket):
        a=self.accounts[op]; before=a.minted+a.recycled
        a.minted+=fresh; a.recycled+=recycled
        held=(a.minted+a.recycled)*RESERVE//100-before*RESERVE//100
        a.available+=fresh+recycled-held; a.locked+=held
        if held: bucket[op]=bucket.get(op,0)+held
        if fresh: a.service+=1

    def tick(self, participants):
        """One certified emission tick. Discipline is applied BEFORE this call.
        Missing seat shares are unissued (mint) or stay in the pool (recycling).
        No candidate is funded by recycling. No receipt => no compensation.
        """
        earn=self.earners(); epoch=self.epoch
        require(type(participants) in (set,frozenset) and participants<=set(earn.values())-{None}, 'ineligible service')
        for op,n in self.maturities.pop(epoch,{}).items():
            a=self.accounts[op]
            if a.status=='banned': continue
            if epoch<a.exit_until:
                dest=self.maturities.setdefault(a.exit_until,{})
                dest[op]=dest.get(op,0)+n
            else: a.locked-=n; a.available+=n
        # Each penalty becomes payable gradually over its own fixed horizon.
        # Unpaid shares accrue as ready backlog; they are not redistributed in
        # the same tick. The cap bounds catch-up even after a long outage.
        outstanding=[]
        for t in self.tranches:
            elapsed=max(0,min(self.recycle_rounds,epoch-t.start+1))
            for seat,quota in shares(t.total,t.start,self.seats).items():
                self.ready_by_seat[seat]+=quota*elapsed//self.recycle_rounds-quota*t.elapsed//self.recycle_rounds
            t.elapsed=elapsed
            if elapsed<self.recycle_rounds: outstanding.append(t)
        self.tranches=outstanding
        rewards=shares(policy.reward(epoch),epoch,self.seats)
        limits=shares(self.recycle_cap,epoch,self.seats)
        recycled={s:min(self.ready_by_seat[s],limits[s]) for s in self.seats}
        self.scheduled+=policy.reward(epoch); bucket={}; paid=0
        for seat,op in earn.items():
            if op not in participants: continue
            amount=rewards[seat]; extra=recycled[seat] if self.active(op) else 0
            self._credit(op,amount,extra,bucket); self.issued+=amount; paid+=extra; self.ready_by_seat[seat]-=extra
        self.pool-=paid
        if bucket:
            dest=self.maturities.setdefault(epoch+self.lock_rounds,{})
            for op,n in bucket.items(): dest[op]=dest.get(op,0)+n
        self.epoch+=1; self.invariant()

    def invariant(self):
        ac=self.accounts.values()
        require(0<=self.issued<=self.scheduled<=policy.cap(), 'supply ceiling')
        require(self.issued==sum(a.minted for a in ac), 'new issuance mismatch')
        require(self.pool==sum(a.penalty-a.recycled for a in ac), 'pool conservation')
        require(all(v>=0 for v in self.ready_by_seat.values()) and 0<=self.ready<=self.pool and self.pool==self.ready+sum(q-q*t.elapsed//self.recycle_rounds for t in self.tranches for q in shares(t.total,t.start,self.seats).values()), 'pool vesting')
        require(self.issued==self.pool+sum(a.available+a.locked for a in ac), 'money conservation')
        for a in ac:
            require(min(a.available,a.locked,a.penalty,a.minted,a.recycled)>=0 and
                    a.available+a.locked+a.penalty==a.minted+a.recycled, 'operator accounting')
            require(a.status!='banned' or not a.locked, 'banned reserve')

    def audit(self):
        self.invariant(); totals=dict.fromkeys(self.accounts,0)
        for epoch,bucket in self.maturities.items():
            require(epoch>=self.epoch,'past maturity')
            for op,n in bucket.items():
                require(n>0,'empty tranche')
                if self.accounts[op].status!='banned': totals[op]+=n
        require(all(a.locked==totals[op] for op,a in self.accounts.items()),'reserve maturity mismatch')
        require(all(self.key_owner.get(a.key)==op for op,a in self.accounts.items()),'identity lineage')
        require(all(self.accounts[op].seat==seat and self.accounts[op].status!='candidate' for seat,op in self.occupants.items()), 'occupant')
        require(all(self.accounts[op].seat==seat and self.accounts[op].status=='candidate' for seat,op in self.candidates.items()), 'candidate')

    def summary(self):
        ac=self.accounts.values()
        return dict(next_epoch=self.epoch,issued_atoms=self.issued,scheduled_atoms=self.scheduled,
                    available_atoms=sum(a.available for a in ac),locked_atoms=sum(a.locked for a in ac),
                    pool_atoms=self.pool,pool_ready_atoms=self.ready,burned_atoms=0,
                    cumulative_recycled_atoms=sum(a.recycled for a in ac),
                    cumulative_confiscated_atoms=sum(a.penalty for a in ac),
                    banned=sorted(op for op,a in self.accounts.items() if a.status=='banned'),
                    active=sum(a.status=='active' for a in ac),candidates=len(self.candidates),
                    maturity_target_atoms=self.target())


def genesis(p,start_unix,*,lock_rounds=LOCK,probation_rounds=LOCK,recycle_rounds=RECYCLE,
            min_reserve=policy.ATOMS,recycle_cap=policy.INITIAL):
    require(type(p) is arq.Policy and p.epoch==0 and 4<=len(p.index)<=MAX_GUARDIANS,'fixed geometry lab roster')
    require(integer(start_unix),'clock')
    Book(p.index,lock_rounds,probation_rounds,recycle_rounds,min_reserve,recycle_cap)
    return dict(protocol=DOMAIN,policy=p.wire(),start_unix=start_unix,lock_rounds=lock_rounds,
                probation_rounds=probation_rounds,recycle_rounds=recycle_rounds,min_reserve=min_reserve,
                recycle_cap=recycle_cap,reserve_percent=RESERVE)


def receipt_message(l,key):
    s=l.state
    return [DOMAIN,'receipt',l.pin,s.head,s.step,l.book.epoch,key]


def receipt(l,secret):
    key=arq.key_id(pq.public_key(secret)); require(l.book.eligible(key),'ineligible receipt')
    return dict(key=key,sig=pq.sign(secret,receipt_message(l,key)))


def authorization(l,kind,op,new_public=None):
    return [DOMAIN,'operator-consent',l.pin,l.state.head,l.state.step,kind,op,new_public]


def nomination(l,seat,secret):
    pk=pq.public_key(secret)
    return dict(seat=seat,public=pk,pop=pq.sign(secret,authorization(l,'nominate',seat,pk)))


def rotation(l,op,old_secret,new_secret):
    pk=pq.public_key(new_secret); m=authorization(l,'rotate',op,pk)
    return dict(op=op,public=pk,consent=pq.sign(old_secret,m),pop=pq.sign(new_secret,m))


def retirement(l,op,secret):
    return dict(op=op,consent=pq.sign(secret,authorization(l,'retire',op)))


def evidence(l,proof):
    key,eid=old.verify_evidence(l,proof)
    require(key in l.eligible_history[proof['step']], 'signer was ineligible at alleged offense')
    require(key in l.book.key_owner,'unknown historical identity')
    return l.book.key_owner[key],eid


def action(l,kind,*,receipts=(),proofs=(),change=None):
    return dict(kind=kind,epoch=l.book.epoch,receipts=sorted(receipts,key=lambda r:r['key']),
                proofs=sorted(proofs,key=lambda p:evidence(l,p)[0]),change=change)


def proposal(l,body):
    # All irreversible old COMMITs use the same schema; the payload binds the
    # complete membership transition. Evidence can verify old/rotation votes
    # with a bounded pair of proposals, without trusting supplied policies.
    return hq.proposal(l.state,H([DOMAIN,'action',body]))


def replacement(p,oldkey,new_public):
    require(oldkey in p.index,'unknown replaced key')
    name,pk=p.index[oldkey]
    rr=[arq.region(r.name,[new_public if k==pk else k for k in r.keys],r.faults) if r.name==name else r for r in p.regions]
    return arq.policy(p.epoch+1,rr,p.faults)


def ready_proposal(l,body,successor):
    return hq.proposal(l.state,proposal(l,body)['payload'],successor)


def quorum_capacity(p,keys):
    return len(keys)>=hq.flat_floor(p) and sum(sum(arq.key_id(k) in keys for k in r.keys)>=r.threshold for r in p.regions)>=p.threshold


class Ledger:
    """One serialized accounting history, pinned genesis, no autonomous BFT.
    The fixed regional geometry cannot be shrunk by revocation, key rotation,
    timeout or candidate nomination. Old and new quorum on key replacement.
    """
    def __init__(self,g,pin,records=(),*,now):
        require(fields(g,'protocol policy start_unix lock_rounds probation_rounds recycle_rounds min_reserve recycle_cap reserve_percent') and g['protocol']==DOMAIN,'genesis version')
        p=arq.parse_policy(g['policy'])
        params={k:g[k] for k in ('lock_rounds','probation_rounds','recycle_rounds','min_reserve','recycle_cap')}
        require(g==genesis(p,g['start_unix'],**params) and H(g)==pin and integer(now),'genesis/clock')
        self.g=deepcopy(g); self.pin=pin; self.state=hq.initial_state(pin,H([DOMAIN,'accounting',pin]),pin,p)
        self.parents={0:self.state}; self.eligible_history={0:frozenset(p.index)}; self.records=[]; self.book=Book(p.index,**params)
        self.publics={k:pk for k,(_,pk) in p.index.items()}; self.convictions={}; self.frozen=False
        for rec in records: self.apply(rec,now=now)

    def authorized(self,key): return key in self.state.policy.index and self.book.authorized(key)

    def prepare(self,body,*,now):
        require(not self.frozen and integer(now) and fields(body,'kind epoch receipts proofs change')
                and integer(body['epoch']) and body['epoch']==self.book.epoch,'action context')
        encode(body); kind=body['kind']; proofs=body['proofs']; rs=body['receipts']; change=body['change']
        require(kind in ('mint','discipline','nominate','rotate','retire','activate') and type(proofs) is list
                and len(proofs)<=MAX_PROOFS and type(rs) is list and len(rs)<=len(self.book.seats),'action bounds')
        convictions=[evidence(self,p) for p in proofs]; accused=[op for op,_ in convictions]
        require(accused==sorted(set(accused)) and all(self.book.accounts[op].status!='banned' for op in accused),'already convicted or duplicate')
        # Deterministic preview. No mutation before certificates are verified.
        b=deepcopy(self.book); pubs=dict(self.publics); sanctions=dict(self.convictions); nxt=None
        for op,eid in convictions: b.slash(op); sanctions[op]=eid
        if kind in ('mint','discipline'):
            require(change is None,'unexpected membership change')
            if kind=='discipline': require(bool(proofs) and not rs,'discipline format')
            else:
                require(now>=self.g['start_unix']+b.epoch*policy.ROUND_SECONDS,'round not due')
                seen=[]; participants=set()
                for r in rs:
                    require(fields(r,'key sig') and hexstr(r['key'],32) and b.eligible(r['key']),'receipt eligibility')
                    k=r['key']; require(pq.verify(pubs[k],receipt_message(self,k),r['sig']),'invalid receipt')
                    seen.append(k); participants.add(b.key_owner[k])
                require(seen==sorted(set(seen)) and len(participants)==len(seen),'duplicate or noncanonical receipts')
                b.tick(participants)
        else:
            require(not rs and not proofs,'discipline before membership')
            if kind=='nominate':
                require(fields(change,'seat public pop') and hexstr(change['seat'],32) and pq.valid_public(change['public']),'nomination')
                pk=change['public']; key=arq.key_id(pk); seat=change['seat']
                require(pq.verify(pk,authorization(self,kind,seat,pk),change['pop']),'candidate proof of possession')
                b.nominate(seat,key); pubs[key]=pk
            elif kind=='rotate':
                require(fields(change,'op public consent pop') and hexstr(change['op'],32) and pq.valid_public(change['public']),'rotation')
                op=change['op']; require(op in b.accounts,'unknown operator'); a=b.accounts[op]; previous=a.key; pk=change['public']; key=arq.key_id(pk)
                m=authorization(self,kind,op,pk)
                require(pq.verify(pubs[previous],m,change['consent']) and pq.verify(pk,m,change['pop']),'rotation consent')
                b.rotate(op,key); pubs[key]=pk
                if a.status=='active': nxt=replacement(self.state.policy,previous,pk)
            elif kind=='retire':
                require(fields(change,'op consent') and hexstr(change['op'],32) and change['op'] in b.accounts,'retirement')
                op=change['op']; a=b.accounts[op]
                require(pq.verify(pubs[a.key],authorization(self,kind,op),change['consent']),'retirement consent')
                b.retire(op)
                require(quorum_capacity(self.state.policy,{k for k in self.state.policy.index if b.authorized(k)}),'retirement would block quorum')
            else:
                require(fields(change,'op') and hexstr(change['op'],32) and change['op'] in b.accounts,'activation')
                op=change['op']; a=b.accounts[op]; previous=b.accounts[b.occupants[a.seat]].key
                b.activate(op); nxt=replacement(self.state.policy,previous,pubs[a.key])
        b.invariant()
        return b,pubs,sanctions,nxt,convictions

    def apply(self,record,*,now):
        require(fields(record,'step body votes ready') and integer(record['step']) and record['step']==self.state.step,'record step')
        encode(record); body=record['body']; b,pubs,sanctions,nxt,_=self.prepare(body,now=now)
        vs=record['votes']; require(type(vs) is list and all(fields(v,'key sig') and self.authorized(v['key']) for v in vs),'old signer ineligible')
        s=hq.verify_transition(self.state,proposal(self,body),vs)
        if nxt is not None:
            rv=record['ready']; require(type(rv) is list and all(fields(v,'key sig') and b.authorized(v['key']) for v in rv),'new signer ineligible')
            hq.verify_certificate(self.state,ready_proposal(self,body,nxt),rv,'ready',nxt)
            s=hq.State(s.chain,s.object_id,s.step,s.head,nxt)
        else: require(record['ready'] is None,'unexpected ready certificate')
        self.book=b; self.publics=pubs; self.convictions=sanctions; self.state=s
        self.parents[s.step]=s; self.eligible_history={**self.eligible_history,s.step:frozenset(k for k in s.policy.index if self.authorized(k))}; self.records.append(deepcopy(record)); return self.book.summary()

    def fork_status(self,record,*,now):
        require(fields(record,'step body votes ready') and integer(record['step'],0,self.state.step-1),'not historical')
        step=record['step']; other=Ledger(self.g,self.pin,self.records[:step],now=now); other.apply(record,now=now)
        return 'SAME' if other.state.head==self.parents[step+1].head else 'CONFLICT_FREEZE'


def exposure(locked_atoms, compromised):
    """Exact reserve at risk for the specified keys, not a market cost."""
    require(type(locked_atoms) is dict and all(integer(v) for v in locked_atoms.values()),'reserve map')
    require(type(compromised) in (set,frozenset) and compromised<=locked_atoms.keys(),'compromised set')
    return sum(locked_atoms[k] for k in compromised)
