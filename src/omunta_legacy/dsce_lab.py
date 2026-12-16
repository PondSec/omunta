"""Manual DSCE research lab on ordinary PCs; loopback, valueless coins only.
This local launcher is not a trusted protocol authority.
"""
import argparse, json, os, secrets, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
from .codec import H, pub, require, integer, hexstr, Reject
from . import dsce as d
from .dsce_store import provision
from .dsce_rpc import DSCEPeer, serve
from .dsce_history import History
from .labctl import atomic, read, save, atoms
from .witness import lock_dir


def init(root,port,groups=1):
    require(integer(groups,1,d.MAX_GROUPS) and integer(port,1024,65535-(7+groups*7-1)),'group count/port')
    root=Path(root); root.mkdir(mode=0o700,parents=True,exist_ok=False)
    keys=[Ed25519PrivateKey.generate() for _ in range(7+7*groups)]
    wallets=[Ed25519PrivateKey.generate() for _ in range(7)]
    g=d.genesis([pub(k) for k in keys[:7]],[pub(k) for k in wallets],[[pub(k) for k in keys[i:i+7]] for i in range(7,len(keys),7)])
    pin=H(g)
    for i,k in enumerate(keys):
        p=root/f'node{i}'; provision(p,pin,'witness' if i<7 else 'guard',k); atomic(p/'rpc.token',(secrets.token_hex(32)+'\n').encode())
    for i,k in enumerate(wallets): atomic(root/f'wallet{i}.key',k.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption()))
    save(root/'manifest.json',{'genesis':g,'base_port':port}); atomic(root/'genesis.pin',(pin+'\n').encode())
    h=History(root/'history',g,pin); h.close()
    return {'pin':pin,'witnesses':7,'guard_groups':groups,'guards':7*groups,'ports':list(range(port,port+len(keys))),'state':'VERIFIED_PREFIX','warning':'Local test keys are plaintext software secrets. Test coins have no monetary value.'}

def get(root):
    x=read(root/'manifest.json'); g=x['genesis']; pin=(root/'genesis.pin').read_text().strip(); d.validate_genesis(g,pin)
    keys=g['base']['roster']+[k for group in g['guard_groups'] for k in group]; peers=[]
    for i,k in enumerate(keys):
        peers.append(DSCEPeer(f'http://127.0.0.1:{x["base_port"]+i}',(root/f'node{i}'/'rpc.token').read_text().strip(),k))
    return g,pin,peers

def wallet(root,i):
    require(integer(i,0,6),'wallet index'); return Ed25519PrivateKey.from_private_bytes((root/f'wallet{i}.key').read_bytes())

def operate(root,a):
    root=Path(root)
    if a.cmd=='init': return init(root,a.base_port,a.groups)
    if a.cmd=='node':
        g,pin,peers=get(root); require(integer(a.index,0,len(peers)-1),'node index'); serve(root/f'node{a.index}',int(peers[a.index].url.rsplit(':',1)[1])); return
    if a.cmd=='wallets': return [{'index':i,'public':pub(wallet(root,i))} for i in range(7)]
    lock=lock_dir(root); h=None
    try:
        g,pin,peers=get(root); ws,gs=peers[:7],peers[7:]; h=History(root/'history',g,pin); l=d.Ledger(g,pin,h.records); pending=root/'pending.json'
        if a.cmd=='summary': return {'state':'VERIFIED_PREFIX','pin':pin,'records':len(l.records),'total_atoms':l.total,'unspent':list(l.unspent.values()),'pending':pending.exists()}
        if a.cmd=='status': return d.fresh(g,pin,l.records,a.object,gs)
        if a.cmd in ('recover','recover-pending'):
            # Recover a known input certificate from guard storage, without an old coordinator journal.
            f=d.recover(g,pin,a.object,gs) if a.cmd=='recover' else d.resume_from_votes(g,pin,a.object,a.decision,gs); h.add(f['records']+[f['record']]); return {'state':'FINALIZED','decision':d.decision(f['record']['body']),'records':len(h.records)}
        if a.cmd=='resume': require(pending.exists(),'no pending payment'); p=read(pending)
        else:
            require(not pending.exists(),'pending proposal; resume the exact previous request')
            if a.cmd=='mint':
                s=next((x for x in l.unspent.values() if x['kind']=='mint'),None); require(s is not None,'no mint state'); body=d.make_body(d.make_core(g,s,'mint')); d.due(body,s,g,time.time())
            elif a.cmd=='pay':
                key=wallet(root,a.wallet); owner=pub(key); amount=atoms(a.amount); require(hexstr(a.to,32),'recipient')
                cs=[s for s in l.unspent.values() if s.get('owner')==owner and s.get('units',0)>=amount and (a.input is None or s['id']==a.input)]; require(cs,'no sufficient single input; merging is not implemented'); s=min(cs,key=lambda x:(x['units'],x['id'])); outs=[{'owner':a.to,'units':amount}]
                if amount<s['units']: outs.append({'owner':owner,'units':s['units']-amount})
                body=d.make_body(d.make_core(g,s,'spend',outs),key)
            else: raise Reject('unknown lab command')
            p={'records':list(l.records),'body':body,'authorization':None}; save(pending,p)
        body=p['body']; obj=body['core']['input']; value=d.decision(body)
        if obj in l.consumed:
            require(l.consumed[obj]==value,'known conflicting final certificate; preserve pending evidence'); pending.unlink(); return {'state':'FINALIZED','decision':value,'records':len(l.records)}
        if p['authorization'] is None:
            p['authorization']=d.authorize(g,p['records'],body,ws); save(pending,p)
        record=d.finalize_authorized(g,p['records'],body,p['authorization'],gs)
        h.add(p['records']+[record]); pending.unlink(); return {'state':'FINALIZED','decision':value,'records':len(h.records)}
    finally:
        if h: h.close()
        lock.close()

def main(argv=None):
    p=argparse.ArgumentParser(prog='omunta-dsce-lab',description=__doc__); p.add_argument('--dir',required=True,type=Path); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('init'); a.add_argument('--base-port',type=int,default=17400); a.add_argument('--groups',type=int,default=1)
    a=sub.add_parser('node'); a.add_argument('index',type=int)
    for name in ('wallets','summary','mint','resume'): sub.add_parser(name)
    for name in ('status','recover'):
        a=sub.add_parser(name); a.add_argument('object')
    a=sub.add_parser('recover-pending'); a.add_argument('object'); a.add_argument('decision');
    a=sub.add_parser('pay'); a.add_argument('--wallet',type=int,required=True); a.add_argument('--to',required=True); a.add_argument('--amount',required=True); a.add_argument('--input')
    a=p.parse_args(argv)
    try:
        x=operate(a.dir,a)
        if x is not None: print(json.dumps(x,indent=2))
    except (ValueError,OSError,KeyError,StopIteration) as e: p.exit(2,f'DSCE lab: {e}\n')
if __name__=='__main__': main()
