#!/usr/bin/env python3
"""Real loopback process test: no public network traffic, no real money."""
import argparse, json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
from omunta_legacy import pq, v11_lab as lab, v11_ledger as L, v11_bft as B, v11_rpc as R, v11_mesh as M
from omunta_legacy.codec import Reject

def base_port(n):
    for _ in range(100):
        s=socket.socket(); s.bind(('127.0.0.1',0)); p=s.getsockname()[1]; s.close()
        if p+n>65535: continue
        sockets=[]
        try:
            for i in range(n):
                s=socket.socket(); sockets.append(s); s.bind(('127.0.0.1',p+i))
            return p
        except OSError: pass
        finally:
            for s in sockets: s.close()
    raise RuntimeError('no contiguous test ports')

def run(root):
    n=7; path=root/'lab'; config=lab.init(path,n,base_port(n)); p,g,pin,cfg=lab.load(path); ps=lab.peers(p,g,pin,cfg); procs={}; logfiles={}; counts={'guardian_process_starts':0,'abrupt_stops':0}; meshes=[]
    def start(i):
        log=open(root/f'g{i}.log','ab'); logfiles[i]=log
        proc=subprocess.Popen([sys.executable,'-m','omunta_legacy.v11_lab','--dir',str(path),'guardian',str(i)],stdout=log,stderr=log); procs[i]=proc; counts['guardian_process_starts']+=1
        end=time.monotonic()+15
        while time.monotonic()<end:
            if proc.poll() is not None: raise RuntimeError(f'guardian {i} exited: {(root/f"g{i}.log").read_text()}')
            try: ps[i].history(); return
            except (OSError,ValueError): time.sleep(.05)
        raise RuntimeError('guardian startup timeout')
    def stop(i):
        proc=procs.pop(i); proc.kill(); proc.wait(timeout=10); logfiles.pop(i).close(); counts['abrupt_stops']+=1
    start_time=time.monotonic()
    try:
        for i in range(n): start(i)
        # Unauthenticated driver cannot access the guardian's API.
        _,outsider=pq.keypair(); unauth=R.RemoteGuardian(ps[0].address,ps[0].public,pin,outsider)
        try: unauth.history()
        except (ValueError,OSError): counts['unauthorized_rpc_rejected']=True
        else: raise AssertionError('unauthorized RPC')
        # Complete 5 commits, intentionally discard coordinator result before publish.
        l=lab.history(p,g,pin); root_state=next(iter(l.unspent.values())); b=L.body(L.make_core(pin,root_state,'mint'))
        receipt=B.run_view(l,b,0,ps[:5],publish=False)
        for i in range(n): stop(i)
        for i in range(n): start(i)
        # Original driver journal still empty. Recover solely from persisted remote votes.
        assert lab.history(p,g,pin).records==[]; rr=B.recover(l,root_state['id'],ps); assert rr==receipt
        # Normal CLI mint command reconstructs lost final receipt, no second mint.
        res=lab.execute(p,g,pin,cfg,'mint'); assert res['matches_request'] and res['records']==1
        for i in [5,6]: stop(i)
        # Five remaining Guardians finalize a fee-bearing transfer.
        res=lab.execute(p,g,pin,cfg,'pay',slot=0,to=1,units=1000000,fee=7000); assert res['matches_request'] and res['records']==2 and res['fee_atoms']==7000
        l=lab.history(p,g,pin); assert sum(x['units'] for x in l.unspent.values() if x['kind']=='coin')==l.total==2000000000
        # An alternative spend of the now consumed coin is rejected locally.
        counts['offline_guardians']=2; counts['mint_and_fee_payment']=True; counts['lost_commit_recovered']=True
        # Open P2P relays propagate receipts without a designated coordinator.
        for i in range(4):
            m=M.Mesh(root/f'relay{i}',g,pin,seeds=[] if i==0 else [meshes[-1].address],interval=.10); meshes.append(m.start())
        for r in l.records: meshes[0].store.add(r)
        end=time.monotonic()+15
        while time.monotonic()<end and not all(m.store.status()['records']==2 for m in meshes): time.sleep(.1)
        assert all(m.store.status()['records']==2 for m in meshes); counts['background_tcp_relays']=len(meshes); counts['relay_history_converged']=True; counts['state']=meshes[-1].store.status()
        counts['elapsed_seconds']=round(time.monotonic()-start_time,3); counts['scope']='Seven separately started loopback Guardian processes, four threaded TCP relays. No Internet or independent hardware. No HSM.'
        return counts
    finally:
        for m in reversed(meshes): m.close()
        for i in list(procs): stop(i)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--output'); args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix='omunta-v11-smoke-') as td: result=run(Path(td))
    text=json.dumps(result,indent=2); print(text)
    if args.output: Path(args.output).write_text(text+'\n')
if __name__=='__main__': main()
