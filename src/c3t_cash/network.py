"""Loopback-only authenticated lab RPC; not an internet-facing P2P protocol.
Proofs are self-verifying. Relay storage offers no ordering or freshness guarantee.
"""
import hmac, http.server, os, socket, threading, urllib.request, urllib.error
from pathlib import Path
from .codec import *
from .ledger import Ledger
from .witness import Witness
from .secure import harden_process

METHODS={'enroll':2,'prepare':7,'commit':6,'seal':6,'change':5,'status':5,'recover':4}
# prepare has g,pin,records,body,view,changes,max_epoch (7)
class Peer:
    def __init__(self,url,token,public=None):
        require(type(url) is str and re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',url) and 1<=int(url.rsplit(':',1)[1])<=65535,'lab loopback only'); self.url=url; self.token=token; self.public=public
    def call(self,method,*args):
        b=encode({'method':method,'args':list(args)})
        req=urllib.request.Request(self.url+'/rpc',data=b,headers={'Content-Type':'application/json','X-Lab-Token':self.token})
        # Never route lab credentials through environment proxy settings or redirects.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*a,**kw): return None
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        try:
            with opener.open(req,timeout=8) as r: result=decode(r.read(MAX_WIRE+1))
        except urllib.error.HTTPError as e:
            try: result=decode(e.read(MAX_WIRE+1))
            except Exception: raise Reject(f'HTTP {e.code}') from e
        require(type(result) is dict and result.get('ok') is True,result.get('error','RPC failed') if type(result) is dict else 'RPC failed')
        return result['result']
    def __getattr__(self,name):
        if name in METHODS: return lambda *args:self.call(name,*args)
        raise AttributeError(name)

class ProofStore:
    def __init__(self,path): self.path=Path(path); (self.path/'proofs').mkdir(exist_ok=True,mode=0o700); self.mu=threading.Lock()
    def publish(self,g,pin,records):
        require((self.path/'genesis.pin').read_text().strip()==pin,'unpinned chain'); l=Ledger(g,pin,records)
        obj={'genesis':g,'pin':pin,'records':records}; d=H(obj); path=self.path/'proofs'/f'{d}.json'
        with self.mu:
            if not path.exists():
                require(len(list((self.path/'proofs').glob('*.json')))<128,'relay quota')
                tmp=path.with_suffix('.tmp'); tmp.write_bytes(encode(obj)); os.replace(tmp,path)
        return {'digest':d,'records':len(l.records),'state':'VERIFIED_PREFIX'}
    def fetch(self,d):
        require(hexstr(d,32),'digest'); p=self.path/'proofs'/f'{d}.json'; require(p.exists(),'unknown proof'); obj=decode(p.read_bytes()); require(H(obj)==d,'corrupt proof'); return obj

class LabServer(http.server.ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=16
    def __init__(self,addr,handler,token,backend):
        self.token=token; self.backend=backend; self.slots=threading.BoundedSemaphore(8); super().__init__(addr,handler)
    def process_request(self,request,address):
        if not self.slots.acquire(False): self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.slots.release(); raise
    def process_request_thread(self,*args):
        try: super().process_request_thread(*args)
        finally: self.slots.release()
class Handler(http.server.BaseHTTPRequestHandler):
    def setup(self): self.request.settimeout(10); super().setup()
    def log_message(self,*a): pass
    def reply(self,status,data):
        b=encode(data); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        try:
            require(self.path=='/rpc' and hmac.compare_digest(self.headers.get('X-Lab-Token',''),self.server.token),'unauthorized')
            n=self.headers.get('Content-Length',''); require(n.isascii() and n.isdigit() and len(n)<=8 and 0<int(n)<=MAX_WIRE,'length'); require(not self.headers.get('Transfer-Encoding'),'transfer encoding')
            b=self.rfile.read(int(n)); require(len(b)==int(n),'truncated'); x=decode(b); require(fields(x,'method args') and type(x['args']) is list and type(x['method']) is str,'RPC shape')
            m,a=x['method'],x['args']; be=self.server.backend
            if m=='identity' and isinstance(be,Witness) and not a: result=be.public
            elif isinstance(be,Witness) and m in METHODS and len(a)==METHODS[m]: result=getattr(be,m)(*a)
            elif isinstance(be,ProofStore) and m=='publish' and len(a)==3: result=be.publish(*a)
            elif isinstance(be,ProofStore) and m=='fetch' and len(a)==1: result=be.fetch(*a)
            else: raise Reject('unsupported RPC')
            self.reply(200,{'ok':True,'result':result})
        except (ValueError,TypeError,KeyError,IndexError,OSError) as e:
            try: self.reply(400,{'ok':False,'error':str(e)[:250] if isinstance(e,Reject) else 'invalid request'})
            except OSError: pass
        except Exception:
            try: self.reply(500,{'ok':False,'error':'internal failure; no automatic recovery'})
            except OSError: pass

def serve(path,port,relay=False):
    p=Path(path); harden_process(); token=(p/'rpc.token').read_text().strip(); require(hexstr(token,32),'invalid token')
    backend=ProofStore(p) if relay else Witness(p)
    server=LabServer(('127.0.0.1',port),Handler,token,backend)
    print(encode({'port':server.server_address[1],'role':'relay' if relay else 'witness','public':None if relay else backend.public}).decode(),flush=True)
    try: server.serve_forever()
    finally:
        server.server_close()
        if not relay: backend.close()
