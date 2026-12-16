#!/usr/bin/env python3
"""Exercise the manual lab controller against ten actual loopback processes."""
import argparse, contextlib, json, os, random, socket, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from omunta_legacy.labctl import operate,init,wallet,get_peers,get_state
from omunta_legacy.codec import pub,require,Reject
from omunta_legacy.policy import INITIAL,ATOMS
from omunta_legacy.network import Peer
import urllib.request,urllib.error

def port_range():
    rng=random.SystemRandom()
    for _ in range(100):
        n=rng.randrange(20000,60000); socks=[]
        try:
            for i in range(10):
                s=socket.socket(); socks.append(s); s.bind(('127.0.0.1',n+i))
            return n
        except OSError: pass
        finally:
            for s in socks: s.close()
    raise RuntimeError('no free port range')

def run(durable=False):
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='omunta-manual-') as td:
        root=Path(td)/'lab'; init(root,port_range(),Path(td)/'anchors' if durable else None); peers=get_peers(root); ps=[]
        env=os.environ.copy(); env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
        def op(cmd,**args): return operate(root,SimpleNamespace(cmd=cmd,**args))
        try:
            def start(i):
                return subprocess.Popen([sys.executable,'-m','omunta_legacy.labctl','--dir',str(root),'node',str(i)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            def ready(indices):
                end=time.monotonic()+30
                for i in indices:
                    p=peers[i]
                    while True:
                        require(ps[i].poll() is None,'node startup failed')
                        try:
                            if i<7: require(p.call('identity')==p.public,'wrong identity')
                            else:
                                try: p.call('fetch','00'*32)
                                except Reject: pass
                            break
                        except OSError:
                            if time.monotonic()>end: raise
                            time.sleep(.05)
            for i in range(10): ps.append(start(i))
            ready(range(10))
            try: Peer(peers[0].url,'00'*32).call('identity'); raise AssertionError('invalid token accepted')
            except Reject: pass
            req=urllib.request.Request(peers[0].url+'/rpc',data=b'{"method":"identity","method":"identity","args":[]}',headers={'X-Lab-Token':peers[0].token})
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try: opener.open(req,timeout=5); raise AssertionError('duplicate JSON key accepted')
            except urllib.error.HTTPError as e: assert e.code==400; e.close()
            a=op('genesis'); assert a['total_atoms']==0
            assert op('genesis')['pin']==a['pin']
            assert op('mint')['state']=='FINALIZED'
            x,l=get_state(root); assert l.total==INITIAL
            if durable:
                # Actual process death and relaunch, not merely recreating Python objects.
                for i in range(7): ps[i].kill()
                for i in range(7): ps[i].communicate(timeout=10)
                for i in range(7): ps[i]=start(i)
                ready(range(7))
            try: op('mint'); raise AssertionError('early mint accepted')
            except Reject: pass
            # Send one coin from a reward output; change returns to the first wallet.
            to=pub(wallet(root,1)); assert op('pay',wallet=0,to=to,amount='1',input=None)['state']=='FINALIZED'
            x,l=get_state(root); assert l.total==INITIAL and len(l.records)==2 and not (root/'pending.json').exists()
            q=[s for s in l.unspent.values() if s.get('owner')==to and s.get('units')==ATOMS]; assert len(q)==1
            assert op('status',object=q[0]['id'])['state']=='QUORUM_RESPONDED'
            a=op('publish'); assert len(a)==3 and len({r['digest'] for r in a})==1
            return {'witness_processes':7,'relay_processes':3,'durable_backend':durable,'abrupt_witness_restarts_after_mint':7 if durable else 0,'checks':{'bad_rpc_token_denied':True,'duplicate_json_denied':True,'genesis_idempotent':True,'zero_premine':True,'initial_mint':True,'early_second_round_denied':True,'manual_split_payment':True,'pending_journal_cleared':True,'fresh_status':True,'relay_publish':True},'elapsed_seconds':round(time.monotonic()-t,3),'note':'Local controller, single host, no public P2P or real funds.'}
        finally:
            for p in ps:
                if p.poll() is None: p.terminate()
            for p in ps:
                try: p.communicate(timeout=3)
                except subprocess.TimeoutExpired: p.kill(); p.communicate()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); p.add_argument('--durable',action='store_true'); a=p.parse_args(); s=json.dumps(run(a.durable),indent=2)+'\n'
    if a.output: a.output.write_text(s)
    print(s,end='')
