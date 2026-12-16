"""Public data, Merkle openings, parity reconstruction, signature audit and abuse bench."""
import json
from hashlib import shake_256
from pathlib import Path
import random
import statistics
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests/v20'))
from test_stabilization import Chain
from omunta.audit import assignments as a
from omunta.core import evidence, params, pq
from omunta.core.codec import encode
from omunta.node.logic import NodeLogic


def measure(fn,n=10):
    costs=[]
    for _ in range(n):
        start=time.process_time_ns()
        fn()
        costs.append((time.process_time_ns()-start)/1000)
    return statistics.median(costs)


def parity(blocks):
    value=0
    for b in blocks:
        value ^= int.from_bytes(b,'big')
    return value.to_bytes(len(blocks[0]),'big')


def main():
    c=Chain(params=params.Params(profile='v20-conservative'))
    for _ in range(10):
        c.round()
    snap=a.freeze(c.ledger,0,10)
    rows=[json.loads(r) for r in snap.rows]
    honest=lambda:[a.result(row) for row in rows]
    blind=lambda:[a.result(row,reuse=True) for row in rows]
    assert honest()==blind()
    # Synthetic corpus, one parity shard per stripe of eight. Recover one loss.
    shards=[shake_256(str(i).encode()).digest(4096) for i in range(256)]
    leaves=[s.hex() for s in shards]
    tree=a.levels(leaves)
    indices=random.Random(2101).sample(range(256),16)
    proofs=[(i,leaves[i],a.opening(tree,i)) for i in indices]
    verify=lambda:all(a.root_from_opening(x,i,p,256)==tree[-1][0] for i,x,p in proofs)
    assert verify() and a.root_from_opening('00',*([indices[0],proofs[0][2],256]))!=tree[-1][0]
    repair=[parity(shards[:8]),*shards[1:8]]
    assert parity(repair)==shards[0]
    cert=c.ledger.records[0]['qc']
    op=c.ops[0]
    v={k:cert[k] for k in evidence.VOTE_FIELDS.split()}
    b=dict(v,view=2,value='f1'*32)
    proof=evidence.make(op.guardian_key,v,pq.sign(op.guardian_seed,evidence.message(v)),
                        b,pq.sign(op.guardian_seed,evidence.message(b)))
    victim=NodeLogic(c.genesis)
    for record in c.ledger.records:
        victim.ledger._apply_registry(record)
    start=time.monotonic()
    for i in range(1500):
        assert not victim.handle(dict(t='evidence',proof={'report':i}))
    elapsed=time.monotonic()-start
    assert not victim.ledger.outbox and not victim.ledger.mem_evidence
    start=time.monotonic()
    c.node.handle(dict(t='evidence',proof=proof))
    for msg in c.ledger.outbox:
        victim.handle(msg)
    latency=time.monotonic()-start
    assert len(victim.ledger.mem_evidence)==1 and not victim.ledger.reg.s['convictions']
    print(json.dumps(dict(seed=2101,rows=len(rows),clean_match=True,payable=0,
        cpu_median_us=dict(audit=measure(honest),blind=measure(blind),merkle_build=measure(lambda:a.levels(leaves)),
        merkle_check_16=measure(verify),reconstruct_4k=measure(lambda:parity(repair)),
        verify_signature=measure(lambda:pq.verify(op.guardian_key,evidence.message(v),proof['a']['sig']),100)),
        bytes_opened=len(encode(proofs)),unsupported_count=1500,unsupported_seconds=elapsed,
        local_relay_seconds=latency,relayed=len(victim.ledger.outbox)),indent=2))


if __name__=='__main__':
    main()
