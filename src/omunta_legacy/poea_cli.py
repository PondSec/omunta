"""Local-only, disposable PoEA demo. Never generate or operate real funds."""
import argparse
import json
from pathlib import Path
import tempfile
import time
from . import poea as P, poea_gossip as G, pq, policy, regional_quorum as A, hybrid_quorum as H
from .codec import H as digest, require


def demo():
    start=1_000_000; now=[start]; stores=[]; pools=[]; nodes=[]; signers={}
    pairs=[pq.keypair() for _ in range(7)]
    ss={A.key_id(pk):sk for pk,sk in pairs}; keys=sorted(ss); bad=keys[0]
    p=A.policy(0,[A.region('local',[pk for pk,_ in pairs])]); g=P.genesis(p,start)
    pin=digest(g)
    with tempfile.TemporaryDirectory(prefix='omunta-poea-') as td:
        d=Path(td)
        try:
            for i,k in enumerate(keys):
                st=P.Store(d/f'node{i}.db',g,pin,now=now[0]); stores.append(st)
                pool=G.EvidencePool(d/f'proof{i}.db',st.ledger); pools.append(pool)
                nodes.append(G.Gossip(pool,store=st,clock=lambda:now[0]))
                signers[k]=P.DurableSigner(d/f'signer{i}.db',ss[k],pin)
            # First reward: real signatures and a persisted sign-once journal.
            l=stores[0].ledger
            body=P.action(l,'mint',[P.service_receipt(ss[k],l) for k in keys]); pr=P.proposal(l,body)
            other=P.action(l,'mint',[P.service_receipt(ss[k],l) for k in keys[1:]])
            conflict_pr=P.proposal(l,other)
            votes=[signers[k].vote(l,body,now=now[0],pool=pools[0]) for k in keys]
            evil_first=next(v for v in votes if v['key']==bad)
            evil_second=H.vote(ss[bad],l.state,conflict_pr)  # deliberate lab attacker bypasses its own journal
            proof=P.evidence(0,pr,evil_first,conflict_pr,evil_second)
            stores[0].add({'step':0,'body':body,'votes':votes},now=now[0])
            for i in range(1,7): require(nodes[i].sync_records([nodes[i-1].address])==1,'mint replication')
            before=stores[0].ledger.book.locked[bad]
            pools[0].add(proof)
            for i in range(1,7): nodes[i].start_polling([nodes[i-1].address],.05)
            def wait(predicate):
                deadline=time.monotonic()+8
                while time.monotonic()<deadline:
                    if predicate(): return
                    time.sleep(.025)
                raise RuntimeError('local propagation timeout')
            wait(lambda:all(pool.quarantined(bad) for pool in pools))
            require(all(st.ledger.authorized(bad) for st in stores),'gossip must not change consensus')
            l=stores[0].ledger; discipline=P.action(l,'discipline',proofs=[proof])
            votes=[]
            for i,k in enumerate(keys):
                if k!=bad: votes.append(signers[k].vote(stores[i].ledger,discipline,now=now[0],pool=pools[i]))
            stores[0].add({'step':l.state.step,'body':discipline,'votes':votes},now=now[0])
            wait(lambda:all(not st.ledger.authorized(bad) for st in stores))
            require(all(st.ledger.book.penalty[bad]==before for st in stores),'burn consistency')
            require(len({st.ledger.state.head for st in stores})==1,'different certified heads')
            return {'protocol':P.DOMAIN,'local_tcp_servers':7,'path_hops':6,'real_signatures':'ML-DSA-65',
                    'all_local_quarantines':True,'all_certified_revocations':True,'reserve_burned_atoms':before,
                    'lock_rounds':P.LOCK_ROUNDS,'final':stores[0].ledger.book.summary(),
                    'limit':'single-host demonstration; manually assembled certificate, fixed roster, no real funds'}
        finally:
            for node in nodes: node.close()
            for pool in pools: pool.close()
            for st in stores: st.close()
            for s in signers.values(): s.close()


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('command',choices=['demo']); ap.add_argument('--output')
    args=ap.parse_args(argv); result=demo(); raw=json.dumps(result,indent=2,sort_keys=True)
    if args.output: Path(args.output).write_text(raw+'\n')
    print(raw)


if __name__=='__main__': main()
