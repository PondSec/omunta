"""Proof-carrying gossip for PoEA. Loopback-only TCP research service.

Every relayed accusation is independently verified against a known pinned
parent. A relay identity is never authority; no trust in remote inventory.
Local quarantine affects signing, not verification of historic certificates.
"""
import socket
import socketserver
import sqlite3
import threading
import time
from . import poea
from .codec import fields, hexstr, integer, require, encode, decode, Reject
from .v11_mesh import receive, send_frame

MAX_OBSERVED=4096
MAX_FETCH=16
MAX_PEERS=32
PER_PEER_FETCH=4
ERRORS=(ValueError,TypeError,KeyError,AttributeError,IndexError,OSError,TimeoutError,RecursionError)


class EvidencePool:
    def verify_proof(self, proof): return poea.verify_evidence(self.ledger,proof)

    def check_vote(self, step, proposal, vote): return poea.checked_vote(self.ledger,step,proposal,vote)

    def accepted_keys(self): return set(self.ledger.state.policy.index)

    def inventory_limit(self): return poea.MAX_GUARDIANS

    def __init__(self,path,ledger):
        self.ledger=ledger; self.mu=threading.RLock()
        self.db=sqlite3.connect(path,isolation_level=None,check_same_thread=False)
        self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS proofs(k TEXT PRIMARY KEY,proof BLOB NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS observed(step INTEGER,k TEXT,entry BLOB NOT NULL,PRIMARY KEY(step,k))')
        try:
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('chain',?)",(ledger.pin,))
            require(dict(self.db.execute('SELECT k,v FROM meta'))=={'chain':ledger.pin},'pool chain mismatch')
            require(self.db.execute('SELECT COUNT(*) FROM proofs').fetchone()[0]<=self.inventory_limit(),'pool limit')
            require(self.db.execute('SELECT COUNT(*) FROM observed').fetchone()[0]<=MAX_OBSERVED,'observer limit')
            for k,raw in self.db.execute('SELECT k,proof FROM proofs'):
                require(self.verify_proof(decode(raw))[0]==k,'stored proof mismatch')
            for step,k,raw in self.db.execute('SELECT step,k,entry FROM observed'):
                x=decode(raw); require(fields(x,'proposal vote') and x['vote']['key']==k,'stored vote mismatch')
                self.check_vote(step,x['proposal'],x['vote'])
        except BaseException:
            self.db.close(); raise

    def close(self):
        with self.mu: self.db.close()

    def add(self,proof,expected=None):
        # Never accept remote claims of already-verified status.
        key,_=self.verify_proof(proof)
        require(expected is None or expected==key,'inventory/proof mismatch')
        with self.mu:
            return bool(self.db.execute('INSERT OR IGNORE INTO proofs VALUES (?,?)',(key,encode(proof))).rowcount)

    def observe(self,step,proposal,vote):
        self.check_vote(step,proposal,vote); key=vote['key']
        with self.mu:
            row=self.db.execute('SELECT entry FROM observed WHERE step=? AND k=?',(step,key)).fetchone()
            if row is not None:
                old=decode(row[0])
                if old['proposal']==proposal: return False
                return self.add(poea.evidence(step,old['proposal'],old['vote'],proposal,vote))
            if self.db.execute('SELECT COUNT(*) FROM observed').fetchone()[0]>=MAX_OBSERVED: raise Reject('observer full; explicit proofs still accepted')
            self.db.execute('INSERT INTO observed VALUES (?,?,?)',(step,key,encode({'proposal':proposal,'vote':vote})))
            return False

    def inventory(self):
        with self.mu: return [r[0] for r in self.db.execute('SELECT k FROM proofs ORDER BY k')]

    def get(self,key):
        require(hexstr(key,32),'proof key format')
        with self.mu:
            row=self.db.execute('SELECT proof FROM proofs WHERE k=?',(key,)).fetchone()
            if row is None: return None
            proof=decode(row[0]); require(self.verify_proof(proof)[0]==key,'stored proof mismatch')
            return proof

    def pending(self):
        return [self.get(k) for k in self.inventory() if self.ledger.authorized(k)]

    def quarantined(self,key):
        # This is local evidence-based policy, not a consensus membership update.
        if key in self.ledger.book.banned: return True
        return self.get(key) is not None


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            r=receive(self.request); pool=self.server.pool
            require(fields(r,'chain op key') and r['chain']==pool.ledger.pin,'gossip envelope')
            if r['op']=='inventory':
                require(r['key'] is None,'inventory args'); result=pool.inventory()
            elif r['op']=='get': result=pool.get(r['key'])
            elif r['op']=='status' and self.server.store is not None:
                require(r['key'] is None,'status args'); st=self.server.store
                with st.mu: result={'step':st.ledger.state.step,'head':st.ledger.state.head,'frozen':st.ledger.frozen}
            elif r['op']=='head' and self.server.store is not None:
                st=self.server.store; require(integer(r['key']),'head index')
                with st.mu:
                    x=st.ledger.parents.get(r['key']); result=None if x is None else x.head
            elif r['op']=='record' and self.server.store is not None:
                result=self.server.store.get(r['key'])
            else: raise Reject('unsupported gossip operation')
            send_frame(self.request,{'result':result})
        except ERRORS: pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True
    def __init__(self,pool,port=0,store=None):
        self.pool=pool; self.store=store; self.slots=threading.BoundedSemaphore(8)
        super().__init__(('127.0.0.1',port),Handler)
    def process_request(self,request,address):
        if not self.slots.acquire(False): self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.slots.release(); raise
    def process_request_thread(self,request,address):
        try: super().process_request_thread(request,address)
        finally: self.slots.release()


class Gossip:
    def __init__(self,pool,port=0,store=None,clock=time.time):
        require(store is None or store.ledger is pool.ledger,'store/pool mismatch')
        self.pool=pool; self.store=store; self.clock=clock; self.server=Server(pool,port,store); self.address=self.server.server_address
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.05},daemon=True); self.thread.start()
        self.stop=threading.Event(); self.worker=None; self.cursor=0

    def close(self):
        self.stop.set()
        if self.worker is not None: self.worker.join()
        self.server.shutdown(); self.server.server_close(); self.thread.join()

    def request(self,endpoint,op,key=None):
        require(type(endpoint) is tuple and len(endpoint)==2 and endpoint[0]=='127.0.0.1' and type(endpoint[1]) is int and 0<endpoint[1]<=65535,'loopback only')
        with socket.create_connection(endpoint,timeout=1) as sock:
            sock.settimeout(3); send_frame(sock,{'chain':self.pool.ledger.pin,'op':op,'key':key}); r=receive(sock)
        require(fields(r,'result'),'gossip response'); return r['result']

    def sync_once(self,peers):
        require(type(peers) in (tuple,list) and len(peers)<=MAX_PEERS,'peer bound')
        count=0; remaining=MAX_FETCH
        peers=list(peers)
        if peers:
            offset=self.cursor%len(peers); peers=peers[offset:]+peers[:offset]; self.cursor+=1
        for endpoint in peers:
            if self.stop.is_set() or not remaining: break
            try:
                inv=self.request(endpoint,'inventory')
                require(type(inv) is list and len(inv)<=self.pool.inventory_limit() and all(hexstr(k,32) for k in inv),'inventory bound')
                known=set(self.pool.inventory()); eligible=self.pool.accepted_keys()
                budget=PER_PEER_FETCH
                for key in sorted((set(inv)&eligible)-known):
                    if not remaining or not budget or self.stop.is_set(): break
                    remaining-=1; budget-=1
                    try:
                        proof=self.request(endpoint,'get',key)
                        if proof is not None: count+=int(self.pool.add(proof,expected=key))
                    except ERRORS: continue
            except ERRORS: continue
        return count

    def sync_records(self,peers):
        """Pull bounded, fully verified record deltas. Remote head hashes are
        hints only. A valid conflicting record freezes; an assertion cannot.
        Concurrent calls on the same local store should be serialized by caller.
        """
        require(self.store is not None and type(peers) in (tuple,list) and len(peers)<=MAX_PEERS,'record sync settings')
        count=0; remaining=8; st=self.store
        for endpoint in peers:
            if st.ledger.frozen or not remaining or self.stop.is_set(): break
            try:
                status=self.request(endpoint,'status')
                require(fields(status,'step head frozen') and integer(status['step']) and hexstr(status['head'],32) and type(status['frozen']) is bool,'status hint')
                local=st.ledger.state.step; common=min(local,status['step'])
                if common:
                    remote_head=self.request(endpoint,'head',common)
                    if remote_head!=st.ledger.parents[common].head:
                        # Search earliest different prefix; only the full record
                        # at that index can establish a conflict, not this hint.
                        lo=0; hi=common
                        while hi-lo>1:
                            mid=(lo+hi)//2
                            if self.request(endpoint,'head',mid)==st.ledger.parents[mid].head: lo=mid
                            else: hi=mid
                        r=self.request(endpoint,'record',hi-1)
                        require(r is not None and r['step']==hi-1,'conflict record mismatch')
                        st.add(r,now=int(self.clock())); continue
                if status['frozen']: continue
                while remaining and st.ledger.state.step<status['step'] and not st.ledger.frozen:
                    step=st.ledger.state.step; r=self.request(endpoint,'record',step); remaining-=1
                    require(r is not None and r['step']==step,'record mismatch')
                    count+=int(st.add(r,now=int(self.clock())))
            except ERRORS: continue
        return count

    def start_polling(self,peers,interval=.5):
        require(self.worker is None and type(interval) in (float,int) and .05<=interval<=60,'polling settings')
        peers=tuple(peers); require(len(peers)<=MAX_PEERS,'peer bound')
        def loop():
            while not self.stop.is_set():
                if self.store is not None: self.sync_records(peers)
                self.sync_once(peers); self.stop.wait(interval)
        self.worker=threading.Thread(target=loop,daemon=True); self.worker.start()
