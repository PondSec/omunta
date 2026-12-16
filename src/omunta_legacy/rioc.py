"""RIOC research-only: relative, conserved support, NOT operator uniqueness.

A verifier selects roots and a pinned snapshot. No issuer or Guardian is privileged
by this verifier. A complete roster consumes disjoint unit routes simultaneously.
Do not use as admission, finality, or reward authorization.
"""
from dataclasses import dataclass
from collections import Counter, deque
from .codec import H, require, fields, integer, hexstr
from . import pq

DOMAIN = 'OMUNTA/research/RIOC/v1'
MAX_NODES, MAX_EDGES, MAX_ROOTS, MAX_K = 4096, 8192, 1024, 8


def context(chain, epoch, checkpoint):
    require(hexstr(chain, 32) and integer(epoch) and hexstr(checkpoint, 32), 'RIOC context')
    return (chain, epoch, checkpoint)


def node_id(public):
    require(pq.valid_public(public), 'RIOC public key')
    return H([DOMAIN, 'identity', public])


def _message(ctx, role, *items):
    require(type(ctx) is tuple and len(ctx) == 3, 'RIOC context type')
    context(*ctx)
    return [DOMAIN, role, *ctx, *items]


def edge(ctx, secret, target):
    src = node_id(pq.public_key(secret))
    require(hexstr(target, 32) and src != target, 'RIOC edge target')
    return {'src': src, 'dst': target, 'sig': pq.sign(secret, _message(ctx, 'edge', src, target))}


def candidate(ctx, secret):
    i = node_id(pq.public_key(secret))
    return {'id': i, 'sig': pq.sign(secret, _message(ctx, 'candidate', i))}


def _snapshot_id(ctx, nodes, edges, candidates):
    # The commitment excludes randomized signatures but binds all verified statements.
    # The bounded digest input is smaller than the legacy 2 MiB single-message limit.
    return H(_message(ctx, 'snapshot', sorted(nodes), [list(e) for e in sorted(edges)], sorted(candidates)))


@dataclass(frozen=True)
class Snapshot:
    ctx: tuple
    nodes: frozenset
    edges: frozenset
    candidates: frozenset
    digest: str


def verify_snapshot(ctx, bundle, *, expected=None):
    """Authenticates all statements. An optional digest pins a local view, not truth.
    Never infers that different keys mean different operators or that the view is complete.
    """
    _message(ctx, 'snapshot-context')
    require(expected is None or hexstr(expected, 32), 'RIOC expected snapshot')
    require(fields(bundle, 'nodes edges candidates'), 'RIOC snapshot fields')
    nodes, edges, claims = bundle['nodes'], bundle['edges'], bundle['candidates']
    require(type(nodes) is dict and 1 <= len(nodes) <= MAX_NODES, 'RIOC node limit')
    require(type(edges) is list and len(edges) <= MAX_EDGES, 'RIOC edge limit')
    require(type(claims) is list and len(claims) <= MAX_NODES, 'RIOC candidate limit')
    for i, pk in nodes.items():
        require(hexstr(i, 32) and node_id(pk) == i, 'RIOC identity binding')
    es, cs = set(), set()
    for e in edges:
        require(fields(e, 'src dst sig') and hexstr(e['src'], 32) and hexstr(e['dst'], 32), 'RIOC edge fields')
        s, t = e['src'], e['dst']
        require(s in nodes and t in nodes and s != t and (s,t) not in es, 'RIOC unknown/self/duplicate edge')
        require(pq.verify(nodes[s], _message(ctx, 'edge', s, t), e['sig']), 'RIOC edge signature')
        es.add((s,t))
    for c in claims:
        require(fields(c, 'id sig') and hexstr(c['id'],32), 'RIOC candidate fields')
        i = c['id']
        require(i in nodes and i not in cs, 'RIOC unknown/duplicate candidate')
        require(pq.verify(nodes[i], _message(ctx,'candidate',i),c['sig']), 'RIOC possession')
        cs.add(i)
    d = _snapshot_id(ctx, nodes, es, cs)
    require(expected is None or d == expected, 'RIOC snapshot pin mismatch')
    return Snapshot(ctx, frozenset(nodes), frozenset(es), frozenset(cs), d)


@dataclass(frozen=True)
class Policy:
    roots: tuple
    seats: int
    k: int
    bad_roots: int
    attack_edges: int
    snapshot: str

    @property
    def digest(self):
        return H([DOMAIN, 'local-policy', list(self.roots), self.seats, self.k,
                  self.bad_roots, self.attack_edges, self.snapshot])


def policy(snapshot, roots, seats, k, *, bad_roots, attack_edges):
    """Explicit verifier-supplied assumptions. No estimates derived from signatures."""
    require(type(roots) in (list, tuple) and 1 <= len(roots) <= MAX_ROOTS, 'RIOC roots')
    require(all(hexstr(r,32) and r in snapshot.nodes and r not in snapshot.candidates for r in roots)
            and len(set(roots)) == len(roots), 'RIOC roots must be distinct non-candidates')
    require(integer(seats,4,61) and (seats-1)%3==0 and integer(k,1,MAX_K), 'RIOC roster policy')
    require(integer(bad_roots,0,len(roots)) and integer(attack_edges,0,MAX_EDGES), 'RIOC explicit fault assumption')
    require(len(roots) >= seats*k, 'RIOC insufficient root capacity')
    return Policy(tuple(sorted(roots)), seats, k, bad_roots, attack_edges, snapshot.digest)


def _validate(snapshot,p,roster):
    require(isinstance(p,Policy) and p.snapshot == snapshot.digest, 'RIOC policy snapshot mismatch')
    require(policy(snapshot,p.roots,p.seats,p.k,bad_roots=p.bad_roots,attack_edges=p.attack_edges)==p, 'RIOC noncanonical policy')
    require(type(roster) in (tuple,list) and len(roster)==p.seats and
            all(hexstr(x,32) and x in snapshot.candidates for x in roster) and len(set(roster))==len(roster), 'RIOC roster')
    return tuple(sorted(roster))


def build(snapshot,p,roster):
    """Find a simultaneous path allocation for a FIXED roster (not an election).
    Uses unit vertex capacities for roots/intermediates and k at each candidate.
    Failure means this exact snapshot cannot support this roster under this policy.
    """
    import networkx as nx
    roster = _validate(snapshot,p,roster)
    roots, selected = set(p.roots), set(roster)
    allowed = snapshot.nodes - (snapshot.candidates - selected)
    g = nx.DiGraph()
    S,T = ('source',),('sink',)
    g.add_nodes_from((S,T))
    for i in sorted(allowed):
        g.add_edge((i,0),(i,1),capacity=p.k if i in selected else 1)
    for r in p.roots: g.add_edge(S,(r,0),capacity=1)
    for r in roster: g.add_edge((r,1),T,capacity=p.k)
    for a,b in sorted(snapshot.edges):
        if a in allowed and b in allowed and a not in selected and b not in roots:
            g.add_edge((a,1),(b,0),capacity=1)
    amount, flow = nx.maximum_flow(g,S,T,flow_func=nx.algorithms.flow.shortest_augmenting_path)
    require(amount == p.seats*p.k, 'RIOC insufficient simultaneous support')
    # Decompose integral flow, ignoring possible circulations. Consume each route.
    routes=[]
    for _ in range(amount):
        todo=deque([S]); prev={S:None}
        while todo and T not in prev:
            a=todo.popleft()
            for b,n in flow[a].items():
                if n>0 and b not in prev:
                    prev[b]=a; todo.append(b)
        require(T in prev, 'RIOC flow decomposition')
        path=[]; b=T
        while prev[b] is not None:
            a=prev[b]; flow[a][b]-=1
            if len(b)==2 and b[1]==0: path.append(b[0])
            b=a
        routes.append(list(reversed(path)))
    cert={'policy':p.digest,'roster':list(roster),'routes':sorted(routes)}
    verify(snapshot,p,roster,cert)
    return cert


def verify(snapshot,p,roster,cert):
    """Verify a relative capacity certificate without an optimization solver.
    A positive result is conditional on the supplied policy, not objective eligibility.
    """
    roster=_validate(snapshot,p,roster)
    require(fields(cert,'policy roster routes') and cert['policy']==p.digest and cert['roster']==list(roster), 'RIOC certificate binding')
    routes=cert['routes']
    require(type(routes) is list and len(routes)==p.seats*p.k, 'RIOC route count')
    used,counts=set(),Counter()
    roots=set(p.roots); selected=set(roster)
    for path in routes:
        require(type(path) is list and 2 <= len(path) <= len(snapshot.nodes) and all(hexstr(i,32) and i in snapshot.nodes for i in path), 'RIOC path')
        require(len(set(path))==len(path) and path[0] in roots and path[-1] in selected, 'RIOC path endpoints/cycle')
        require(not (set(path[1:-1]) & (roots | snapshot.candidates)), 'RIOC invalid transit identity')
        require(not (used & set(path[:-1])), 'RIOC capacity reuse')
        require(all(e in snapshot.edges for e in zip(path,path[1:])), 'RIOC missing directed attestation')
        used.update(path[:-1]); counts[path[-1]]+=1
    require(counts==Counter({i:p.k for i in roster}), 'RIOC incomplete seat support')
    f=(p.seats-1)//3; q=2*f+1
    # Conditional theorem: every malicious terminal consumes k distinct roots or
    # honest-to-malicious ingress edges across the simultaneous allocation.
    b=min(p.seats,(p.bad_roots+p.attack_edges)//p.k)
    return {'snapshot':snapshot.digest,'policy':p.digest,'roster_size':p.seats,
            'routes':len(routes),'quorum':q,'fault_budget':f,
            'assumed_max_byzantine':b,'conditional_quorum_safety':b<2*q-p.seats,
            'conditional_quorum_capacity':b<=p.seats-q,
            'objective_independence_proven':False,'admission_authorized':False}


def actual_cut(snapshot,p,roster,bad,cert):
    """Offline audit with an explicitly supplied ground-truth/hypothetical bad region.
    Never infers that a key is bad or that the supplied region covers all attackers.
    """
    verify(snapshot,p,roster,cert)
    require(type(bad) in (set,frozenset) and bad <= snapshot.nodes, 'RIOC bad region')
    b=len(set(p.roots)&bad)
    g=sum(a not in bad and t in bad for a,t in snapshot.edges)
    count=len(set(roster)&bad)
    bound=min(p.seats,(b+g)//p.k)
    assert count<=bound, 'cut theorem violated'
    return {'bad_roots':b,'attack_edges':g,'malicious_seats':count,'cut_bound':bound,
            'assumptions_hold':b<=p.bad_roots and g<=p.attack_edges}


def compare_views(a,pa,ra,ca,b,pb,rb,cb):
    """Conditional quorum overlap between two independent local views of ONE object.

    Assumes honest common signers durably refuse conflicting votes across both
    policies. It is not a handoff, a historical-key guarantee, or agreement on
    either graph. Both declared fault assumptions must actually hold.
    """
    require(a.ctx == b.ctx, 'RIOC views must share chain/epoch/checkpoint')
    va=verify(a,pa,ra,ca); vb=verify(b,pb,rb,cb)
    ra,rb=set(ra),set(rb)
    overlap=max(0,va['quorum']+vb['quorum']-len(ra|rb))
    bad=min(va['assumed_max_byzantine'],vb['assumed_max_byzantine'],len(ra&rb))
    return {'same_snapshot':a.digest==b.digest,'same_roster':ra==rb,
            'minimum_quorum_intersection':overlap,'assumed_max_bad_in_intersection':bad,
            'conditional_cross_view_safety':overlap>bad,
            'global_agreement_proven':False,'admission_authorized':False}


def minimum_target_cut(snapshot,p,roster,cert,targets):
    """Exact smallest (compromised root keys + ingress attestations) budget for
    ANY hypothetical region containing the supplied target seats. No knowledge
    of the true malicious region is needed for this structural sensitivity audit.
    This metric is NOT a cost in money or a count of physical operators.
    """
    import networkx as nx
    verify(snapshot,p,roster,cert)
    require(type(targets) in (tuple,list) and 1<=len(targets)<=p.seats and
            all(hexstr(x,32) and x in roster for x in targets) and
            len(set(targets))==len(targets), 'RIOC cut targets')
    g=nx.DiGraph(); S,T=('source',),('sink',)
    g.add_nodes_from(sorted(snapshot.nodes)); g.add_nodes_from((S,T))
    for a,b in sorted(snapshot.edges): g.add_edge(a,b,capacity=1)
    for r in p.roots: g.add_edge(S,r,capacity=1)
    infinity=len(p.roots)+len(snapshot.edges)+1
    for t in targets: g.add_edge(t,T,capacity=infinity)
    value,(_,sink_side)=nx.minimum_cut(g,S,T,flow_func=nx.algorithms.flow.shortest_augmenting_path)
    region=set(sink_side)-{T}
    audit=actual_cut(snapshot,p,roster,region,cert)
    require(set(targets)<=region and value==audit['bad_roots']+audit['attack_edges'] and
            value>=len(targets)*p.k,'RIOC target cut inconsistency')
    return {'targets':sorted(targets),'minimum_structural_budget':value,
            'route_certificate_lower_bound':len(targets)*p.k,
            'example_region':sorted(region),'region_bad_roots':audit['bad_roots'],
            'region_attack_edges':audit['attack_edges'],'objective_independence_proven':False}
