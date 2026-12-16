#!/usr/bin/env python3
"""Finite combinatorial and signed-identity checks, not a proof of the whole protocol."""
import argparse, itertools, json, random, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from omunta_legacy.codec import H, msg, pub, sign, verify, Ed25519PrivateKey
from omunta_legacy.ledger import signatures_ok, seal_msg
from omunta_legacy.policy import cap, reward, INITIAL, HALVING, ROUND_SECONDS
from omunta_legacy.graph import N,Q,F

def subsets(n,k): return [frozenset(x) for x in itertools.combinations(range(n),k)]
def run():
    quorums=subsets(N,Q); faults=[x for k in range(F+1) for x in subsets(N,k)]
    intersect=history=partitions=0
    for bad in faults:
        for a,b in itertools.product(quorums,repeat=2):
            assert (a&b)-bad; intersect+=1
        for a in quorums:
            erased=a-bad; remaining=set(range(N))-erased
            assert len(remaining)<Q; history+=1
        honest=set(range(N))-bad
        for k in range(len(honest)+1):
            for left in itertools.combinations(sorted(honest),k):
                left=set(left); right=honest-left
                assert not (len(left|bad)>=Q and len(right|bad)>=Q); partitions+=1
    # Counterexamples, not successful attacks on a real deployed network.
    a,b={0,1,2,3,4},{0,1,2,5,6}; bad={0,1,2}
    assert (a&b)<=bad
    a4,b4={0,1,2,3},{0,1,4,5}; assert (a4&b4)<={0,1}
    # 100 genuinely distinct keypairs: five honest witnesses, two malicious witnesses,
    # five honest relays, 88 malicious relays. Untrusted relay claims are not votes.
    keys=[Ed25519PrivateKey.generate() for _ in range(100)]; roster=[pub(k) for k in keys[:7]]
    chain=H('research genesis'); obj=H('coin'); m=seal_msg(chain,obj,H('payment A')); alt=seal_msg(chain,obj,H('payment B'))
    good={str(i):sign(keys[i],m) for i in range(5)}; assert signatures_ok(good,roster,m)
    outsider_attempts=0
    for k in keys[12:]:
        for j in range(7):
            s=sign(k,alt); assert not verify(roster[j],alt,s); outsider_attempts+=1
    bad_sigs={str(i):sign(keys[i],alt) for i in [5,6]}; assert not signatures_ok(bad_sigs,roster,alt)
    # When all three intersection positions equivocate, two contradictory five-of-seven
    # certificates can be valid. This intentionally exceeds the security assumption.
    x={str(i):sign(keys[i],m) for i in [0,1,2,3,4]}; y={str(i):sign(keys[i],alt) for i in [0,1,2,5,6]}
    assert signatures_ok(x,roster,m) and signatures_ok(y,roster,alt)
    # Historical model: three honest keys erased; even all four other key copies cannot
    # create a new certificate. Retaining one honest key copy is enough to break the bound.
    survivors={str(i):sign(keys[i],alt) for i in [3,4,5,6]}; assert not signatures_ok(survivors,roster,alt)
    survivors['2']=sign(keys[2],alt); assert signatures_ok(survivors,roster,alt)
    # Monte Carlo illustrates why global random rotation does not solve membership.
    rng=random.Random(826); trials=100000; safe=0
    for _ in range(trials): safe+=sum(i>=10 for i in rng.sample(range(100),7))<=2
    return {'scope':'finite set model and actual Ed25519 signature checks; not network processes or formal verification of implementation','quorum_intersection_checks':intersect,'historical_erasure_checks':history,'honest_partition_checks':partitions,'logical_identities':100,'adversarial_identities':90,'malicious_witness_slots':2,'honest_witness_slots':5,'invalid_outsider_signature_checks':outsider_attempts,'global_random_rotation_trials':trials,'global_random_rotation_safe_samples':safe,'reproduced_counterexamples':['three compromised witness slots allow conflicting 5/7 certificates','4/7 timeout fallback allows conflicting certificates with two compromised slots','retaining one honest historical seal-key copy can permit an alternative historical seal quorum'],'policy':{'initial_atoms':INITIAL,'halving_rounds':HALVING,'round_seconds':ROUND_SECONDS,'cap_atoms':cap(),'positive_rounds':HALVING*INITIAL.bit_length()}}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); r=run(); s=json.dumps(r,indent=2)+'\n'
    if a.output: a.output.write_text(s)
    print(s,end='')
