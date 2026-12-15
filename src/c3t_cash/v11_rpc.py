"""Controlled-LAN Guardian RPC. Explicit operator/driver keys, signed requests.
No signing endpoint on the open relay mesh. NOT public Internet hardening, no TLS.
"""
import ipaddress, secrets, socket, socketserver, threading
from . import pq
from .codec import fields, require, hexstr, integer, encode, Reject
from .v11_ledger import dm, digest, value, MAX_RECORDS
from .v11_mesh import receive, send_frame, endpoint_ok
from .v11_bft import ERRORS, SYNC_BATCH, PAGE_BUDGET

METHODS={'new_view':3,'prepare':4,'precommit':3,'commit':4,'ready':2,'observe':2,'archive':1,'history':0,'quiet':3,'inventory':0,'history_page':2,'ingest':1,'archive_final':1,'archive_page':3}
MAX_CONNECTIONS=8

def request_message(pin,nonce,method,args): return dm('guardian-rpc-request',pin,nonce,method,digest(args))
def response_message(pin,nonce,method,args,ok,result): return dm('guardian-rpc-response',pin,nonce,method,digest(args),ok,digest(result))

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        s=self.server; self.request.settimeout(3)
        try:
            require(any(ipaddress.IPv4Address(self.client_address[0]) in n for n in s.nets),'peer ACL')
            r=receive(self.request); require(fields(r,'chain nonce sender method args sig') and r['chain']==s.guardian.pin and hexstr(r['nonce'],32),'RPC envelope')
            op=r['method']; args=r['args']; require(type(op) is str and op in METHODS and type(args) is list and len(args)==METHODS[op] and r['sender'] in s.clients,'RPC policy')
            require(pq.verify(r['sender'],request_message(s.guardian.pin,r['nonce'],op,args),r['sig']),'invalid driver signature')
            # Requests are idempotent at the durable protocol layer; rate limits and
            # monotone view management for mutually hostile clients remain research.
            try: result=getattr(s.guardian,op)(*args); ok=True
            except ERRORS as e: ok=False; result='CONFLICT: certified history' if 'CONFLICT' in str(e) else 'guardian rejected request'
            out={'nonce':r['nonce'],'ok':ok,'result':result,'sig':pq.sign(s.guardian.secret,response_message(s.guardian.pin,r['nonce'],op,args,ok,result))}; send_frame(self.request,out)
        except ERRORS: pass

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=False
    def __init__(self,address,guardian,clients,allow=('127.0.0.0/8',)):
        self.guardian=guardian; self.clients=frozenset(clients); self.nets=tuple(ipaddress.IPv4Network(x) for x in allow)
        require(self.clients and len(self.clients)<=64 and all(pq.valid_public(x) for x in self.clients),'explicit client keys required')
        require(endpoint_ok(address[0],address[1] or 1,self.nets),'bind ACL'); self.slots=threading.BoundedSemaphore(MAX_CONNECTIONS); super().__init__(address,Handler)
    def process_request(self,request,address):
        if not self.slots.acquire(False): self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.slots.release(); raise
    def process_request_thread(self,request,address):
        try: super().process_request_thread(request,address)
        finally: self.slots.release()

class RemoteGuardian:
    def __init__(self,address,public,pin,driver_secret,*,allow=('127.0.0.0/8',)):
        require(endpoint_ok(*address,tuple(ipaddress.IPv4Network(x) for x in allow)) and pq.valid_public(public) and hexstr(pin,64),'remote config'); self.address=address; self.public=public; self.pin=pin; self.secret=driver_secret; self.sender=pq.public_key(driver_secret)
    def call(self,op,*args):
        require(op in METHODS and len(args)==METHODS[op],'RPC method'); args=list(args); n=secrets.token_hex(32)
        req={'chain':self.pin,'nonce':n,'sender':self.sender,'method':op,'args':args,'sig':pq.sign(self.secret,request_message(self.pin,n,op,args))}
        with socket.create_connection(self.address,timeout=2) as s: s.settimeout(3); send_frame(s,req); r=receive(s)
        require(fields(r,'nonce ok result sig') and r['nonce']==n and type(r['ok']) is bool and pq.verify(self.public,response_message(self.pin,n,op,args,r['ok'],r['result']),r['sig']),'RPC response signature')
        require(r['ok'],r['result'] if type(r['result']) is str else 'remote error'); return r['result']
    def __getattr__(self,op):
        if op not in METHODS: raise AttributeError(op)
        return lambda *a:self.call(op,*a)


class PagedRemoteGuardian(RemoteGuardian):
    """Controlled-LAN v12 driver: sync signed receipt deltas within frame bounds.

    The remote inventory is a hint, NOT a proof of valid state. Every ingested
    receipt is verified by the receiving Guardian. No state can be discarded
    or unlocked by this synchronization protocol.
    """
    HISTORY_OPS={'new_view','prepare','precommit','commit','ready','observe','quiet'}

    def _raw(self,op,*args): return super().call(op,*args)

    def _inventory(self):
        items=self._raw('inventory'); require(type(items) is list and len(items)<=MAX_RECORDS,'inventory bound')
        seen=set()
        for item in items:
            require(type(item) is list and len(item)==2 and all(hexstr(x,64) for x in item) and item[0] not in seen,'inventory item')
            seen.add(item[0])
        return items

    def sync_history(self,records):
        require(type(records) in (list,tuple) and len(records)<=MAX_RECORDS,'history bound')
        if not records: return
        known=dict(self._inventory()); batch=[]; size=2
        def flush():
            if batch:
                count=self._raw('ingest',batch); require(integer(count,0,len(batch)),'invalid ingest response')
        for r in records:
            core=r['body']['core']; obj=core['input']; v=value(core)
            if known.get(obj)==v: continue
            n=len(encode(r))+1; require(n<=PAGE_BUDGET-2,'single receipt exceeds page budget')
            if len(batch)>=SYNC_BATCH or size+n>PAGE_BUDGET: flush(); batch=[]; size=2
            batch.append(r); size+=n
        flush()

    def call(self,op,*args):
        if op in self.HISTORY_OPS:
            require(len(args)==METHODS[op],'RPC method'); self.sync_history(args[0]); args=([],*args[1:])
        if op=='history': return self.history()
        if op=='archive': return self.archive(*args)
        return self._raw(op,*args)

    def history(self):
        items=self._inventory(); records=[]
        while len(records)<len(items):
            offset=len(records); limit=min(SYNC_BATCH,len(items)-offset); page=self._raw('history_page',offset,limit)
            require(type(page) is list and 1<=len(page)<=limit,'incomplete history page')
            for i,r in enumerate(page):
                core=r['body']['core']; require([core['input'],value(core)]==items[offset+i],'history inventory changed')
            records.extend(page)
        return records

    def archive(self,obj):
        final=self._raw('archive_final',obj); votes=[]
        while len(votes)<64:
            limit=min(SYNC_BATCH,64-len(votes)); page=self._raw('archive_page',obj,len(votes),limit)
            require(type(page) is list and len(page)<=limit,'archive page bound')
            if not page: break
            votes.extend(page)
        return {'final':final,'votes':votes}
