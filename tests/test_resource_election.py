from dataclasses import replace
from fractions import Fraction
from itertools import combinations
import hashlib
import pytest
from omunta_legacy import pq
from omunta_legacy.codec import Reject
from omunta_legacy.resource_election import (Ticket,Inventory,Election,owner_commitment,sign_claim,verify_claims,quorum,failure_probability,union_bound)
from omunta_legacy import storage_counterexample as storage

CHAIN='11'*32
SEED='22'*32

def ident(i): return i.to_bytes(32,'big').hex()
def inv(n=20,owners=1,epoch=5):
    return Inventory.canonical(CHAIN,epoch,[Ticket(ident(i),ident(i%owners)) for i in range(n)])
def election(i,seats=4,seed=SEED): return Election(i.chain,i.epoch,i.digest(),seed,seats)

@pytest.mark.parametrize('n', [4,7,31,61,100,301,601])
def test_quorum(n):
    f,q=quorum(n); assert 2*q-n==f+1 and n-f==q

@pytest.mark.parametrize('n', [0,1,3,5,30,602,True])
def test_invalid_quorum(n):
    with pytest.raises(Reject): quorum(n)

@pytest.mark.parametrize('n,seats', [(20,4),(1500,31),(2000,61)])
def test_alias_split_invariance(n,seats):
    a,b=inv(n,1),inv(n,n)
    # Separate hypothetical inventories are pinned independently. Ticket IDs and seed fixed.
    assert [t.ticket_id for t in election(a,seats).select(a)]==[t.ticket_id for t in election(b,seats).select(b)]
    assert a.digest()!=b.digest()

def test_duplicate_ticket_rejected_even_different_owner():
    with pytest.raises(Reject): Inventory.canonical(CHAIN,0,[Ticket(ident(1),ident(2)),Ticket(ident(1),ident(3))])

def test_reordering_canonical():
    a=inv(); b=Inventory.canonical(CHAIN,5,reversed(a.tickets)); assert a.digest()==b.digest(); assert a==b

def test_noncanonical_rejected():
    with pytest.raises(Reject): Inventory(CHAIN,5,tuple(reversed(inv().tickets)))

@pytest.mark.parametrize('change',['chain','epoch','remove','owner','add'])
def test_inventory_pin_mismatch(change):
    a=inv(); e=election(a)
    if change=='chain': b=replace(a,chain='33'*32)
    elif change=='epoch': b=replace(a,epoch=6)
    elif change=='remove': b=replace(a,tickets=a.tickets[:-1])
    elif change=='owner': b=replace(a,tickets=(replace(a.tickets[0],owner_hash=ident(999)),)+a.tickets[1:])
    else: b=replace(a,tickets=a.tickets+(Ticket(ident(999),ident(0)),))
    with pytest.raises(Reject): e.select(b)

def test_insufficient_resource():
    a=inv(3)
    with pytest.raises(Reject): election(a).select(a)

@pytest.mark.parametrize('bad',range(9))
def test_exact_probability_independent_exhaustion(bad):
    all_draws=list(combinations(range(8),4))
    count=sum(sum(i<bad for i in draw)>=2 for draw in all_draws)
    assert failure_probability(8,bad,4)==Fraction(count,len(all_draws))

def test_union_bound():
    assert union_bound(Fraction(1,100),10,2)==Fraction(1,5)
    assert union_bound(Fraction(1,100),100,2)==1

def test_hidden_inventory_and_beacon_are_not_solved():
    a=inv(100); b=replace(a,tickets=a.tickets[:50])
    # Both local pins work if supplied by different observers; proof of completeness is missing.
    assert election(a,31).select(a)!=election(b,31).select(b)
    assert election(a,31).select(a)!=election(a,31,seed='ff'*32).select(a)

@pytest.fixture(scope='module')
def real_claims():
    keys=[pq.keypair() for _ in range(8)]
    a=Inventory.canonical(CHAIN,5,[Ticket(ident(i),owner_commitment(k[0])) for i,k in enumerate(keys)])
    e=election(a); winners=e.select(a)
    claims=[sign_claim(e,t.ticket_id,*keys[int(t.ticket_id,16)]) for t in winners]
    return a,e,claims,keys

def test_native_pq_claims(real_claims):
    a,e,claims,_=real_claims
    assert len(verify_claims(e,a,claims))==4
    assert verify_claims(e,a,list(reversed(claims)))==verify_claims(e,a,claims)

@pytest.mark.parametrize('mutation',['duplicate','missing','wrong-key','bad-sig','extra','unselected','wrong-seed','wrong-epoch','wrong-chain','wrong-size'])
def test_reject_claim_attacks(real_claims,mutation):
    a,e,claims,keys=real_claims; cs=[dict(c) for c in claims]
    if mutation=='duplicate': cs[-1]=cs[0]
    elif mutation=='missing': cs.pop()
    elif mutation=='wrong-key': cs[0]['public']=keys[(int(cs[0]['ticket'],16)+1)%8][0]
    elif mutation=='bad-sig': cs[0]['signature']='00'*pq.SIG_BYTES
    elif mutation=='extra': cs[0]['nonce']=1
    elif mutation=='unselected': cs[0]['ticket']=ident(900)
    elif mutation=='wrong-seed': e=replace(e,seed='aa'*32)
    elif mutation=='wrong-epoch': a=replace(a,epoch=6); e=election(a)
    elif mutation=='wrong-chain': a=replace(a,chain='ab'*32); e=election(a)
    elif mutation=='wrong-size': e=election(a,7)
    with pytest.raises(Reject): verify_claims(e,a,cs)

def test_single_owner_can_win_all_tickets_by_resource_control():
    p,s=pq.keypair(); a=Inventory.canonical(CHAIN,1,[Ticket(ident(i),owner_commitment(p)) for i in range(7)])
    e=election(a,7); cs=[sign_claim(e,t.ticket_id,p,s) for t in e.select(a)]
    assert len(verify_claims(e,a,cs))==7  # intended counterexample to personhood

def test_real_aliases_have_no_unbound_ticket(real_claims):
    a,e,cs,_=real_claims
    for _ in range(16):
        p,s=pq.keypair(); fake=sign_claim(e,cs[0]['ticket'],p,s)
        with pytest.raises(Reject): verify_claims(e,a,[fake,*cs[1:]])

@pytest.fixture(scope='module')
def merkle():
    size=128; blocks=[storage.block(SEED,i) for i in range(size)]
    rows=storage.tree(size,blocks.__getitem__)
    root=rows[-1][0]; indices=storage.challenges(CHAIN,root,size,16)
    return size,blocks,rows,root,indices

def test_stored_vs_regenerated_proofs_identical(merkle):
    n,blocks,rows,root,indices=merkle
    for i in indices:
        honest=storage.open_block(rows,i,blocks.__getitem__)
        regenerated=storage.open_block(rows,i,lambda j:storage.block(SEED,j))
        assert honest==regenerated and storage.verify(root,n,i,regenerated)

def test_merkle_tampering(merkle):
    n,blocks,rows,root,indices=merkle; i=indices[0]
    _,data,path=storage.open_block(rows,i,blocks.__getitem__)
    assert not storage.verify(root,n,i,(i,bytes([data[0]^1])+data[1:],path))
    assert not storage.verify(root,n,i,(i,data,(bytes(32),)+path[1:]))
    assert not storage.verify(root,n,(i+1)%n,(i,data,path))
    assert not storage.verify(root,n,i,(i,data,path[:-1]))

def test_minimum_committee_exact_and_minimal():
    from omunta_legacy.resource_election import minimum_committee
    n=minimum_committee(1000,100,100,Fraction(1,1000000),1,301)
    assert n is not None
    assert union_bound(failure_probability(1000,100,n),100)<=Fraction(1,1000000)
    assert all(union_bound(failure_probability(1000,100,k),100)>Fraction(1,1000000) for k in range(4,n,3))

def test_budget_can_be_infeasible():
    from omunta_legacy.resource_election import minimum_committee
    assert minimum_committee(100,90,100,Fraction(1,1000000),1,61) is None

def test_budget_accounts_for_seed_choices():
    from omunta_legacy.resource_election import minimum_committee
    a=minimum_committee(1000,100,100,Fraction(1,1000000),1,301)
    b=minimum_committee(1000,100,100,Fraction(1,1000000),64,301)
    assert b is not None and b>=a
