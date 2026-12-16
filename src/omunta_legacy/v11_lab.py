"""Value-free v11 controlled research CLI. All keys in one directory are NOT independent.
Use remote allowlists in separate deployments; never expose the lab signing RPC to the Internet.
"""
import argparse, json, os, time, socket, tempfile
from pathlib import Path
from . import pq, v11_ledger as L, v11_bft as B, v11_rpc as R
from .codec import encode, decode, integer, require, Reject
from .policy import ATOMS

def write(path,b,mode=0o600):
    path=Path(path); fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=path.parent)
    try:
        os.fchmod(fd,mode)
        with os.fdopen(fd,'wb') as f: f.write(b); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path); d=os.open(path.parent,os.O_RDONLY); os.fsync(d); os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def init(path,n,base_port):
    L.fault_budget(n); require(integer(base_port,1024,65535-n),'ports'); path=Path(path); path.mkdir(mode=0o700,parents=True,exist_ok=False)
    keys=[pq.keypair() for _ in range(n)]; pay=[pq.keypair() for _ in range(n)]; driver,secret=pq.keypair()
    g=L.genesis([p for p,s in keys],[p for p,s in pay]); pin=L.digest(g)
    write(path/'genesis.json',encode(g)); write(path/'genesis.pin',pin.encode('ascii')); write(path/'driver.key',secret)
    write(path/'config.json',encode({'base_port':base_port,'driver':driver})); write(path/'history.json',encode([]))
    for i,((p,k),(w,wk)) in enumerate(zip(keys,pay)):
        B.provision(path/f'g{i}',pin,k); write(path/f'wallet{i}.key',wk)
    return {'genesis':pin,'guardians':n,'quorum':L.quorum(n),'base_port':base_port,'research_only':True}

def load(path):
    p=Path(path); g=decode((p/'genesis.json').read_bytes()); pin=(p/'genesis.pin').read_text(); L.validate_genesis(g,pin); cfg=decode((p/'config.json').read_bytes()); return p,g,pin,cfg

def history(p,g,pin): return L.Ledger(g,pin,decode((p/'history.json').read_bytes()))
def peers(p,g,pin,cfg):
    s=(p/'driver.key').read_bytes(); require(pq.public_key(s)==cfg['driver'],'driver mismatch')
    return [R.RemoteGuardian(('127.0.0.1',cfg['base_port']+i),key,pin,s) for i,key in enumerate(g['config']['roster'])]

def execute(p,g,pin,cfg,kind,*,slot=0,to=1,units=None,fee=0):
    # Serialize writers for the single local wallet history. Network-side safety
    # does not depend on this lock; multiple authorized drivers may still race.
    lock=B.lock_dir(p)
    try:
        l=history(p,g,pin); ps=peers(p,g,pin,cfg)
        if kind=='mint': s=next((x for x in l.unspent.values() if x['kind']=='mint'),None); require(s is not None,'emission ended'); b=L.body(L.make_core(pin,s,'mint'))
        else:
            keys=g['config']['payouts']; require(integer(slot,0,len(keys)-1) and integer(to,0,len(keys)-1) and integer(units,1) and integer(fee),'pay parameters'); owner=(p/f'wallet{slot}.key').read_bytes(); require(pq.public_key(owner)==keys[slot],'wallet mismatch')
            choices=sorted((x for x in l.unspent.values() if x['kind']=='coin' and x['owner']==keys[slot] and x['units']>=units+fee),key=lambda x:(x['units'],x['id'])); require(choices,'no single coin covers amount and fee; multi-input is not supported'); s=choices[0]; outs=[L.out(keys[to],units)]; change=s['units']-units-fee
            if change: outs.append(L.out(keys[slot],change))
            b=L.body(L.make_core(pin,s,'spend',outs,fee=fee),owner=owner)
        l.inspect(b); r=B.progress(l,b,ps,max_views=8); l.apply(r); write(p/'history.json',encode(l.records)); requested=L.value(b['core']); selected=L.value(r['body']['core']); return {'input':s['id'],'requested':requested,'finalized':selected,'matches_request':requested==selected,'fee_atoms':r['body']['core']['fee'],'total_atoms':l.total,'records':len(l.records)}
    finally: lock.close()

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--dir',required=True); subs=ap.add_subparsers(dest='command',required=True)
    a=subs.add_parser('init'); a.add_argument('--guardians',type=int,default=31); a.add_argument('--base-port',type=int,default=23000)
    a=subs.add_parser('guardian'); a.add_argument('slot',type=int)
    subs.add_parser('mint'); subs.add_parser('summary'); a=subs.add_parser('pay'); a.add_argument('--from-slot',type=int,required=True); a.add_argument('--to-slot',type=int,required=True); a.add_argument('--atoms',type=int,required=True); a.add_argument('--fee-atoms',type=int,default=0)
    a=ap.parse_args(argv); p=Path(a.dir)
    if a.command=='init': print(json.dumps(init(p,a.guardians,a.base_port),indent=2)); return
    p,g,pin,cfg=load(p)
    if a.command=='guardian':
        require(integer(a.slot,0,len(g['config']['roster'])-1),'slot'); node=B.Guardian(p/f'g{a.slot}',g,pin)
        try:
            with R.Server(('127.0.0.1',cfg['base_port']+a.slot),node,[cfg['driver']]) as server:
                print(json.dumps({'slot':a.slot,'port':server.server_address[1],'ready':True}),flush=True); server.serve_forever()
        except KeyboardInterrupt: pass
        finally: node.close()
        return
    if a.command=='summary':
        l=history(p,g,pin); keys=g['config']['payouts']; result={'chain':pin,'state':'VERIFIED_PREFIX','records':len(l.records),'total_atoms':l.total,'balances_atoms':{str(i):sum(x['units'] for x in l.unspent.values() if x['kind']=='coin' and x['owner']==key) for i,key in enumerate(keys)},'checkpoint':L.checkpoint_pin(l)}
    else: result=execute(p,g,pin,cfg,a.command,slot=getattr(a,'from_slot',0),to=getattr(a,'to_slot',1),units=getattr(a,'atoms',None),fee=getattr(a,'fee_atoms',0))
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
