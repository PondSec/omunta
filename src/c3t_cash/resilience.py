"""V16 research: correlated failure and cost-of-capture audit.

All costs and action coverage are verifier-supplied hypothetical assumptions.
Not an identity oracle, consensus implementation or monetary authorization.
The optimizer is local-only; never expose it to untrusted network input.
"""
from dataclasses import dataclass
from itertools import accumulate
from math import isfinite
from .codec import integer, require, fields, H, hexstr, encode
from . import policy as money

MAX_KEYS = 100_000
MAX_SOLVER_KEYS = 5_000
MAX_ACTIONS = 10_000
MAX_INCIDENCES = 200_000


@dataclass(frozen=True)
class Shape:
    sizes: tuple
    local: tuple
    regional: int
    flat: int = 0

    def __post_init__(self):
        require(type(self.sizes) is tuple and 1 <= len(self.sizes) <= 1000, 'region count')
        require(type(self.local) is tuple and len(self.local) == len(self.sizes), 'local shape')
        require(all(integer(n,1,MAX_KEYS) and integer(q,1,n) and 2*q>n
                    for n,q in zip(self.sizes,self.local)), 'local majority')
        require(self.n <= MAX_KEYS, 'total keys')
        require(integer(self.regional,0,len(self.sizes)) and (self.regional==0 or 2*self.regional>len(self.sizes)), 'regional majority')
        require(integer(self.flat,0,self.n) and (self.flat==0 or 2*self.flat>self.n), 'flat majority')
        require(self.regional or self.flat, 'no quorum rule')

    @property
    def n(self): return sum(self.sizes)

    @property
    def groups(self):
        ends=tuple(accumulate(self.sizes))
        return tuple(range(a,b) for a,b in zip((0,)+ends[:-1],ends))

    def wire(self):
        return dict(sizes=list(self.sizes),local=list(self.local),regional=self.regional,flat=self.flat)

    def quorum(self, keys):
        keys=set(keys)
        require(all(integer(k,0,self.n-1) for k in keys),'key index')
        if len(keys)<self.flat: return False
        return sum(sum(k in keys for k in g)>=q for g,q in zip(self.groups,self.local))>=self.regional

    def capacity(self, unavailable):
        """Honest certificate capacity, NOT distributed progress."""
        unavailable=set(unavailable)
        require(all(integer(k,0,self.n-1) for k in unavailable),'key index')
        return self.quorum(set(range(self.n))-unavailable)


def shape(sizes, mode='hybrid'):
    sizes=tuple(sizes)
    require(mode in ('regional','flat','hybrid'),'mode')
    require(sizes and all(integer(n,1,MAX_KEYS) for n in sizes),'sizes')
    n=sum(sizes); m=len(sizes)
    return Shape(sizes,tuple(x-(x-1)//3 for x in sizes),
                 0 if mode=='flat' else m-(m-1)//3,
                 0 if mode=='regional' else n-(n-1)//3)


def independent_bounds(p):
    """Provable lower bound for equivocation; exact blocking cardinality.

    Regional-only and flat-only safety bounds are exact. For AND policies the
    max of the two lower bounds need not be tight; use independent_minimum.
    """
    require(type(p) is Shape,'shape')
    rs=sum(sorted(2*q-n for n,q in zip(p.sizes,p.local))[:2*p.regional-len(p.sizes)]) if p.regional else 0
    fs=2*p.flat-p.n if p.flat else 0
    rb=sum(sorted(n-q+1 for n,q in zip(p.sizes,p.local))[:len(p.sizes)-p.regional+1]) if p.regional else p.n+1
    fb=p.n-p.flat+1 if p.flat else p.n+1
    return {'safety_lower_keys':max(rs,fs),'blocking_exact_keys':min(rb,fb),
            'regional_safety_keys':rs,'flat_safety_keys':fs,
            'safety_bound_exact':not (p.flat and p.regional)}


@dataclass(frozen=True)
class Action:
    name: str
    keys: tuple
    cost: int
    kind: str = 'hypothetical'
    def __post_init__(self):
        require(type(self.name) is str and 0<len(self.name)<=128 and self.name.isascii(),'action name')
        require(type(self.keys) is tuple and self.keys and all(integer(k,0,MAX_KEYS-1) for k in self.keys),'action keys')
        require(tuple(sorted(set(self.keys)))==self.keys,'canonical action keys')
        require(integer(self.cost,1,10**9),'positive integer scenario cost')
        require(type(self.kind) is str and 0<len(self.kind)<=64 and self.kind.isascii(),'action kind')


def _actions(p, actions):
    require(type(actions) in (tuple,list) and 0<=len(actions)<=MAX_ACTIONS,'action count')
    require(all(type(a) is Action and a.keys[-1]<p.n for a in actions),'action scope')
    require(len({a.name for a in actions})==len(actions),'duplicate action names')
    require(sum(len(a.keys) for a in actions)<=MAX_INCIDENCES,'action incidence limit')
    return tuple(actions)


def _pair(p, bad, a, b):
    """Turn integer per-region counts into a concrete independently checkable pair."""
    A=set(); B=set(); bad=set(bad)
    for g,na,nb in zip(p.groups,a,b):
        n=len(g); overlap=max(0,na+nb-n)
        shared=sorted(set(g)&bad)[:overlap]
        require(len(shared)==overlap,'invalid intersection witness')
        rest=sorted(set(g)-set(shared)); na-=overlap; nb-=overlap
        require(na>=0 and nb>=0 and na+nb<=len(rest),'invalid counts')
        A.update(shared+rest[:na]); B.update(shared+rest[na:na+nb])
    require(p.quorum(A) and p.quorum(B) and A&B<=bad,'invalid pair witness')
    return {'first':sorted(A),'second':sorted(B),'intersection':sorted(A&B)}


class _MILP:
    def __init__(self): self.lo=[]; self.hi=[]; self.cost=[]; self.rows=[]; self.rl=[]; self.ru=[]
    def var(self, hi=1, cost=0):
        i=len(self.lo); self.lo.append(0); self.hi.append(hi); self.cost.append(cost); return i
    def row(self, terms, lo=-float('inf'), hi=float('inf')):
        self.rows.append(terms); self.rl.append(lo); self.ru.append(hi)
    def solve(self, seconds):
        import numpy as np
        from scipy.optimize import milp, Bounds, LinearConstraint
        from scipy.sparse import coo_array
        i=[];j=[];v=[]
        for r,terms in enumerate(self.rows):
            for k,c in terms.items(): i.append(r); j.append(k); v.append(c)
        matrix=coo_array((np.asarray(v,dtype=float),(np.asarray(i,dtype=np.int32),np.asarray(j,dtype=np.int32))),shape=(len(self.rows),len(self.lo))).tocsc()
        return milp(np.asarray(self.cost,dtype=float), integrality=np.ones(len(self.lo)),
                    bounds=Bounds(self.lo,self.hi), constraints=LinearConstraint(matrix,self.rl,self.ru),
                    options={'time_limit':seconds,'mip_rel_gap':0.0})


def _add_quorums(m,p,counts):
    """counts[i] is a linear expression for the number of compromised keys in i."""
    A=[];B=[]; YA=[];YB=[]
    for n,q,expr in zip(p.sizes,p.local,counts):
        a=m.var(n); b=m.var(n); A.append(a);B.append(b)
        m.row({a:1,b:1,**{j:-c for j,c in expr.items()}},hi=n)
        if p.regional:
            y=m.var();z=m.var(); YA.append(y);YB.append(z)
            m.row({a:1,y:-q},lo=0);m.row({b:1,z:-q},lo=0)
    if p.regional:
        m.row({i:1 for i in YA},lo=p.regional);m.row({i:1 for i in YB},lo=p.regional)
    if p.flat:
        m.row({i:1 for i in A},lo=p.flat);m.row({i:1 for i in B},lo=p.flat)
    return A,B


def _result(res, build):
    """Never interpret timeout/unknown as a security guarantee."""
    if res.status==2: return {'status':'model_infeasible','minimum':None,'witness':None}
    if res.x is None: return {'status':'unknown','minimum':None,'witness':None}
    vals=[int(round(x)) for x in res.x]
    if any(not isfinite(float(x)) or abs(x-y)>1e-5 for x,y in zip(res.x,vals)):
        return {'status':'unknown','minimum':None,'witness':None}
    try: w=build(vals)
    except ValueError: return {'status':'unknown','minimum':None,'witness':None}
    if res.fun is None or abs(w['cost']-res.fun)>1e-4:
        return {'status':'unknown','minimum':None,'witness':None}
    return {'status':'solver_optimal' if res.status==0 else 'feasible_upper_bound',
            'minimum':w['cost'] if res.status==0 else None,'witness':w}


def _time(seconds):
    require(type(seconds) in (int,float) and isfinite(seconds) and 0<seconds<=120,'local solver time limit')


def independent_minimum(p, seconds=10):
    """Exact integer formulation with O(regions) variables; unit cost per key."""
    require(type(p) is Shape,'shape');_time(seconds)
    m=_MILP(); bs=[m.var(n,1) for n in p.sizes]
    A,B=_add_quorums(m,p,[{i:1} for i in bs])
    def build(v):
        bad=[k for g,j in zip(p.groups,bs) for k in list(g)[:v[j]]]
        return {'cost':len(bad),'affected_keys':bad,**_pair(p,bad,[v[i] for i in A],[v[i] for i in B])}
    return _result(m.solve(seconds),build)


def minimum_attack(p, actions, goal='safety', seconds=10):
    """Find a minimum-cost modeled set of overlapping actions, with witness.

    For safety, actions enable cumulative equivocation. For blocking, they
    disable keys. Do not equate these two real-world capabilities. Action costs
    are additive and must be comparable within a scenario; overlapping effects
    are unioned, not counted repeatedly. This is a local audit, not a proof of
    the truth/completeness of action coverage or costs.
    """
    require(type(p) is Shape and p.n<=MAX_SOLVER_KEYS,'solver size')
    require(goal in ('safety','blocking'),'goal');_time(seconds);actions=_actions(p,actions)
    def one(block_mode=None):
        m=_MILP(); act=[m.var(cost=a.cost) for a in actions]; u=[m.var() for _ in range(p.n)]
        cover=[[] for _ in u]
        for i,a in zip(act,actions):
            for k in a.keys: cover[k].append(i)
        for k,ids in enumerate(cover): m.row({u[k]:1,**{i:-1 for i in ids}},hi=0)
        counts=[{u[k]:1 for k in g} for g in p.groups]
        if goal=='safety': A,B=_add_quorums(m,p,counts)
        elif block_mode=='flat': m.row({i:1 for i in u},lo=p.n-p.flat+1)
        else:
            ys=[]
            for n,q,expr in zip(p.sizes,p.local,counts):
                y=m.var();ys.append(y);m.row({**expr,y:-(n-q+1)},lo=0)
            m.row({i:1 for i in ys},lo=len(p.sizes)-p.regional+1)
        def build(v):
            chosen=[a for a,i in zip(actions,act) if v[i]]
            bad=set(k for a in chosen for k in a.keys)
            w={'cost':sum(a.cost for a in chosen),'actions':[a.name for a in chosen],'affected_keys':sorted(bad)}
            if goal=='safety': w.update(_pair(p,bad,[v[i] for i in A],[v[i] for i in B]))
            else: require(not p.capacity(bad),'invalid blocking witness')
            return w
        return _result(m.solve(seconds),build)
    if goal=='safety': return one()
    choices=[one(mode) for mode,enabled in (('regional',p.regional),('flat',p.flat)) if enabled]
    known=[x for x in choices if x['witness'] is not None]
    if not known:
        return {'status':'model_infeasible' if all(x['status']=='model_infeasible' for x in choices) else 'unknown','minimum':None,'witness':None}
    best=min(known,key=lambda x:x['witness']['cost'])
    if any(x['status'] not in ('solver_optimal','model_infeasible') for x in choices):
        return {'status':'feasible_upper_bound','minimum':None,'witness':best['witness']}
    return best


def growth_gate(old,new,old_safety,new_safety,old_blocking,new_blocking,*,safety_floor,blocking_floor,seconds=10):
    """Advisory verifier-local growth gate, never a membership authorization.

    Callers independently authenticate both shapes and separate scenario costs.
    Compare only within the same goal and cost model. Stable named dependencies
    may not silently disappear or be repriced. Coverage is still an assumption.
    No automatic fallback or threshold lowering.
    """
    require(type(old) is Shape and type(new) is Shape and integer(safety_floor,1) and integer(blocking_floor,1),'gate arguments')
    results={};reasons=[]
    for goal,oa,na,floor in (('safety',old_safety,new_safety,safety_floor),('blocking',old_blocking,new_blocking,blocking_floor)):
        oa=_actions(old,oa);na=_actions(new,na)
        before={a.name:(a.kind,a.cost) for a in oa};after={a.name:(a.kind,a.cost) for a in na}
        require(all(after.get(k)==v for k,v in before.items()),'scenario action removed or repriced')
        a=minimum_attack(old,oa,goal,seconds);b=minimum_attack(new,na,goal,seconds)
        results[goal]={'old':a,'new':b}
        if a['status']!='solver_optimal' or b['status']!='solver_optimal': reasons.append(goal+': unproven modeled minimum')
        elif b['minimum']<max(floor,a['minimum']): reasons.append(goal+': budget regression or below floor')
    return {'meets_modeled_gate':not reasons,'reasons':reasons,'results':results,'admission_authorized':False}


def transition_gate(old,new,old_actions,new_actions,*,safety_floor,blocking_floor,seconds=10):
    """Convenience wrapper when both *hypothetical* capabilities have equal costs."""
    return growth_gate(old,new,old_actions,new_actions,old_actions,new_actions,
                       safety_floor=safety_floor,blocking_floor=blocking_floor,seconds=seconds)


def reward_exposure(start,rounds,seats,slot,detect_bps=10000,exclude_bps=10000):
    """Conditional nominal future emission forfeited by a rational seat owner.

    No price, fees, discount, uptime or historical slash. Caller supplies horizon
    and probabilities (basis points); probabilities are not network estimates.
    Exact rotation rounding, O(rounds) with bounded input. Theft may cost the
    victim rather than the attacker. Zero enforceable attacker loss is possible.
    """
    require(integer(start) and integer(rounds,0,1_000_000) and integer(seats,1,MAX_KEYS) and integer(slot,0,seats-1),'reward scenario')
    require(integer(detect_bps,0,10000) and integer(exclude_bps,0,10000),'probability scenario')
    total=0
    for e in range(start,start+rounds):
        a,r=divmod(money.reward(e),seats);total+=a+int((slot-e)%seats<r)
    return {'nominal_future_atoms':total,'expected_owner_loss_atoms_floor':total*detect_bps*exclude_bps//100_000_000,
            'guaranteed_attacker_loss_atoms':0,'fees_included':False,'price_assumed':False}


def certificate_budget(p):
    """Minimum certificate size in the existing individual ML-DSA JSON format.

    The arithmetic accepts large shapes; the native ARQ branch is bounded to
    240 keys, 31 regions, and 121 keys per region. Do not equate this size
    calculation with a benchmark or usable large-network wire protocol.
    """
    from . import pq, regional_quorum as arq
    from .codec import MAX_WIRE
    require(type(p) is Shape,'shape')
    region_min=sum(sorted(p.local)[:p.regional])
    votes=max(region_min,p.flat)
    per_vote=len(encode({'key':'0'*64,'sig':'0'*(2*pq.SIG_BYTES)}))
    size=2+votes*per_vote+max(0,votes-1)
    return {'minimum_votes':votes,'raw_signature_bytes':votes*pq.SIG_BYTES,'minimum_vote_array_json_bytes':size,
            'within_legacy_wire_limit':size<=MAX_WIRE,
            'within_native_roster_limits':p.n<=arq.MAX_KEYS and len(p.sizes)<=arq.MAX_REGIONS and max(p.sizes)<=arq.MAX_REGION_KEYS,
            'includes_transport_or_history':False}


def deterrence_margin(result, benefit, safety_factor=1):
    """Compare a complete *hypothetical* optimum with a same-unit benefit.

    This is not a forecast and cannot bound attackers with non-financial goals.
    The costs must describe the attacker, not someone whose keys were stolen.
    A model-infeasible result or a timeout is never a deterrence guarantee.
    """
    require(integer(benefit,0,10**12) and integer(safety_factor,1,1000),'benefit scenario')
    require(type(result) is dict and fields(result,'status minimum witness'),'attack result')
    target=benefit*safety_factor
    if result['status']!='solver_optimal' or not integer(result['minimum'],1):
        return {'model_cost_exceeds_target':False,'margin':None,'target':target,'economic_security_proven':False}
    return {'model_cost_exceeds_target':result['minimum']>target,'margin':result['minimum']-target,
            'target':target,'economic_security_proven':False}
