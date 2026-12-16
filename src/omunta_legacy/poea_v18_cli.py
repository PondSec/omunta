"""Disposable localhost demo of v18. Short test-only lock horizons, no real funds."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from . import poea_v18 as V, poea_v18_network as N, poea as P, pq, regional_quorum as A, hybrid_quorum as H, policy
from .codec import H as digest, require


def demo():
    clock=[1_000_000]; start=clock[0]
    pairs=[pq.keypair() for _ in range(7)];ss={A.key_id(pk):sk for pk,sk in pairs}; keys=sorted(ss);bad=keys[0]
    p=A.policy(0,[A.region('local',[pk for pk,_ in pairs])]);g=V.genesis(p,start,lock_rounds=3,probation_rounds=3,recycle_rounds=4,min_reserve=1)
    pin=digest(g);stores=[];pools=[];nodes=[];signers={}; records=[]
    with TemporaryDirectory(prefix='omunta-v18-') as td:
        d=Path(td)
        try:
            for i,k in enumerate(keys):
                st=N.Store(d/f'node{i}.db',g,pin,now=start);stores.append(st)
                pool=N.EvidencePool(d/f'proof{i}.db',st.ledger);pools.append(pool)
                nodes.append(N.Gossip(pool,store=st,clock=lambda:clock[0]))
                signers[k]=N.DurableSigner(d/f'signer{k}.db',ss[k],pin)
            l=stores[0].ledger
            def certify(body):
                b,_,_,nxt,_=l.prepare(body,now=clock[0]); pr=V.proposal(l,body)
                # Local test harness, not autonomous consensus. All durable
                # signers check the verified pool of their own synced replica.
                vs=[sg.vote(stores[i%7].ledger,body,now=clock[0],pool=pools[i%7]) for i,(k,sg) in enumerate(signers.items()) if l.authorized(k) and not pools[i%7].quarantined(k)]
                rv=None if nxt is None else [sg.ready(stores[i%7].ledger,body,now=clock[0],pool=pools[i%7]) for i,(k,sg) in enumerate(signers.items()) if k in nxt.index and b.authorized(k)]
                r={'step':l.state.step,'body':body,'votes':vs,'ready':rv};stores[0].add(r,now=clock[0]);records.append(r)
                for i in range(1,7): require(nodes[i].sync_records([nodes[i-1].address])==1,'replication')
                require(len({st.ledger.state.head for st in stores})==1,'different heads')
                return pr,r
            def mint():
                clock[0]=start+l.book.epoch*policy.ROUND_SECONDS
                return certify(V.action(l,'mint',receipts=[V.receipt(l,sk) for k,sk in ss.items() if l.book.eligible(k)]))
            other=H.proposal(l.state,'bb'*32); second=H.vote(ss[bad],l.state,other)
            pr,r=mint();first=next(v for v in r['votes'] if v['key']==bad);ev=P.evidence(0,pr,first,other,second)
            held=l.book.accounts[bad].locked
            # Rotate the key first; old evidence still identifies the operator.
            pk,sk=pq.keypair();new=A.key_id(pk);ss[new]=sk;signers[new]=N.DurableSigner(d/f'signer{new}.db',sk,pin)
            certify(V.action(l,'rotate',change=V.rotation(l,bad,ss[bad],sk)))
            require(l.authorized(new),'new key')
            pools[0].add(ev)
            for i in range(1,7):require(nodes[i].sync_once([nodes[i-1].address])==1,'proof relay')
            require(all(pool.quarantined(new) for pool in pools),'rotation escape')
            certify(V.action(l,'discipline',proofs=[ev]));require(l.book.pool==held,'conservation')
            pk,sk=pq.keypair();candidate=A.key_id(pk);ss[candidate]=sk;signers[candidate]=N.DurableSigner(d/f'signer{candidate}.db',sk,pin)
            certify(V.action(l,'nominate',change=V.nomination(l,bad,sk)))
            for _ in range(3):mint()
            require(l.book.mature(candidate),'candidate maturity')
            certify(V.action(l,'activate',change={'op':candidate}))
            for _ in range(7):mint()
            l.book.audit();require(l.book.pool==0 and l.authorized(candidate),'pool release')
            require(all(st.ledger.book.summary()==l.book.summary() for st in stores),'balance mismatch')
            # Persisted evidence and ledger are independently reopened at last relay.
            nodes[-1].close();nodes.pop();pools[-1].close();pools.pop();stores[-1].close();stores.pop()
            st=N.Store(d/'node6.db',g,pin,now=clock[0]);stores.append(st);pool=N.EvidencePool(d/'proof6.db',st.ledger);pools.append(pool)
            require(pool.quarantined(new) and st.ledger.book.summary()==l.book.summary(),'restart')
            return {'protocol':V.DOMAIN,'local_tcp_servers':7,'path_hops':6,'certified_records':len(records),'old_key_proof_followed_rotation':True,
                    'all_replicas_revoked':True,'candidate_activated_after_three_lab_rounds':True,'confiscated_atoms':held,'pool_drained':True,
                    'reopened_replica_verified':True,'signature':'ML-DSA-65','final':l.book.summary(),
                    'limit':'single-host demonstration; manually assembled certificates; shortened lab horizons, not real funds or autonomous BFT'}
        finally:
            for n in nodes:n.close()
            for p in pools:p.close()
            for st in stores:st.close()
            for s in signers.values():s.close()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['demo']);p.add_argument('--output');a=p.parse_args(argv)
    raw=json.dumps(demo(),indent=2,sort_keys=True)
    if a.output:Path(a.output).write_text(raw+'\n')
    print(raw)

if __name__=='__main__':main()
