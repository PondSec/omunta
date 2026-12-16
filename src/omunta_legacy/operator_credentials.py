"""Experimental external eligibility, NOT a consensus or proof of personhood.
Issuer trust is independent of Guardian seats by configuration, not by proof.
A canonical operator tag and external uniqueness verification are assumptions.
"""
from .codec import require, fields, integer, hexstr, encode
from . import pq

DOMAIN = 'OMUNTA/research/external-eligibility/v1'

def message(chain, epoch, tag, key):
    require(hexstr(chain, 32) and integer(epoch) and hexstr(tag, 32)
            and pq.valid_public(key), 'invalid eligibility statement')
    return [DOMAIN, chain, epoch, tag, key]

def candidate(chain, epoch, tag, secret):
    key = pq.public_key(secret)
    m = message(chain, epoch, tag, key)
    return {'tag': tag, 'key': key, 'possession': pq.sign(secret, ['candidate', m])}

def endorse(chain, epoch, claim, issuer_secret):
    # Caller MUST establish unique external identity and authorization separately.
    m = message(chain, epoch, claim['tag'], claim['key'])
    require(pq.verify(claim['key'], ['candidate', m], claim['possession']), 'candidate proof')
    return {'issuer': pq.public_key(issuer_secret), 'sig': pq.sign(issuer_secret, ['issuer', m])}

def verify(chain, epoch, claim, issuers, threshold):
    require(type(issuers) is list and 1 <= len(issuers) <= 61 and all(pq.valid_public(k) for k in issuers)
            and len(set(issuers)) == len(issuers) and integer(threshold, 1, len(issuers)), 'issuer policy')
    require(fields(claim, 'tag key possession endorsements'), 'claim fields')
    m = message(chain, epoch, claim['tag'], claim['key'])
    require(pq.verify(claim['key'], ['candidate', m], claim['possession']), 'candidate proof')
    votes = claim['endorsements']
    require(type(votes) is list and threshold <= len(votes) <= len(issuers), 'issuer quorum')
    seen = set()
    for v in votes:
        require(fields(v, 'issuer sig') and pq.valid_public(v['issuer']) and v['issuer'] in issuers
                and v['issuer'] not in seen, 'unauthorized or duplicate issuer')
        require(pq.verify(v['issuer'], ['issuer', m], v['sig']), 'issuer signature')
        seen.add(v['issuer'])
    return claim['tag'], claim['key']

def verify_snapshot(chain, epoch, claims, issuers, threshold):
    """Reject duplicate tags/keys, not choose which conflicting claim wins.
    Snapshot completeness, publication and agreement are NOT established here.
    """
    require(type(claims) is list and len(claims) <= 8192, 'snapshot bound')
    tags, keys = set(), set()
    for claim in claims:
        t, k = verify(chain, epoch, claim, issuers, threshold)
        require(t not in tags and k not in keys, 'duplicate operator tag or key')
        tags.add(t); keys.add(k)
    return sorted(zip((c['tag'] for c in claims), (c['key'] for c in claims)))
