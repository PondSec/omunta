#!/usr/bin/env python3
"""Fourteen real loopback processes, crash/restart, coordinator-free proof retrieval."""
import argparse, json, os, random, socket, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from omunta_legacy.codec import pub, require, Reject
from omunta_legacy import dsce as d
from omunta_legacy.dsce_lab import init, get, operate, wallet
from omunta_legacy.dsce_rpc import DSCEPeer
from omunta_legacy.labctl import read
from omunta_legacy.policy import INITIAL, ATOMS

def ports():
    for _ in range(100):
        base=random.SystemRandom().randrange(20000,60000); socks=[]
        try:
            for i in range(14):
                s=socket.socket(); socks.append(s); s.bind(('127.0.0.1',base+i))
            return base
        except OSError: pass
        finally:
            for s in socks: s.close()
    raise RuntimeError('no free ports')

def run():
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='omunta-dsce-') as td:
        root=Path(td)/'lab'; init(root,ports()); g,pin,peers=get(root); ws,gs=peers[:7],peers[7:]; ps={}
        env=os.environ.copy(); env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
        def op(cmd,**a): return operate(root,SimpleNamespace(cmd=cmd,**a))
        def start(i): ps[i]=subprocess.Popen([sys.executable,'-m','omunta_legacy.dsce_lab','--dir',str(root),'node',str(i)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        def ready(ids):
            end=time.monotonic()+30
            for i in ids:
                while True:
                    require(ps[i].poll() is None,'node exited during startup')
                    try: require(peers[i].call('identity')==peers[i].public,'wrong peer identity'); break
                    except OSError:
                        if time.monotonic()>end: raise
                        time.sleep(.04)
        def stop(ids):
            for i in ids:
                if ps[i].poll() is None: ps[i].kill()
            for i in ids: ps[i].communicate(timeout=10)
        def reject(f):
            try: f()
            except Reject: return
            raise AssertionError('unsafe operation accepted')
        try:
            for i in range(14): start(i)
            ready(range(14)); assert op('summary')['total_atoms']==0
            reject(lambda:DSCEPeer(peers[0].url,'00'*32,peers[0].public).call('identity'))
            assert op('mint')['state']=='FINALIZED'; assert op('summary')['total_atoms']==INITIAL
            reject(lambda:op('mint'))
            stop(range(14))
            for i in range(14): start(i)
            ready(range(14)); stop([5,6,12,13])
            prefix=read(root/'history'/'verified.json')['records']; s=next(s for s in d.Ledger(g,pin,prefix).unspent.values() if s.get('owner')==pub(wallet(root,0)))
            body=d.make_body(d.make_core(g,s,'spend',[{'owner':pub(wallet(root,1)),'units':ATOMS},{'owner':s['owner'],'units':s['units']-ATOMS}]),wallet(root,0)); a=d.authorize(g,prefix,body,ws)
            # No coordinator receives the final aggregate or writes a local receipt.
            for p in gs[:5]: p.accept(g,prefix,body,a)
            stop(range(7,12))
            for i in range(7,12): start(i)
            ready(range(7,12)); assert op('recover',object=s['id'])['state']=='FINALIZED'
            assert op('summary')['total_atoms']==INITIAL and op('summary')['records']==2
            conflict=d.make_body(d.make_core(g,s,'spend',[{'owner':pub(wallet(root,2)),'units':s['units']}]),wallet(root,0)); ca=d.authorize(g,prefix,conflict,ws)
            reject(lambda:d.finalize_authorized(g,prefix,conflict,ca,gs))
            assert d.fresh(g,pin,prefix,s['id'],gs)['state']=='VERIFIED_PREFIX'
            # Manual controller path, after restart, still works with only 5+5 nodes.
            assert op('pay',wallet=1,to=pub(wallet(root,3)),amount='0.5',input=None)['state']=='FINALIZED'
            assert op('summary')['records']==3 and op('summary')['total_atoms']==INITIAL
            return {'witness_processes':7,'guard_processes':7,'abrupt_restarts':19,'unavailable_nodes_during_payment':4,'checks':{'zero_premine':True,'bad_token_rejected':True,'mint':True,'early_mint_rejected':True,'five_plus_five_available':True,'recover_only_archived_votes':True,'conflicting_spend_rejected':True,'stale_state_not_fresh':True,'manual_payment':True,'money_conserved':True},'elapsed_seconds':round(time.monotonic()-t,3),'note':'One physical host, local TCP, no public P2P, no economic value.'}
        finally:
            for p in ps.values():
                if p.poll() is None: p.terminate()
            for p in ps.values():
                try: p.communicate(timeout=5)
                except subprocess.TimeoutExpired: p.kill(); p.communicate()
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); s=json.dumps(run(),indent=2)+'\n'
    if a.output: a.output.write_text(s)
    print(s,end='')
