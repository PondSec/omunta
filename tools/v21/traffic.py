"""Loopback traffic with actual claims, distinct spends, recovery and custody."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen, Request

from omunta import keys
from omunta.core import coins, messages, pq


def api(path, body=None, index=4):
    req = Request(f'http://127.0.0.1:{26510+index}/v1/'+path,
                  data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'})
    with urlopen(req, timeout=10) as f:
        return json.load(f)


def wait(fn):
    stop = time.monotonic()+120
    while time.monotonic() < stop:
        try:
            if value := fn():
                return value
        except OSError:
            pass
        time.sleep(0.1)
    raise RuntimeError('timeout')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--batches',type=int,default=3)
    parser.add_argument('--duration',type=int,help='seconds, overrides batch count')
    parser.add_argument('--pause',type=int,default=0)
    parser.add_argument('--output',type=Path,required=True)
    a = parser.parse_args()
    with tempfile.TemporaryDirectory() as name, a.output.open('x',buffering=1) as log:
        path = Path(name)
        state = json.loads(subprocess.check_output([sys.executable,'-m','omunta.cli','devnet','init','--dir',name,
            '--profile','v21-custody','--sizes','4','--full-nodes','1','--delay','5','--round-seconds','8',
            '--p2p-base','26500','--api-base','26510']))
        chain = state['fingerprint']
        procs = {}
        def launch(node):
            procs[node] = subprocess.Popen([sys.executable,'-m','omunta.node.daemon','-c',str(path/node/'node.toml')])
        def stop(nodes):
            for node in nodes:
                procs[node].terminate()
            for node in nodes:
                try:
                    procs[node].wait(timeout=8)
                except subprocess.TimeoutExpired:
                    procs[node].kill()
                    procs[node].wait()
        start = time.monotonic()
        try:
            for node in state['nodes']:
                launch(node)
            op = wait(lambda:api('rewards')['local_operator'])
            payout = keys.read_key(path/'full0/keys/payout.key','payout')
            seed = pq.new_seed()
            owner = pq.key_id(pq.public_key(seed))
            count = 0
            while (time.monotonic()-start < a.duration if a.duration else count<a.batches):
                account = wait(lambda:(x if (x:=api('guardian/'+op))['available']>=80000 else None))
                outputs = [dict(owner=owner, amount=10000) for _ in range(8)]
                nonce = account['claim_nonce']
                claim = dict(op=op,outputs=outputs,nonce=nonce,sig=pq.sign(payout,messages.claim(chain,op,nonce,outputs)))
                assert api('submit',dict(t='claim',claim=claim))['accepted']
                wait(lambda:api('guardian/'+op)['claim_nonce']==nonce+1)
                step = api('status')['step']
                txs = []
                for i in range(8):
                    cid = coins.claim_coin_id(op,nonce,i)
                    c = api('coin/'+cid)['coin']
                    txs.append(coins.sign_tx(coins.make_tx(chain,[c],[dict(owner=owner,amount=9999,memo=None)],
                                                         1,f'{count*8+i:032x}'),{owner:seed}))
                t0 = time.monotonic()
                tids = [api('submit',dict(t='tx',tx=t))['txid'] for t in txs]
                for tid in tids:
                    wait(lambda:api('tx/'+tid)['status']=='finalized')
                seconds = time.monotonic()-t0
                restart = None
                if count % 12 == 0:
                    guardians = [k for k in procs if k.startswith('r0-')]
                    assert len(guardians)==4
                    begin = time.monotonic()
                    stop(guardians)
                    for k in guardians:
                        launch(k)
                    wait(lambda:all(api('status',index=i)['step']>step for i in range(4)))
                    restart = time.monotonic()-begin
                status = api('status')
                assert not status['halted'] and api('supply')['conserved']
                assert all(api('tx/'+tid)['status']=='finalized' for tid in tids)
                updated = api('guardian/'+op)
                assert updated['claimed']==(nonce+1)*80000
                assert updated['locked']+updated['available']+updated['claimed']==updated['minted']
                log.write(json.dumps(dict(batch=count,elapsed=time.monotonic()-start,txs=8,seconds=seconds,
                    tps=8/seconds,guardian_restart=restart,head=status['head'],step=status['step'],claimed=updated['claimed'],
                    delivered=updated['service'],database_bytes=sum(p.stat().st_size for p in path.glob('*/ledger.sqlite3*')),
                    conserved=True))+'\n')
                count += 1
                if a.pause:
                    time.sleep(a.pause)
        finally:
            stop(list(procs))


if __name__ == '__main__':
    main()
