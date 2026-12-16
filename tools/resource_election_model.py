#!/usr/bin/env python3
"""Reproducible, isolated resource-election experiments, not network/PoSpace tests."""
import argparse, json, random, time
from dataclasses import replace
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from omunta_legacy import pq, storage_counterexample as storage
from omunta_legacy.codec import Reject
from omunta_legacy.resource_election import (Ticket,Inventory,Election,owner_commitment,sign_claim,verify_claims,quorum,failure_probability,union_bound)

CHAIN='11'*32
SEED='22'*32

def ident(i): return i.to_bytes(32,'big').hex()

def sample_failures(rng,n,bad,seats,trials):
    f,_=quorum(seats)
    failures=sum(sum(i<bad for i in rng.sample(range(n),seats))>f for _ in range(trials))
    return {'resources':n,'adversarial_resources':bad,'seats':seats,'draws':trials,'violations_of_fault_budget':failures,'observed_rate':failures/trials,'exact_probability':float(failure_probability(n,bad,seats))}

def run():
    start=time.monotonic(); rng=random.Random(140420)
    # Independent exhaustive enumeration of all small committees, across every attack count.
    checked=0
    for n in range(4,13):
        for seats in range(4,n+1,3):
            f,_=quorum(seats); draws=list(combinations(range(n),seats))
            for b in range(n+1):
                failures=sum(sum(i<b for i in c)>f for c in draws)
                assert Fraction(failures,len(draws))==failure_probability(n,b,seats)
                checked+=len(draws)
    population=10000
    risk=[]
    for bad in (500,1000,1500,2000,2500,3000,3500,5000,9000):
        for n in (31,61,100,301,601):
            p=failure_probability(population,bad,n)
            risk.append({'total_resources':population,'bad_resources':bad,'seats':n,'quorum':quorum(n)[1],'failure_probability':float(p),'union_bound_10000_elections':float(union_bound(p,10000))})
    samples=[sample_failures(rng,10000,bad,31,30000) for bad in (1000,2000,3000,5000,9000)]
    # Population fixed, compare single seed with an attacker able to choose among 64 iid draws.
    n,bad,seats,trials,g=10000,2000,31,3000,64
    f,_=quorum(seats); first=chosen=0
    for _ in range(trials):
        vals=[sum(i<bad for i in rng.sample(range(n),seats)) for _ in range(g)]
        first+=vals[0]>f; chosen+=max(vals)>f
    p=float(failure_probability(n,bad,seats))
    grinding={'epochs':trials,'draws_per_epoch':g,'first_seed_violations':first,'best_of_64_violations':chosen,'single_seed_probability':p,'independent_choices_probability':1-(1-p)**g}
    # Real native PQ aliases: keys and signatures valid, but they do not own any additional resource IDs.
    p,s=pq.keypair(); i=Inventory.canonical(CHAIN,1,[Ticket(ident(j),owner_commitment(p)) for j in range(31)])
    e=Election(CHAIN,1,i.digest(),SEED,31); cs=[sign_claim(e,t.ticket_id,p,s) for t in e.select(i)]
    assert len(verify_claims(e,i,cs))==31
    rejected=0
    for _ in range(1500):
        alias,secret=pq.keypair(); c=sign_claim(e,cs[0]['ticket'],alias,secret)
        assert pq.verify(alias,e.message(c['ticket'],alias),c['signature'])
        try: verify_claims(e,i,[c,*cs[1:]])
        except Reject: rejected+=1
        else: raise AssertionError('alias accepted')
    # Same IDs and seed, changing only labels/owners cannot alter elected IDs.
    alias_invariance=[]
    for n,seats in ((100,31),(1500,31),(10000,301)):
        a=Inventory.canonical(CHAIN,1,[Ticket(ident(j),ident(0)) for j in range(n)])
        b=Inventory.canonical(CHAIN,1,[Ticket(ident(j),ident(j)) for j in range(n)])
        x=Election(CHAIN,1,a.digest(),SEED,seats); y=replace(x,inventory_pin=b.digest())
        assert [t.ticket_id for t in x.select(a)]==[t.ticket_id for t in y.select(b)]
        alias_invariance.append({'units':n,'identities_before':1,'identities_after':n,'seats':seats,'selected_ids_unchanged':True})
    # Targeted withholding: legitimate local pins do not certify completeness.
    a=Inventory.canonical(CHAIN,1,[Ticket(ident(j),ident(int(j>=200))) for j in range(1000)])
    b=replace(a,tickets=a.tickets[:200]+a.tickets[900:]); e=Election(CHAIN,1,a.digest(),SEED,31)
    before=sum(int(t.ticket_id,16)<200 for t in e.select(a))
    after=sum(int(t.ticket_id,16)<200 for t in replace(e,inventory_pin=b.digest()).select(b))
    try: e.select(b)
    except Reject: pin_detected=True
    else: pin_detected=False
    assert pin_detected and after>before
    withholding={'original_units':1000,'units_after_withholding':300,'bad_units':200,'bad_seats_before':before,'bad_seats_after':after,'same_pin_rejects_tamper':pin_detected,'separate_pins_can_disagree':True}
    # 4 MiB simulated plot, exact same verified openings after removing payload.
    size=1024; rows=storage.tree(size,lambda j:storage.block(SEED,j)); root=rows[-1][0]
    indices=storage.challenges(CHAIN,root,size,128)
    blocks=[storage.block(SEED,j) for j in range(size)]
    honest=[storage.open_block(rows,j,blocks.__getitem__) for j in indices]; del blocks
    recomputed=[storage.open_block(rows,j,lambda k:storage.block(SEED,k)) for j in indices]
    assert honest==recomputed and all(storage.verify(root,size,j,o) for j,o in zip(indices,recomputed))
    merkle={'nominal_payload_bytes':size*storage.BLOCK_SIZE,'tree_hash_bytes':sum(len(r)*32 for r in rows),'seed_bytes':32,'retained_payload_bytes':0,'valid_identical_openings':len(indices),'counterexample':True,'note':'Excludes interpreter object overhead; seed is public; no physical allocation claim.'}
    return {'model':'v14 research; ideal authenticated equal-resource tickets; no PoSpace verifier or live election','rng_seed':140420,'exhaustive_small_draw_cases':checked,'exact_risk_table':risk,'monte_carlo':samples,'beacon_grinding':grinding,'alias_split':alias_invariance,'native_pq_aliases':{'generated_and_signed':1500,'rejected':rejected,'same_owner_all_31_claims_accepted':True},'inventory_withholding':withholding,'merkle_recomputation_counterexample':merkle,'elapsed_seconds':round(time.monotonic()-start,3)}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--output',type=Path); args=ap.parse_args()
    text=json.dumps(run(),indent=2,sort_keys=True)
    if args.output: args.output.write_text(text+'\n')
    print(text)
