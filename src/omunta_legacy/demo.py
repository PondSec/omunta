"""Real loopback TCP demo: seven independent witness processes, three relays.
All are still one physical trust domain. No real money. No public bind address.
"""
import contextlib, os, secrets, subprocess, sys, tempfile, time, select, json
from pathlib import Path
from .codec import *
from .witness import init_identity
from .network import Peer
from .client import *
from .policy import ATOMS
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def private_file(path,text):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f: f.write(text)

def launch(path,relay,stack):
    path.mkdir(mode=0o700)
    if not relay: init_identity(path)
    token=secrets.token_hex(32); private_file(path/'rpc.token',token)
    cmd=[sys.executable,'-m','omunta_legacy.cli','serve','--dir',str(path),'--port','0']+(['--relay'] if relay else [])
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    def stop():
        if p.poll() is None: p.terminate()
        try: p.communicate(timeout=3)
        except subprocess.TimeoutExpired: p.kill(); p.communicate()
    stack.callback(stop)
    if not select.select([p.stdout],[],[],12)[0]: raise RuntimeError('node startup timeout')
    line=p.stdout.readline()
    if not line: raise RuntimeError('node startup failed: '+p.stderr.read()[:500])
    d=decode(line.encode()); return Peer(f'http://127.0.0.1:{d["port"]}',token,d['public']),p

def run(out=None):
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='omunta-lab-') as tmp, contextlib.ExitStack() as stack:
        root=Path(tmp); w=[launch(root/f'w{i}',False,stack) for i in range(7)]; rs=[launch(root/f'r{i}',True,stack) for i in range(3)]
        peers=[p for p,_ in w]; relays=[p for p,_ in rs]
        wallets=[Ed25519PrivateKey.generate() for _ in range(7)]; g=build_genesis(peers,[pub(k) for k in wallets],start_unix=int(time.time())-120); pin=H(g)
        for path in root.iterdir(): (path/'genesis.pin').write_text(pin+'\n')
        records=[]; l=Ledger(g,pin); s=next(iter(l.unspent.values())); checks={}
        checks['zero_premine']=l.total==0
        checks['fresh_genesis']=fresh(g,records,s['id'],peers)['state']=='QUORUM_RESPONDED'
        body=make_body(g,s,make_core(g,s,'mint'),peers); records.append(finalize(g,records,body,peers[:5])); l=Ledger(g,pin,records)
        checks['mint_20_coins']=l.total==20*ATOMS
        checks['old_genesis_status_denied']=fresh(g,[],s['id'],peers)['state']=='VERIFIED_PREFIX'
        coin=next(s for s in l.unspent.values() if s['kind']=='coin' and s['owner']==pub(wallets[0])); target=pub(wallets[1]); amount=coin['units']
        # Two witnesses are stopped BEFORE child enrollment, not only before voting.
        for _,p in w[5:]: p.terminate(); p.wait(timeout=5)
        a=make_body(g,coin,make_core(g,coin,'spend',[{'owner':target,'units':amount-1},{'owner':coin['owner'],'units':1}]),peers,wallets[0])
        b=make_body(g,coin,make_core(g,coin,'spend',[{'owner':pub(wallets[2]),'units':amount}]),peers,wallets[0])
        records.append(finalize(g,records,a,peers[:5])); checks['five_live_witnesses_payment']=True; checks['five_live_child_commitments']=all(sum(x is not None for x in b)==5 for b in a['bundles'])
        try: finalize(g,records[:-1],b,peers[:5]); checks['double_spend_rejected']=False
        except Reject: checks['double_spend_rejected']=True
        l=Ledger(g,pin,records); checks['supply_conserved']=l.total==sum(x['units'] for x in l.unspent.values() if x['kind']=='coin')
        digests=[p.call('publish',g,pin,records)['digest'] for p in relays]; checks['independent_relay_proofs']=len(set(digests))==1
        obj=relays[2].call('fetch',digests[0]); checks['bootstrap_from_relay']=Ledger(obj['genesis'],obj['pin'],obj['records']).total==l.total and obj['pin']==pin
        checks['all_checks']=all(checks.values()); require(checks['all_checks'],'demo failed')
        result={'research_only':True,'witness_processes':7,'relay_processes':3,'physical_trust_domains':1,'records':len(records),'total_atoms':l.total,'checks':checks,'elapsed_seconds':round(time.monotonic()-t,3),'note':'Two witnesses stopped before child keys enrolled. Not a 100-node real network or a guarantee of internet availability.'}
        if out: Path(out).write_text(json.dumps(result,indent=2)+'\n')
        return result
