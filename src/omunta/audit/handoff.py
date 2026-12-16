"""Non-activating freeze report verifier for a bounded isolated handoff study.

A signed report only commits to the signer's statement. It does not show
that a signer really stopped or that a historical database is complete.
"""
from ..core import pq
from ..core.codec import H, fields, integer, hexstr, require

DOMAIN = 'OMUNTA/v0.21/freeze-study'


def boundary(chain, head, old, new, state, coin_root, evidence_root):
    require(new.version == old.version + 1 and all(hexstr(x,32) for x in
            (chain,head,state,coin_root,evidence_root)), 'invalid boundary')
    return H([DOMAIN, chain,head,old.digest,new.digest,state,coin_root,evidence_root])


def report(cut, seat, journal, seed):
    body = dict(cut=cut,seat=seat,journal=journal)
    return dict(body, sig=pq.sign(seed,[DOMAIN,'frozen',body]))


def combine(cut, cfg, reports):
    require(type(reports) is list and len(reports)<=cfg.geometry.n, 'report count')
    seen = set()
    constraints = {}
    for entry in reports:
        require(fields(entry,'cut seat journal sig') and entry['cut']==cut, 'wrong boundary')
        seat = entry['seat']
        require(seat in cfg.eligible and seat not in seen,'duplicate or ineligible')
        seen.add(seat)
        rows = entry['journal']
        require(type(rows) is list and len(rows)<=256, 'bounded journal study')
        body = {k:v for k,v in entry.items() if k!='sig'}
        require(pq.verify(cfg.key_of[seat],[DOMAIN,'frozen',body],entry['sig']), 'report signature')
        for row in rows:
            require(fields(row,'coin step phase value') and hexstr(row['coin'],32) and integer(row['step'])
                    and row['phase'] in ('lock','commit') and hexstr(row['value'],32), 'row')
            key = row['coin'],row['step']
            require(constraints.setdefault(key,row['value'])==row['value'], 'conflicting reports')
    require(cfg.geometry.satisfied(seen), 'freeze quorum')
    restrictions = [[*key,value] for key,value in sorted(constraints.items())]
    return dict(cut=cut,restrictions=restrictions,root=H([DOMAIN,cut,restrictions]),activation=False)
