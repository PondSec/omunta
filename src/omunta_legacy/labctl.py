"""Manual, local-only lab controller. NOT an internet wallet or production operator.
The controller can be replaced; witness signatures alone determine receipt validity.
"""
import argparse, os, re, secrets, time
from pathlib import Path
from .codec import *
from .policy import ATOMS
from .ledger import Ledger, decision
from .client import build_genesis, make_core, make_body, finalize, recover, fresh
from .network import Peer, serve
from .witness import init_identity, lock_dir
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def atomic(path,data,private=True):
    p=Path(path); tmp=p.with_name('.'+p.name+'.'+secrets.token_hex(8))
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600 if private else 0o644)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
        fd=os.open(p.parent,os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
    finally: tmp.unlink(missing_ok=True)

def read(path): return decode(Path(path).read_bytes())
def save(path,data): atomic(path,encode(data))
def atoms(s):
    require(type(s) is str and re.fullmatch(r'[0-9]{1,10}(\.[0-9]{1,8})?',s),'amount: decimal with up to 8 places')
    whole,_,part=s.partition('.'); n=int(whole)*ATOMS+int(part.ljust(8,'0') or '0'); require(integer(n,1),'invalid amount'); return n

def init(root,port,anchor_root=None):
    require(integer(port,1024,65526),'base port out of range')
    if anchor_root is not None:
        from .continuity import provision, private_dir
        anchor_root=Path(anchor_root).resolve(); r=root.resolve()
        require(anchor_root!=r and r not in anchor_root.parents and anchor_root not in r.parents,'anchor root and lab root must be disjoint')
        anchor_root.mkdir(mode=0o700,parents=True,exist_ok=False); private_dir(anchor_root)
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    for i in range(10):
        p=root/f'node{i}'; p.mkdir(mode=0o700)
        if i<7:
            ident=init_identity(p) if anchor_root is None else provision(p,anchor_root/f'node{i}')['identity']
            atomic(p/'identity.pub',(ident+'\n').encode(),private=False)
        atomic(p/'rpc.token',(secrets.token_hex(32)+'\n').encode())
    for i in range(7):
        k=Ed25519PrivateKey.generate(); atomic(root/f'wallet{i}.key',k.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption()))
    save(root/'lab.json',{'base_port':port,'network':'research-only','seal_backend':'volatile' if anchor_root is None else 'software-reference'})
    return {'directory':str(root),'witnesses':7,'relays':3,'ports':list(range(port,port+10)),'seal_backend':'volatile' if anchor_root is None else 'software-reference','warning':'Test wallet keys are plaintext lab secrets; do not reuse.'}

def wallet(root,i): return Ed25519PrivateKey.from_private_bytes((root/f'wallet{i}.key').read_bytes())
def get_peers(root):
    cfg=read(root/'lab.json'); out=[]
    for i in range(10):
        p=root/f'node{i}'; peer=Peer(f'http://127.0.0.1:{cfg["base_port"]+i}',(p/'rpc.token').read_text().strip())
        if i<7:
            # Local configured identity, NOT arbitrary remote self-report.
            peer.public=(p/'identity.pub').read_text().strip(); require(hexstr(peer.public,32),'invalid pinned identity')
        out.append(peer)
    return out

def pins(root,chain):
    for i in range(10):
        p=root/f'node{i}'/'genesis.pin'
        if p.exists(): require(p.read_text().strip()==chain,'refusing to overwrite genesis pin')
        else: atomic(p,(chain+'\n').encode())

def get_state(root):
    x=read(root/'proof.json'); pin=(root/'genesis.pin').read_text().strip(); require(x['pin']==pin,'controller pin mismatch')
    return x,Ledger(x['genesis'],pin,x['records'])

def finish(root,x,record):
    v=decision(record['body']); existing=[r for r in x['records'] if decision(r['body'])==v]
    if not existing:
        Ledger(x['genesis'],x['pin'],x['records']+[record]); x['records'].append(record); save(root/'proof.json',x)
    (root/'pending.json').unlink(missing_ok=True)
    return {'state':'FINALIZED','decision':v,'records':len(x['records'])}

def submit(root,x,body,peers,max_epoch):
    require(not (root/'pending.json').exists(),'pending proposal; recover first, do not create a conflicting one')
    save(root/'pending.json',{'body':body,'max_epoch':max_epoch})
    return finish(root,x,finalize(x['genesis'],x['records'],body,peers,max_epoch=max_epoch))

def operate(root,a):
    if a.cmd=='init': return init(root,a.base_port,getattr(a,'anchor_root',None))
    if a.cmd=='node':
        require(integer(a.index,0,9),'node index'); cfg=read(root/'lab.json'); serve(root/f'node{a.index}',cfg['base_port']+a.index,a.index>=7); return None
    if a.cmd=='wallets': return [{'index':i,'public':pub(wallet(root,i))} for i in range(7)]
    lock=lock_dir(root)
    try:
        peers=get_peers(root); ws=peers[:7]
        if a.cmd=='genesis':
            if (root/'proof.json').exists():
                x,l=get_state(root); pins(root,x['pin']); return {'pin':x['pin'],'records':len(l.records)}
            require(not (root/'genesis.pin').exists(),'existing pin without proof; manual recovery required')
            # Genesis ceremony requires every configured witness to respond.
            g=build_genesis(ws,[pub(wallet(root,i)) for i in range(7)],start_unix=int(time.time())); pin=H(g)
            atomic(root/'genesis.pin',(pin+'\n').encode()); save(root/'proof.json',{'genesis':g,'pin':pin,'records':[]}); pins(root,pin)
            return {'pin':pin,'total_atoms':0,'state':'VERIFIED_PREFIX'}
        x,l=get_state(root); g=x['genesis']; records=x['records']
        if a.cmd=='summary':
            return {'state':'VERIFIED_PREFIX','pin':x['pin'],'records':len(records),'total_atoms':l.total,'reuse_warnings':sorted(l.reuse_warnings),'unspent':list(l.unspent.values())}
        if a.cmd=='status': return fresh(g,records,a.object,ws)
        if a.cmd=='publish': return [p.call('publish',g,x['pin'],records) for p in peers[7:]]
        if a.cmd=='recover':
            p=read(root/'pending.json'); body=p['body']; v=decision(body)
            for r in records:
                if decision(r['body'])==v: return finish(root,x,r)
            # Only retry this exact original proposal; no silent lock reset.
            try: r=recover(g,records,body,ws,p['max_epoch'])
            except Reject: r=finalize(g,records,body,ws,max_epoch=p['max_epoch'])
            return finish(root,x,r)
        require(not (root/'pending.json').exists(),'pending proposal; recover first')
        if a.cmd=='mint':
            s=next((x for x in l.unspent.values() if x['kind']=='mint'),None); require(s is not None,'no mint state')
            b=g['base']; require(time.time()>=b['start_unix']+s['epoch']*b['round_seconds'],'round not due')
            return submit(root,x,make_body(g,s,make_core(g,s,'mint'),ws),ws,s['epoch'])
        if a.cmd=='pay':
            require(integer(a.wallet,0,6) and hexstr(a.to,32),'wallet or destination'); n=atoms(a.amount); key=wallet(root,a.wallet); owner=pub(key)
            candidates=[s for s in l.unspent.values() if s['kind']=='coin' and s['owner']==owner and s['units']>=n and (a.input is None or s['id']==a.input)]
            require(candidates,'no sufficient single input; merge is not implemented'); s=min(candidates,key=lambda s:s['units']); outs=[{'owner':a.to,'units':n}]
            if n<s['units']: outs.append({'owner':owner,'units':s['units']-n})
            return submit(root,x,make_body(g,s,make_core(g,s,'spend',outs),ws,key),ws,0)
        raise Reject('unknown command')
    finally: lock.close()

def main(argv=None):
    p=argparse.ArgumentParser(prog='omunta-lab',description=__doc__); p.add_argument('--dir',required=True,type=Path); sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('init'); q.add_argument('--base-port',type=int,default=17300); q.add_argument('--anchor-root',type=Path,help='Enable durable software reference backend; separate trusted storage required')
    q=sub.add_parser('node'); q.add_argument('index',type=int)
    for name in ['genesis','mint','recover','wallets','summary','publish']: sub.add_parser(name)
    q=sub.add_parser('status'); q.add_argument('object')
    q=sub.add_parser('pay'); q.add_argument('--wallet',required=True,type=int); q.add_argument('--to',required=True); q.add_argument('--amount',required=True); q.add_argument('--input')
    a=p.parse_args(argv)
    try:
        result=operate(a.dir,a)
        if result is not None: print(json.dumps(result,indent=2))
    except (ValueError,OSError,KeyError,StopIteration) as e: p.exit(2,f'lab: {e}\n')

if __name__=='__main__': main()
