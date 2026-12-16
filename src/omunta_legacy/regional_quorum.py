"""ARQ research-only regional quorums and certified handoffs.

No proof of real operator/domain independence. No changes to the monetary ledger.
All keys are ordinary, exportable software keys. An authenticated policy is required.
"""
from dataclasses import dataclass
from functools import cached_property
import re
import sqlite3
from . import pq, rioc
from .codec import H, encode, fields, hexstr, integer, require, Reject

DOMAIN = 'OMUNTA/research/ARQ/v1'
MAX_REGIONS, MAX_REGION_KEYS, MAX_KEYS = 31, 121, 240


def _shape(sizes, thresholds, regional_threshold):
    require(type(sizes) in (list, tuple) and 1 <= len(sizes) <= 1000, 'region count')
    require(type(thresholds) in (list, tuple) and len(thresholds) == len(sizes), 'threshold shape')
    require(all(integer(n, 1, 1000000) and integer(q, 1, n) and 2*q > n
                for n,q in zip(sizes, thresholds)), 'local majority thresholds')
    require(integer(regional_threshold, 1, len(sizes)) and 2*regional_threshold > len(sizes), 'regional majority threshold')


def audit_counts(sizes, thresholds, regional_threshold, compromised, offline=None):
    """EXACT certificate intersection and capacity for disjoint fixed regions.

    Compromised keys may sign BOTH decisions; others sign at most one per object
    and step. Offline counts are extra honest keys that cannot sign. They affect
    capacity, not historical safety. Not a complete consensus/liveness proof.
    """
    _shape(sizes, thresholds, regional_threshold)
    require(type(compromised) in (list, tuple) and len(compromised)==len(sizes)
            and all(integer(b,0,n) for b,n in zip(compromised,sizes)), 'compromised counts')
    if offline is None: offline = [0]*len(sizes)
    require(type(offline) in (list, tuple) and len(offline)==len(sizes)
            and all(integer(o,0,n-b) for o,n,b in zip(offline,sizes,compromised)), 'offline counts')
    vulnerable = [i for i,(n,q,b) in enumerate(zip(sizes,thresholds,compromised)) if b>=2*q-n]
    live = [i for i,(n,q,b,o) in enumerate(zip(sizes,thresholds,compromised,offline)) if n-b-o>=q]
    needed = 2*regional_threshold-len(sizes)
    return {'total_keys':sum(sizes),'compromised_keys':sum(compromised),
            'vulnerable_regions':vulnerable,'live_regions':live,'required_overlap_regions':needed,
            'conflict_possible':len(vulnerable)>=needed,'certificate_capacity':len(live)>=regional_threshold}


def certificate_witness(sizes, thresholds, regional_threshold, compromised):
    """Construct an explicit conflicting pair when the exact criterion fails.
    Signer IDs are (region index, local key index); first b indices are faulty.
    """
    a=audit_counts(sizes,thresholds,regional_threshold,compromised)
    if not a['conflict_possible']: return None
    both=set(a['vulnerable_regions'][:a['required_overlap_regions']])
    rest=[i for i in range(len(sizes)) if i not in both]
    split=regional_threshold-len(both)
    left=set(rest[:split]); right=set(rest[split:])
    A=set(); B=set()
    for i,(n,q,b) in enumerate(zip(sizes,thresholds,compromised)):
        if i in both:
            shared=min(q,b); need=q-shared
            A.update((i,j) for j in list(range(shared))+list(range(b,b+need)))
            B.update((i,j) for j in list(range(shared))+list(range(b+need,b+2*need)))
        elif i in left: A.update((i,j) for j in range(q))
        elif i in right: B.update((i,j) for j in range(q))
    assert all(j<compromised[i] for i,j in A&B)
    return A,B


def threshold_plan(sizes, local_faults, region_faults):
    """Largest quorum thresholds preserving capacity throughout an explicit envelope.
    Up to F regions may exceed their local f entirely; every other region has <=f
    faulty/unavailable keys. Region labels are not evidence of independence.
    """
    require(type(sizes) in (list,tuple) and 1<=len(sizes)<=1000, 'region count')
    require(type(local_faults) in (list,tuple) and len(local_faults)==len(sizes), 'fault shape')
    require(integer(region_faults,0,(len(sizes)-1)//3), 'region fault budget')
    require(all(integer(n,1,1000000) and integer(f,0,(n-1)//3) for n,f in zip(sizes,local_faults)), 'local fault budget')
    q=[n-f for n,f in zip(sizes,local_faults)]
    R=len(sizes)-region_faults
    maximum=sum(local_faults)+sum(sorted(q,reverse=True)[:region_faults])
    return {'regions':len(sizes),'sizes':list(sizes),'local_faults':list(local_faults),
            'local_thresholds':q,'region_faults':region_faults,'regional_threshold':R,
            'max_faulty_keys_in_envelope':maximum,'total_keys':sum(sizes),
            'min_faulty_keys_for_conflict':sum(sorted(2*t-n for t,n in zip(q,sizes))[:2*R-len(sizes)]),
            'operator_independence_proven':False,'admission_authorized':False}


def cut_budget(plan, path_costs, bad_roots, ingress_edges):
    """RIOC cut -> upper bound on the number of over-budget regions.
    Requires globally disjoint paths across all seats, not just within a region.
    The budget is supplied by the verifier, not inferred from signatures.
    """
    f=plan['local_faults']; F=plan['region_faults']
    require(type(path_costs) in (list,tuple) and len(path_costs)==len(f)
            and all(integer(k,1,rioc.MAX_K) for k in path_costs),'path costs')
    require(integer(bad_roots,0,rioc.MAX_ROOTS) and integer(ingress_edges,0,rioc.MAX_EDGES),'cut assumptions')
    costs=sorted((x+1)*k for x,k in zip(f,path_costs))
    budget=bad_roots+ingress_edges
    left=budget; count=0
    for c in costs:
        if left<c: break
        left-=c; count+=1
    return {'cut_budget':budget,'region_failure_costs':costs,'max_over_budget_regions':count,
            'first_unprotected_cut_budget':sum(costs[:F+1]),'conditional_envelope_holds':count<=F,
            'operator_independence_proven':False,'admission_authorized':False}


@dataclass(frozen=True)
class Region:
    name: str
    keys: tuple
    faults: int
    def __post_init__(self):
        require(type(self.name) is str and re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,31}',self.name) is not None,'region label')
        require(type(self.keys) is tuple and 1<=len(self.keys)<=MAX_REGION_KEYS and all(pq.valid_public(k) for k in self.keys), 'region keys')
        require(tuple(sorted(set(self.keys)))==self.keys,'canonical distinct keys')
        require(integer(self.faults,0,(len(self.keys)-1)//3),'region fault budget')
    @property
    def threshold(self): return len(self.keys)-self.faults
    def wire(self): return {'name':self.name,'keys':list(self.keys),'faults':self.faults}


def region(name, keys, faults=None):
    keys=tuple(sorted(keys))
    return Region(name,keys,(len(keys)-1)//3 if faults is None else faults)


@dataclass(frozen=True)
class Policy:
    epoch: int
    regions: tuple
    faults: int
    def __post_init__(self):
        require(integer(self.epoch) and type(self.regions) is tuple and 1<=len(self.regions)<=MAX_REGIONS,'policy epoch/regions')
        require(all(type(r) is Region for r in self.regions),'policy region type')
        names=tuple(r.name for r in self.regions)
        require(tuple(sorted(set(names)))==names,'canonical distinct region labels')
        keys=[k for r in self.regions for k in r.keys]
        require(len(keys)<=MAX_KEYS and len(keys)==len(set(keys)), 'key reused across regions or policy too large')
        require(integer(self.faults,0,(len(self.regions)-1)//3),'policy fault budget')
    @property
    def threshold(self): return len(self.regions)-self.faults
    def wire(self): return {'epoch':self.epoch,'regions':[r.wire() for r in self.regions],'faults':self.faults}
    @cached_property
    def digest(self): return H([DOMAIN,'policy',self.wire()])
    @cached_property
    def index(self):
        # Return immutable mapping entries. No mutable authorization cache.
        from types import MappingProxyType
        return MappingProxyType({key_id(k):(r.name,k) for r in self.regions for k in r.keys})
    def plan(self): return threshold_plan([len(r.keys) for r in self.regions],[r.faults for r in self.regions],self.faults)


def policy(epoch, regions, faults=None):
    regions=tuple(sorted(regions,key=lambda r:r.name))
    return Policy(epoch,regions,(len(regions)-1)//3 if faults is None else faults)


def parse_policy(w):
    require(fields(w,'epoch regions faults') and type(w['regions']) is list and 1<=len(w['regions'])<=MAX_REGIONS,'policy wire')
    rr=[]
    for r in w['regions']:
        require(fields(r,'name keys faults') and type(r['keys']) is list and 1<=len(r['keys'])<=MAX_REGION_KEYS,'region wire')
        rr.append(Region(r['name'],tuple(r['keys']),r['faults']))
    return Policy(w['epoch'],tuple(rr),w['faults'])


def key_id(public):
    require(pq.valid_public(public),'key format')
    return H([DOMAIN,'key',public])


def rioc_envelope(snapshot, p, proofs, *, trusted_roots, bad_roots, ingress_edges):
    """Verify globally disjoint RIOC allocations and compute a CONDITIONAL envelope.
    snapshot must be returned by rioc.verify_snapshot with a verifier-pinned view.
    trusted_roots and cut bounds are local assumptions, never candidate credentials.
    This audit does not authorize the policy or require storage, PoW, or stake.
    """
    require(type(snapshot) is rioc.Snapshot and type(p) is Policy,'RIOC/policy type')
    require(snapshot.ctx[1]==p.epoch,'RIOC snapshot/policy epoch mismatch')
    require(type(proofs) is dict and set(proofs)=={r.name for r in p.regions},'regional RIOC proof coverage')
    require(type(trusted_roots) in (tuple,list,set,frozenset) and len(trusted_roots)==len(set(trusted_roots))
            and all(hexstr(x,32) and x in snapshot.nodes and x not in snapshot.candidates for x in trusted_roots),'verifier roots')
    roots=set(trusted_roots)
    require(integer(bad_roots,0,len(roots)) and integer(ingress_edges,0,len(snapshot.edges)),'cut assumptions')
    used=set(); ks=[]
    for r in p.regions:
        pair=proofs[r.name]
        require(type(pair) in (tuple,list) and len(pair)==2,'regional RIOC proof pair')
        rp,cert=pair
        roster=[rioc.node_id(k) for k in r.keys]
        require(type(rp) is rioc.Policy and set(rp.roots)<=roots,'untrusted RIOC roots')
        rioc.verify(snapshot,rp,roster,cert)
        ks.append(rp.k)
        for path in cert['routes']:
            require(not (used & set(path[:-1])),'cross-region RIOC capacity reuse')
            used.update(path[:-1])
    return {**cut_budget(p.plan(),ks,bad_roots,ingress_edges),'policy':p.digest,'snapshot':snapshot.digest,
            'routes':sum(len(r.keys)*k for r,k in zip(p.regions,ks)),'distinct_used_vertices':len(used)}


@dataclass(frozen=True)
class State:
    chain: str
    object_id: str
    step: int
    head: str
    policy: Policy
    def __post_init__(self):
        require(hexstr(self.chain,32) and hexstr(self.object_id,32) and hexstr(self.head,32) and integer(self.step) and type(self.policy) is Policy,'state')


def initial_state(chain, object_id, pin, p):
    require(hexstr(pin,32) and type(p) is Policy,'authenticated anchor required')
    return State(chain,object_id,0,H([DOMAIN,'initial',chain,object_id,pin,p.digest]),p)


def proposal(s, payload, successor=None):
    require(type(s) is State and hexstr(payload,32),'proposal')
    if successor is None:
        return {'kind':'advance','payload':payload,'successor':s.policy.digest}
    require(type(successor) is Policy and successor.epoch==s.policy.epoch+1,'successor epoch')
    return {'kind':'rotate','payload':payload,'successor':successor.digest}


def validate_proposal(s, pr, successor):
    require(type(s) is State and fields(pr,'kind payload successor') and hexstr(pr['payload'],32),'proposal fields')
    require(pr==proposal(s,pr['payload'],successor),'proposal/policy binding')
    return True


def _message(s, pr, role, successor=None):
    validate_proposal(s,pr,successor)
    require(role in ('commit','ready') and (role!='ready' or successor is not None),'vote role')
    return [DOMAIN,role,s.chain,s.object_id,s.step,s.head,s.policy.digest,pr]


def vote(secret, s, pr, role='commit', successor=None):
    m=_message(s,pr,role,successor)
    pk=pq.public_key(secret); kid=key_id(pk)
    p=s.policy if role=='commit' else successor
    require(kid in p.index,'unauthorized signer')
    return {'key':kid,'sig':pq.sign(secret,m)}


def verify_certificate(s, pr, votes, role='commit', successor=None):
    m=_message(s,pr,role,successor)
    p=s.policy if role=='commit' else successor
    require(type(votes) is list and 1<=len(votes)<=len(p.index),'certificate count')
    counts={r.name:0 for r in p.regions}; seen=set()
    for v in votes:
        require(fields(v,'key sig') and hexstr(v['key'],32) and v['key'] in p.index and v['key'] not in seen,'unknown or duplicate vote')
        name,pk=p.index[v['key']]
        require(pq.verify(pk,m,v['sig']),'invalid vote signature')
        counts[name]+=1; seen.add(v['key'])
    live=[r.name for r in p.regions if counts[r.name]>=r.threshold]
    require(len(live)>=p.threshold,'insufficient regional quorums')
    encode(votes) # independent bounded certificate frame
    return tuple(live)


def verify_transition(s, pr, old_votes, successor=None, ready_votes=None):
    verify_certificate(s,pr,old_votes,'commit',successor)
    if successor is None:
        require(ready_votes is None,'unexpected successor certificate')
    else:
        verify_certificate(s,pr,ready_votes,'ready',successor)
    # Signature encodings are not included in the decision identity.
    return State(s.chain,s.object_id,s.step+1,H(_message(s,pr,'commit',successor)),successor or s.policy)


class PersistentVoter:
    """One vote per chain/object/step/role; persist before returning signature.
    No view change, anti-snapshot or unexportability claim. A lost quorum can stall.
    Never use a snapshot restored database to sign without independent recovery.
    """
    def __init__(self,path,secret):
        self.secret=secret; self.kid=key_id(pq.public_key(secret))
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        try:
            self.db.execute('PRAGMA journal_mode=WAL')
            self.db.execute('PRAGMA synchronous=FULL')
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('CREATE TABLE IF NOT EXISTS meta (id INTEGER PRIMARY KEY CHECK(id=1), kid TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS votes (chain TEXT,obj TEXT,step INTEGER,role TEXT,digest TEXT,sig TEXT, PRIMARY KEY(chain,obj,step,role))')
            self.db.execute('INSERT OR IGNORE INTO meta VALUES (1,?)',(self.kid,))
            require(self.db.execute('SELECT kid FROM meta WHERE id=1').fetchone()==(self.kid,), 'database key mismatch')
            self.db.commit()
        except BaseException:
            self.db.close(); raise
    def close(self): self.db.close()
    def sign(self,s,pr,role='commit',successor=None):
        m=_message(s,pr,role,successor)
        p=s.policy if role=='commit' else successor
        require(self.kid in p.index,'unauthorized signer')
        d=H(m); slot=(s.chain,s.object_id,s.step,role)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT digest,sig FROM votes WHERE chain=? AND obj=? AND step=? AND role=?',slot).fetchone()
            if row is not None:
                require(row[0]==d,'conflicting durable vote'); sig=row[1]
                require(pq.verify(p.index[self.kid][1],m,sig),'corrupt stored vote')
            else:
                sig=pq.sign(self.secret,m)
                self.db.execute('INSERT INTO votes VALUES (?,?,?,?,?,?)',(*slot,d,sig))
            self.db.commit()
        except BaseException:
            self.db.rollback(); raise
        return {'key':self.kid,'sig':sig}


class HistoricalConflict(Reject): pass


class History:
    """Local pinned history, not a global fork choice or freshness proof."""
    def __init__(self,s):
        require(type(s) is State,'authenticated state required')
        self.tip=s; self.states={s.head:s}; self.children={}
    def apply(self,parent,pr,old_votes,successor=None,ready_votes=None):
        require(hexstr(parent,32) and parent in self.states,'unknown/stale parent')
        new=verify_transition(self.states[parent],pr,old_votes,successor,ready_votes)
        if parent in self.children:
            if self.children[parent]!=new.head: raise HistoricalConflict('two valid conflicting transitions; quarantine')
            return 'already-known'
        require(parent==self.tip.head,'non-tip parent')
        self.children[parent]=new.head; self.states[new.head]=new; self.tip=new
        return 'advanced'
