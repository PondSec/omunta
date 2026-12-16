"""V17 PoEA research state machine. Not a spendable currency or admission protocol.

Fixed authenticated dual-floor roster; irreversible signed COMMIT at each parent.
Only objectively verified equivocation can revoke an identity. Gossip alone never
changes certificate thresholds or historical validity. All accounting in atoms.
"""
from collections import defaultdict
from copy import copy, deepcopy
import sqlite3
import threading
from . import pq, hybrid_quorum as hq, regional_quorum as arq, policy
from .codec import H, encode, decode, fields, integer, hexstr, require

DOMAIN = 'OMUNTA/research/PoEA/v1'
RESERVE_PERCENT = 46
LOCK_ROUNDS = 180 * 86400 // policy.ROUND_SECONDS
MAX_GUARDIANS = 100  # bounded single-frame PQ certificates and receipt sets
MAX_PROOFS = 16
MAX_PROOF_BYTES = 32768


def genesis(p, start_unix, lock_rounds=LOCK_ROUNDS):
    require(type(p) is arq.Policy and p.epoch == 0 and 4 <= len(p.index) <= MAX_GUARDIANS, 'fixed lab roster')
    require(integer(start_unix) and integer(lock_rounds, 1, 10 * LOCK_ROUNDS), 'lab clock/lock period')
    return {'protocol':DOMAIN, 'policy':p.wire(), 'start_unix':start_unix,
            'lock_rounds':lock_rounds, 'reserve_percent':RESERVE_PERCENT}


def allocation(epoch, keys):
    """Fixed roster shares; missing or excluded seats do not enrich other seats."""
    require(integer(epoch) and 1 <= len(keys) <= MAX_GUARDIANS, 'allocation')
    base, rem = divmod(policy.reward(epoch), len(keys))
    return {k:base + int((i-epoch) % len(keys) < rem) for i,k in enumerate(keys)}


class Book:
    """Credit ledger only, separate from v12 spendable UTXOs. No external deposits.
    Integer cumulative rounding per key: lifetime withheld = floor(46% earned).
    """
    def __init__(self, keys, lock_rounds):
        self.keys = tuple(sorted(keys)); self.lock_rounds = lock_rounds
        require(len(self.keys) == len(set(self.keys)) and self.keys, 'distinct seats')
        require(integer(lock_rounds,1,10*LOCK_ROUNDS), 'lock period')
        self.epoch = 0; self.issued = 0; self.scheduled = 0; self.burned = 0
        self.earned = dict.fromkeys(self.keys,0)
        self.available = dict.fromkeys(self.keys,0)
        self.locked = dict.fromkeys(self.keys,0)
        self.penalty = dict.fromkeys(self.keys,0)
        self.banned = set(); self.maturities = {}

    def slash(self, key):
        require(key in self.locked and key not in self.banned, 'already revoked or unknown')
        n = self.locked[key]; self.locked[key] = 0; self.burned += n; self.penalty[key] += n
        self.banned.add(key)
        # Tranches remain in the maturity index until expiry; banned keys never
        # release them. This avoids scanning all outstanding rounds on conviction.
        self.invariant(); return n

    def mint(self, participants):
        require(type(participants) in (set,frozenset) and participants <= set(self.keys)-self.banned, 'eligible participants')
        epoch = self.epoch; amounts = allocation(epoch,self.keys)
        self.scheduled += policy.reward(epoch)
        # Evidence is applied before entering mint(). Thus a proof committed at
        # the release boundary takes priority over all matured tranches.
        for k,n in self.maturities.pop(epoch,{}).items():
            if k not in self.banned:
                self.locked[k] -= n; self.available[k] += n
        new = {}
        for k in sorted(participants):
            n = amounts[k]; before = self.earned[k]; self.earned[k] += n
            withheld = self.earned[k]*RESERVE_PERCENT//100 - before*RESERVE_PERCENT//100
            self.available[k] += n-withheld; self.locked[k] += withheld; self.issued += n
            if withheld: new[k] = withheld
        if new: self.maturities[epoch+self.lock_rounds] = new
        self.epoch += 1; self.invariant()

    def invariant(self):
        require(0 <= self.issued <= self.scheduled <= policy.cap(), 'supply ceiling')
        require(self.issued == sum(self.earned.values()), 'issuance conservation')
        require(self.burned == sum(self.penalty.values()), 'burn accounting')
        for k in self.keys:
            require(min(self.available[k],self.locked[k],self.penalty[k])>=0, 'negative credit')
            require(self.available[k]+self.locked[k]+self.penalty[k]==self.earned[k], 'per-seat conservation')
            require(k not in self.banned or self.locked[k]==0, 'revoked reserve')
        require(sum(self.available.values())+sum(self.locked.values())+self.burned==self.issued, 'monetary conservation')

    def summary(self):
        return {'next_epoch':self.epoch,'scheduled_atoms':self.scheduled,'issued_atoms':self.issued,
                'unissued_atoms':self.scheduled-self.issued,'burned_atoms':self.burned,
                'available_atoms':sum(self.available.values()),'locked_atoms':sum(self.locked.values()),
                'revoked':sorted(self.banned)}


def receipt_message(s, epoch, key):
    return [DOMAIN,'service-receipt',s.chain,s.object_id,s.step,s.head,hq.policy_id(s.policy),epoch,key]


def service_receipt(secret, ledger):
    key=arq.key_id(pq.public_key(secret))
    require(ledger.authorized(key),'ineligible receipt')
    return {'key':key,'sig':pq.sign(secret,receipt_message(ledger.state,ledger.book.epoch,key))}


def checked_vote(ledger, step, proposal, vote):
    require(integer(step) and step in ledger.parents,'unknown certified parent')
    s=ledger.parents[step]
    m=hq._message(s,proposal,'commit',None)
    hq._check(s.policy,m,vote)
    return s


def evidence(step, first_proposal, first_vote, second_proposal, second_vote):
    return {'step':step,'first':{'proposal':first_proposal,'vote':first_vote},
            'second':{'proposal':second_proposal,'vote':second_vote}}


def verify_evidence(ledger, proof):
    require(fields(proof,'step first second') and len(encode(proof))<=MAX_PROOF_BYTES,'proof format/bound')
    a,b=proof['first'],proof['second']
    require(fields(a,'proposal vote') and fields(b,'proposal vote'),'proof pair')
    s=checked_vote(ledger,proof['step'],a['proposal'],a['vote'])
    # The helper checks BOTH signatures, signer equality, exact parent/domain,
    # and different irrevocable COMMIT messages. A same-message randomized
    # signature or an old vote in another context is not misconduct.
    eid=hq.equivocation(s,a['proposal'],a['vote'],b['proposal'],b['vote'])
    return a['vote']['key'],eid


def action(ledger, kind, receipts=(), proofs=()):
    require(kind in ('mint','discipline'),'action kind')
    return {'kind':kind,'epoch':ledger.book.epoch,
            'receipts':sorted(receipts,key=lambda r:r['key']),
            'proofs':sorted(proofs,key=lambda p:verify_evidence(ledger,p)[0])}


def proposal(ledger, body):
    return hq.proposal(ledger.state,H([DOMAIN,'action',body]))


class Ledger:
    """Deterministic, certificate-gated reward/discipline transition experiment.

    Authenticated genesis is an external input. No fork-choice: conflicting
    history must freeze. No dynamic admission or guardian rotation in this branch.
    """
    def __init__(self,g,pin,records=(),*,now):
        require(fields(g,'protocol policy start_unix lock_rounds reserve_percent') and g['protocol']==DOMAIN,'genesis version')
        p=arq.parse_policy(g['policy'])
        require(g==genesis(p,g['start_unix'],g['lock_rounds']) and H(g)==pin,'genesis pin mismatch')
        require(integer(now),'clock')
        self.g=deepcopy(g); self.pin=pin
        self.state=hq.initial_state(pin,H([DOMAIN,'accounting',pin]),pin,p)
        self.parents={0:self.state}; self.records=[]; self.book=Book(p.index,g['lock_rounds'])
        self.convictions={}; self.frozen=False
        for record in records: self.apply(record,now=now)

    def authorized(self,key): return key in self.state.policy.index and key not in self.book.banned

    def validate(self,body,*,now):
        require(integer(now) and fields(body,'kind epoch receipts proofs') and integer(body['epoch']) and body['epoch']==self.book.epoch,'action context')
        kind=body['kind']; proofs=body['proofs']; receipts=body['receipts']; p=self.state.policy
        require(kind in ('mint','discipline') and type(proofs) is list and len(proofs)<=MAX_PROOFS and type(receipts) is list and len(receipts)<=len(p.index),'action bounds')
        encode(body)
        convictions=[verify_evidence(self,x) for x in proofs]; accused=[k for k,_ in convictions]
        require(accused==sorted(set(accused)) and all(self.authorized(k) for k in accused),'duplicate or already convicted')
        if kind=='discipline': require(bool(proofs) and not receipts,'discipline does not issue rewards')
        else: require(now>=self.g['start_unix']+self.book.epoch*policy.ROUND_SECONDS,'round not due')
        allowed=set(p.index)-self.book.banned-set(accused); seen=[]
        for r in receipts:
            require(fields(r,'key sig') and hexstr(r['key'],32) and r['key'] in allowed,'receipt eligibility')
            k=r['key']; require(pq.verify(p.index[k][1],receipt_message(self.state,body['epoch'],k),r['sig']),'invalid receipt')
            seen.append(k)
        require(seen==sorted(set(seen)),'duplicate or noncanonical receipts')
        return convictions,set(seen)

    def apply(self,record,*,now):
        require(not self.frozen,'certified conflict: frozen')
        require(fields(record,'step body votes') and integer(record['step']) and record['step']==self.state.step,'record step')
        body=record['body']; convictions,participants=self.validate(body,now=now)
        require(type(record['votes']) is list and all(fields(v,'key sig') and self.authorized(v['key']) for v in record['votes']),'revoked/unknown certificate signer')
        encode(record)
        nxt=hq.verify_transition(self.state,proposal(self,body),record['votes'])
        # Certificate validity is based on the PREVIOUS certified ban list, not
        # local rumors. Convictions take effect only after this atomic step.
        book=deepcopy(self.book); sanctions=dict(self.convictions)
        for k,eid in convictions:
            book.slash(k); sanctions[k]=eid
        if body['kind']=='mint': book.mint(participants)
        book.invariant()
        self.book=book; self.convictions=sanctions; self.state=nxt; self.parents[nxt.step]=nxt
        self.records.append(deepcopy(record)); return self.book.summary()

    def fork_status(self,record,*,now):
        """A different certified record at an already known step is a conflict,
        never authority to replace local history. Verify from the pinned prefix.
        """
        require(fields(record,'step body votes') and integer(record['step'],0,self.state.step-1),'not historical')
        step=record['step']; other=Ledger(self.g,self.pin,self.records[:step],now=now)
        other.apply(record,now=now)
        return 'SAME' if other.state.head==self.parents[step+1].head else 'CONFLICT_FREEZE'


class DurableSigner:
    """Persistent sign-once lab API. No snapshot immunity, remote signing or BFT view change."""
    def __init__(self,path,secret,pin):
        self.secret=secret; self.pin=pin; self.key=arq.key_id(pq.public_key(secret)); self.mu=threading.RLock()
        self.db=sqlite3.connect(path,isolation_level=None,check_same_thread=False)
        self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS votes(step INTEGER PRIMARY KEY,head TEXT NOT NULL,payload TEXT NOT NULL,vote BLOB NOT NULL)')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.executemany('INSERT OR IGNORE INTO meta VALUES (?,?)',[('pin',pin),('key',self.key)])
            require(dict(self.db.execute('SELECT k,v FROM meta'))=={'pin':pin,'key':self.key},'signer identity mismatch')
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); self.db.close(); raise

    def close(self): self.db.close()

    def vote(self,ledger,body,*,now,pool=None):
        require(not ledger.frozen and ledger.pin==self.pin and ledger.authorized(self.key),'signer ineligible or frozen')
        convictions,_=ledger.validate(body,now=now)
        if pool is not None:
            require(pool.ledger is ledger and not pool.quarantined(self.key),'locally quarantined signer')
            # Local *signing* policy, not verifier rule. An omitted known proof
            # blocks this signer (potential liveness cost), never rewrites history.
            mandatory={verify_evidence(ledger,p)[0] for p in pool.pending()[:MAX_PROOFS]}
            require(mandatory <= {k for k,_ in convictions},'known proof omitted')
        pr=proposal(ledger,body); s=ledger.state
        with self.mu:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                last=self.db.execute('SELECT step,head FROM votes ORDER BY step DESC LIMIT 1').fetchone()
                require(last is None or (last[0]<=s.step and last[0] in ledger.parents and ledger.parents[last[0]].head==last[1]),'stale or conflicting ancestry')
                old=self.db.execute('SELECT head,payload,vote FROM votes WHERE step=?',(s.step,)).fetchone()
                if old is not None:
                    require(old[:2]==(s.head,pr['payload']),'sign-once conflict'); v=decode(old[2])
                    checked_vote(ledger,s.step,pr,v)
                else:
                    v=hq.vote(self.secret,s,pr)
                    self.db.execute('INSERT INTO votes VALUES (?,?,?,?)',(s.step,s.head,pr['payload'],encode(v)))
                self.db.execute('COMMIT'); return v
            except BaseException:
                self.db.execute('ROLLBACK'); raise


class Store:
    """Durable certified history, single-writer local lab use.

    Replays every record from the independently pinned genesis on startup.
    Stores a validated conflicting certificate before freezing. No rollback or
    automated fork choice. The database is NOT immune to full host rollback.
    """
    ledger_type = Ledger
    record_fields = 'step body votes'

    def __init__(self,path,g,pin,*,now):
        self.mu=threading.RLock()
        self.db=sqlite3.connect(path,isolation_level=None,check_same_thread=False)
        self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS records(step INTEGER PRIMARY KEY,record BLOB NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS conflict(step INTEGER PRIMARY KEY,record BLOB NOT NULL)')
        try:
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('chain',?)",(pin,))
            require(dict(self.db.execute('SELECT k,v FROM meta'))=={'chain':pin},'store chain mismatch')
            rows=self.db.execute('SELECT step,record FROM records ORDER BY step').fetchall()
            require(all(i==row[0] for i,row in enumerate(rows)),'noncontiguous history')
            self.ledger=self.ledger_type(g,pin,[decode(row[1]) for row in rows],now=now)
            for i,raw in self.db.execute('SELECT step,record FROM conflict'):
                rec=decode(raw); require(rec['step']==i and self.ledger.fork_status(rec,now=now)=='CONFLICT_FREEZE','stored conflict invalid')
                self.ledger.frozen=True
        except BaseException:
            self.db.close(); raise

    def close(self):
        with self.mu: self.db.close()

    def get(self,step):
        require(integer(step),'record index')
        with self.mu:
            if step>=self.ledger.state.step: return None
            return deepcopy(self.ledger.records[step])

    def add(self,record,*,now):
        with self.mu:
            l=self.ledger; require(not l.frozen,'certified conflict: frozen')
            require(fields(record,self.record_fields) and integer(record['step']),'record format')
            step=record['step']
            if step<l.state.step:
                if l.fork_status(record,now=now)=='SAME': return False
                self.db.execute('INSERT INTO conflict VALUES (?,?)',(step,encode(record)))
                l.frozen=True; return False
            require(step==l.state.step,'missing parent')
            candidate=copy(l); candidate.parents=dict(l.parents); candidate.records=list(l.records)
            candidate.apply(record,now=now)
            self.db.execute('INSERT INTO records VALUES (?,?)',(step,encode(record)))
            l.__dict__.update(candidate.__dict__); return True
