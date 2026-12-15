"""Authenticated, autonomous pull-gossip of finalized C3T receipts.
Open relay membership, no remote guardian signing or administrative endpoints.
Loopback by default; explicit IPv4 CIDR allowlist for controlled LAN research.
Not hardened for the public Internet; signatures do not encrypt metadata.
"""
import argparse, ipaddress, json, os, secrets, socket, socketserver, sqlite3, struct, threading, time
from pathlib import Path
from . import pq
from .codec import encode, decode, fields, integer, hexstr, require, Reject, MAX_WIRE
from .v11_ledger import dm,digest,Ledger,value,MAX_RECORDS,validate_genesis,checkpoint_required
from .witness import lock_dir

MAX_PEERS=32
MAX_SEEDS=8
MAX_FETCH=16
MAX_CONN=12
MAX_ADVERTISE=300
ERRORS=(ValueError,TypeError,KeyError,AttributeError,IndexError,OSError,TimeoutError)

def endpoint_ok(host,port,nets):
    if type(host) is not str or not integer(port,1,65535): return False
    try: ip=ipaddress.IPv4Address(host)
    except (ValueError,TypeError): return False
    return not ip.is_unspecified and not ip.is_multicast and str(ip)==host and any(ip in n for n in nets)

def descriptor(pin,public,secret,host,port,now=None):
    d={'chain':pin,'public':public,'host':host,'port':port,'expires':int(time.time() if now is None else now)+MAX_ADVERTISE}
    return {'info':d,'sig':pq.sign(secret,dm('relay-descriptor',digest(d)))}

def desc_ok(d,pin,nets,now=None):
    if not fields(d,'info sig'): return False
    x=d['info']; now=int(time.time() if now is None else now)
    return fields(x,'chain public host port expires') and x['chain']==pin and pq.valid_public(x['public']) and endpoint_ok(x['host'],x['port'],nets) and integer(x['expires'],now,now+MAX_ADVERTISE+15) and pq.verify(x['public'],dm('relay-descriptor',digest(x)),d['sig'])

def send_frame(sock,obj):
    b=encode(obj); sock.sendall(struct.pack('!I',len(b))+b)

def exact(sock,n,deadline):
    buf=bytearray()
    while len(buf)<n:
        remaining=deadline-time.monotonic(); require(remaining>0,'frame deadline'); sock.settimeout(remaining); x=sock.recv(min(65536,n-len(buf)));  require(x,'truncated frame'); buf.extend(x)
    return bytes(buf)

def receive(sock):
    deadline=time.monotonic()+3; n=struct.unpack('!I',exact(sock,4,deadline))[0]; require(0<n<=MAX_WIRE,'frame limit'); return decode(exact(sock,n,deadline))

class RelayStore:
    def __init__(self,path,g,pin,*,manifest=None,anchor=None):
        require((manifest is None)==(anchor is None),'checkpoint manifest and independent pin required together')
        validate_genesis(g,pin); self.g=g; self.pin=pin; self.mu=threading.RLock(); p=Path(path); p.mkdir(mode=0o700,parents=True,exist_ok=True); self._lock=lock_dir(p); self.db=None
        try:
            self.db=sqlite3.connect(p/'relay.sqlite3',isolation_level=None,check_same_thread=False)
            self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL')
            self.db.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)'); self.db.execute('CREATE TABLE IF NOT EXISTS records(obj TEXT PRIMARY KEY, v TEXT NOT NULL, record BLOB NOT NULL)'); self.db.execute('CREATE TABLE IF NOT EXISTS conflicts(obj TEXT PRIMARY KEY, record BLOB NOT NULL)')
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('chain',?)",(pin,)); require(self.db.execute("SELECT v FROM meta WHERE k='chain'").fetchone()==(pin,),'relay genesis mismatch')
            old=dict(self.db.execute("SELECT k,v FROM meta WHERE k IN ('checkpoint','manifest')")); require(not old or set(old)=={'checkpoint','manifest'},'incomplete checkpoint metadata')
            if old:
                require(anchor is None or anchor==old['checkpoint'],'local checkpoint pin mismatch'); anchor=old['checkpoint']; manifest=decode(old['manifest'].encode('ascii'))
            self.anchor=anchor; self.required={} if anchor is None else checkpoint_required(pin,manifest,anchor)
            self.l=Ledger(g,pin,[decode(r[0]) for r in self.db.execute('SELECT record FROM records ORDER BY rowid')],required=self.required)
            if anchor is not None and not old:
                self.db.execute('BEGIN IMMEDIATE')
                try: self.db.executemany('INSERT INTO meta VALUES (?,?)',[('checkpoint',anchor),('manifest',encode(manifest).decode('ascii'))]); self.db.execute('COMMIT')
                except BaseException: self.db.execute('ROLLBACK'); raise
            self.conflict=bool(self.db.execute('SELECT 1 FROM conflicts LIMIT 1').fetchone())
        except BaseException: self.close(); raise
    def close(self):
        with self.mu:
            if self.db is not None: self.db.close(); self.db=None
            if self._lock is not None: self._lock.close(); self._lock=None
    def add(self,r):
        with self.mu:
            require(not self.conflict,'CONFLICT: relay quarantined'); core=r['body']['core']; obj=core['input']; v=value(core)
            require(obj not in self.required or self.required[obj]==v,'conflicts with authenticated checkpoint')
            if obj in self.l.consumed:
                if self.l.consumed[obj]==v: return False # Never replace the locally verified record.
                i=next(i for i,x in enumerate(self.l.records) if x['body']['core']['input']==obj)
                # Verify the alternative against the exact earlier prefix, not a peer's vote count.
                Ledger(self.g,self.pin,self.l.records[:i]).apply(r)
                self.db.execute('INSERT OR IGNORE INTO conflicts VALUES (?,?)',(obj,encode(r))); self.conflict=True
                raise Reject('CONFLICT: two valid receipts; relay quarantined')
            # Validate before commit; never mutate in-memory view on DB failure.
            l=Ledger(self.g,self.pin,self.l.records,required=self.required); l.apply(r)
            self.db.execute('INSERT INTO records VALUES (?,?,?)',(obj,v,encode(r))); self.l=l; return True
    def inventory(self):
        with self.mu: require(not self.conflict,'CONFLICT: relay quarantined'); return [[x['body']['core']['input'],value(x['body']['core'])] for x in self.l.records]
    def get(self,obj):
        require(hexstr(obj,64),'inventory object')
        with self.mu:
            require(not self.conflict,'CONFLICT: relay quarantined'); x=self.db.execute('SELECT record FROM records WHERE obj=?',(obj,)).fetchone(); return None if x is None else decode(x[0])
    def status(self):
        with self.mu:
            status='VERIFIED_PREFIX'
            if self.anchor is not None: status='CHECKPOINT_VERIFIED_PREFIX' if all(self.l.consumed.get(k)==v for k,v in self.required.items()) else 'CHECKPOINT_INCOMPLETE'
            return {'state':'CONFLICT' if self.conflict else status,'records':len(self.l.records),'minted_atoms':self.l.total}

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=False
    def __init__(self,address,mesh): self.mesh=mesh; self.slots=threading.BoundedSemaphore(MAX_CONN); super().__init__(address,Handler)
    def process_request(self,request,address):
        if not self.slots.acquire(False): self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.slots.release(); raise
    def process_request_thread(self,request,address):
        try: super().process_request_thread(request,address)
        finally: self.slots.release()

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        m=self.server.mesh; self.request.settimeout(3)
        try:
            require(any(ipaddress.IPv4Address(self.client_address[0]) in n for n in m.nets),'peer address not allowed'); req=receive(self.request)
            result=m.handle(req,self.client_address[0]); n=req['nonce']; op=req['op']; payload={'nonce':n,'public':m.public,'result':result,'sig':pq.sign(m.secret,dm('relay-response',m.pin,n,op,digest(result)))}; send_frame(self.request,payload)
        except ERRORS: pass # No reflected error details to unauthenticated callers.

class Mesh:
    def __init__(self,path,g,pin,*,host='127.0.0.1',port=0,seeds=(),allow=('127.0.0.0/8',),interval=1.0,secret=None,manifest=None,anchor=None):
        self.pin=pin; self.g=g; self.path=Path(path); self.nets=tuple(ipaddress.IPv4Network(x) for x in allow); require(self.nets and endpoint_ok(host,port or 1,self.nets),'listen address outside explicit allowlist')
        require(len(seeds)<=MAX_SEEDS and all(endpoint_ok(*x,self.nets) for x in seeds),'seed allowlist'); self.seeds=tuple(dict.fromkeys(seeds)); self.host=host; self.interval=interval; self.stop=threading.Event(); self.peer_mu=threading.RLock(); self.peers={}; self.sync_mu=threading.Lock(); self.server=None; self.server_thread=None; self.sync_thread=None
        self.store=RelayStore(self.path,g,pin,manifest=manifest,anchor=anchor)
        try:
            keyfile=self.path/'relay.key'
            if keyfile.exists():
                require(keyfile.is_file() and not keyfile.is_symlink() and (keyfile.stat().st_mode&0o077)==0,'insecure relay key'); self.secret=keyfile.read_bytes(); require(secret is None or secret==self.secret,'relay identity mismatch')
            else:
                self.secret=pq.keypair()[1] if secret is None else secret; fd=os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,'wb') as f: f.write(self.secret); f.flush(); os.fsync(f.fileno())
            self.public=pq.public_key(self.secret); self.server=Server((host,port),self); self.port=self.server.server_address[1]
        except BaseException: self.store.close(); raise
    @property
    def address(self): return self.host,self.port
    def desc(self): return descriptor(self.pin,self.public,self.secret,*self.address)
    def start(self,background=True):
        self.server_thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':0.1},daemon=True); self.server_thread.start()
        if background: self.sync_thread=threading.Thread(target=self._loop,daemon=True); self.sync_thread.start()
        return self
    def close(self):
        self.stop.set()
        if self.sync_thread: self.sync_thread.join(timeout=10)
        if self.server_thread: self.server.shutdown(); self.server_thread.join(timeout=3)
        if self.server: self.server.server_close()
        self.store.close()
    def _learn(self,d):
        if not desc_ok(d,self.pin,self.nets): return False
        x=d['info']; endpoint=(x['host'],x['port']); k=x['public']
        if endpoint==self.address or k==self.public: return False
        with self.peer_mu:
            now=int(time.time()); self.peers={p:v for p,v in self.peers.items() if v['info']['expires']>=now}
            if endpoint not in self.peers and len(self.peers)>=MAX_PEERS: return False
            if endpoint in self.peers and self.peers[endpoint]['info']['public']!=k: return False
            self.peers[endpoint]=d; return True
    def handle(self,req,source):
        require(fields(req,'chain nonce sender op args sig') and req['chain']==self.pin and hexstr(req['nonce'],32),'request envelope')
        d=req['sender']; require(desc_ok(d,self.pin,self.nets) and d['info']['host']==source,'invalid sender descriptor'); op=req['op']; args=req['args']; require(type(op) is str and op in ('hello','inventory','get','status'),'unsupported relay method')
        require(pq.verify(d['info']['public'],dm('relay-request',self.pin,req['nonce'],op,digest(args),digest(d['info'])),req['sig']),'invalid request signature'); self._learn(d)
        if op=='hello':
            require(args==[],'hello arguments')
            with self.peer_mu: return {'self':self.desc(),'peers':list(self.peers.values())[:MAX_PEERS]}
        if op=='inventory': require(args==[],'inventory arguments'); return self.store.inventory()
        if op=='status': require(args==[],'status arguments'); return self.store.status()
        require(type(args) is list and len(args)==1,'get arguments'); return self.store.get(args[0])
    def request(self,endpoint,op,args,expected=None):
        require(endpoint_ok(*endpoint,self.nets),'endpoint allowlist'); n=secrets.token_hex(32); d=self.desc(); req={'chain':self.pin,'nonce':n,'sender':d,'op':op,'args':args,'sig':pq.sign(self.secret,dm('relay-request',self.pin,n,op,digest(args),digest(d['info'])))}
        with socket.create_connection(endpoint,timeout=2,source_address=(self.host,0)) as s: s.settimeout(3); send_frame(s,req); r=receive(s)
        require(fields(r,'nonce public result sig') and r['nonce']==n and (expected is None or expected==r['public']) and pq.verify(r['public'],dm('relay-response',self.pin,n,op,digest(r['result'])),r['sig']),'unauthenticated relay response')
        return r['public'],r['result']
    def sync_once(self):
        if self.stop.is_set(): return 0
        with self.sync_mu:
            if self.store.conflict: return 0
            with self.peer_mu: targets=list(dict.fromkeys(self.seeds+tuple(self.peers)))[:MAX_SEEDS+MAX_PEERS]
            count=0
            for endpoint in targets:
                if self.stop.is_set() or self.store.conflict: break
                try:
                    with self.peer_mu: known=self.peers.get(endpoint)
                    expected=None if known is None else known['info']['public']; p,hello=self.request(endpoint,'hello',[],expected)
                    require(fields(hello,'self peers') and desc_ok(hello['self'],self.pin,self.nets) and hello['self']['info']['public']==p and (hello['self']['info']['host'],hello['self']['info']['port'])==endpoint,'bad hello')
                    self._learn(hello['self']); require(type(hello['peers']) is list and len(hello['peers'])<=MAX_PEERS,'peer list limit')
                    for d in hello['peers']: self._learn(d)
                    _,items=self.request(endpoint,'inventory',[],p); require(type(items) is list and len(items)<=MAX_RECORDS,'inventory limit')
                    with self.store.mu: known=dict(self.store.l.consumed)
                    requested=0; seen=set()
                    for item in items:
                        if not (type(item) is list and len(item)==2 and all(hexstr(x,64) for x in item)): continue
                        obj,v=item
                        if obj in seen or known.get(obj)==v: continue
                        if requested>=MAX_FETCH or self.stop.is_set(): break
                        seen.add(obj); requested+=1
                        try:
                            _,r=self.request(endpoint,'get',[obj],p); require(r is not None and r['body']['core']['input']==obj and value(r['body']['core'])==v,'inventory mismatch'); count+=int(self.store.add(r))
                        except ERRORS:
                            if self.store.conflict: break
                except ERRORS: continue
            return count
    def _loop(self):
        while not self.stop.is_set(): self.sync_once(); self.stop.wait(self.interval)

def main(argv=None):
    p=argparse.ArgumentParser(description='C3T v11 signed relay mesh; controlled research only')
    p.add_argument('--dir',required=True); p.add_argument('--genesis',required=True); p.add_argument('--pin',required=True); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=0); p.add_argument('--seed',action='append',default=[]); p.add_argument('--allow',action='append',default=[]); p.add_argument('--import-record',action='append',default=[])
    p.add_argument('--checkpoint-manifest'); p.add_argument('--checkpoint-pin')
    a=p.parse_args(argv); g=decode(Path(a.genesis).read_bytes()); seeds=[]
    for x in a.seed:
        h,t=x.rsplit(':',1); seeds.append((h,int(t)))
    m=Mesh(a.dir,g,a.pin,host=a.host,port=a.port,seeds=seeds,allow=a.allow or ['127.0.0.0/8'],manifest=None if a.checkpoint_manifest is None else decode(Path(a.checkpoint_manifest).read_bytes()),anchor=a.checkpoint_pin)
    try:
        for f in a.import_record: m.store.add(decode(Path(f).read_bytes()))
        m.start(); print(json.dumps({'address':list(m.address),'public':m.public,'state':m.store.status()}),flush=True)
        while not m.stop.wait(1): pass
    except KeyboardInterrupt: pass
    finally: m.close()
if __name__=='__main__': main()
