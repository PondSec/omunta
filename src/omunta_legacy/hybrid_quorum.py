"""V16 signed dual-floor experiment, isolated from ARQ and monetary consensus.

Require both a flat supermajority AND authenticated regional quorums. Never fall
back to ARQ on timeout. Callers must pin policies/states outside peer input.
Signing helper is a lab primitive, NOT a durable signer or network service.
"""
from dataclasses import dataclass
from . import pq, regional_quorum as arq
from .codec import H, encode, fields, integer, hexstr, require
from .resilience import Shape

DOMAIN='OMUNTA/research/ARQ-dual-floor/v1'


def flat_floor(p):
    n=len(p.index)
    return n-(n-1)//3


def shape(p):
    require(type(p) is arq.Policy,'regional policy')
    return Shape(tuple(len(r.keys) for r in p.regions),tuple(r.threshold for r in p.regions),p.threshold,flat_floor(p))


def policy_id(p):
    require(type(p) is arq.Policy,'regional policy')
    return H([DOMAIN,'policy',p.digest,flat_floor(p)])


@dataclass(frozen=True)
class State:
    chain: str
    object_id: str
    step: int
    head: str
    policy: arq.Policy
    def __post_init__(self):
        require(hexstr(self.chain,32) and hexstr(self.object_id,32) and hexstr(self.head,32) and integer(self.step) and type(self.policy) is arq.Policy,'state')


def initial_state(chain,object_id,pin,p):
    require(hexstr(pin,32),'independently authenticated pin required')
    return State(chain,object_id,0,H([DOMAIN,'initial',chain,object_id,pin,policy_id(p)]),p)


def proposal(s,payload,successor=None):
    require(type(s) is State and hexstr(payload,32),'proposal')
    if successor is None: return dict(kind='advance',payload=payload,successor=policy_id(s.policy))
    require(type(successor) is arq.Policy and successor.epoch==s.policy.epoch+1,'successor epoch')
    return dict(kind='rotate',payload=payload,successor=policy_id(successor))


def _message(s,pr,role,successor):
    require(type(s) is State and fields(pr,'kind payload successor') and pr==proposal(s,pr['payload'],successor),'proposal binding')
    require(role in ('commit','ready') and (role!='ready' or successor is not None),'role')
    return [DOMAIN,role,s.chain,s.object_id,s.step,s.head,policy_id(s.policy),pr]


def vote(secret,s,pr,role='commit',successor=None):
    m=_message(s,pr,role,successor);p=s.policy if role=='commit' else successor
    kid=arq.key_id(pq.public_key(secret));require(kid in p.index,'unauthorized signer')
    return {'key':kid,'sig':pq.sign(secret,m)}


def _check(p,m,v):
    require(fields(v,'key sig') and hexstr(v['key'],32) and v['key'] in p.index,'unauthorized vote')
    name,pk=p.index[v['key']]
    require(pq.verify(pk,m,v['sig']),'invalid vote signature')
    return name


def verify_certificate(s,pr,votes,role='commit',successor=None):
    m=_message(s,pr,role,successor);p=s.policy if role=='commit' else successor
    require(type(votes) is list and flat_floor(p)<=len(votes)<=len(p.index),'insufficient or excessive flat quorum')
    seen=set();counts={r.name:0 for r in p.regions}
    for v in votes:
        name=_check(p,m,v); require(v['key'] not in seen,'duplicate vote');seen.add(v['key']);counts[name]+=1
    live=[r.name for r in p.regions if counts[r.name]>=r.threshold]
    require(len(live)>=p.threshold,'insufficient regional quorums');encode(votes)
    return tuple(live)


def verify_transition(s,pr,old_votes,successor=None,ready_votes=None):
    verify_certificate(s,pr,old_votes,'commit',successor)
    if successor is None: require(ready_votes is None,'unexpected ready')
    else: verify_certificate(s,pr,ready_votes,'ready',successor)
    return State(s.chain,s.object_id,s.step+1,H(_message(s,pr,'commit',successor)),successor or s.policy)


def equivocation(s,first,first_vote,second,second_vote,first_successor=None,second_successor=None):
    """Evidence for conflicting COMMIT votes under same pinned parent.

    Never treats missing votes or different consensus views as fraud. No
    automatic removal, slashing, or threshold change. Evidence ID is independent
    of ML-DSA randomized signature encodings and proposal ordering.
    """
    a=_message(s,first,'commit',first_successor); b=_message(s,second,'commit',second_successor)
    _check(s.policy,a,first_vote);_check(s.policy,b,second_vote)
    require(first_vote['key']==second_vote['key'] and a!=b,'not equivocation')
    return H([DOMAIN,'equivocation',first_vote['key'],*sorted((H(a),H(b)))])
