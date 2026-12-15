"""Durable, fail-closed witness. One process per DB, no key regeneration.
A lost unsealed RAM key is an availability failure, not a reason to reset locks.
This PBFT-inspired view-change implementation needs independent formal review.
"""
import os, sqlite3, threading, time
from pathlib import Path
from contextlib import contextmanager
from .codec import *
from .ledger import *
from .secure import SealKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MAX_KEYS=256

def init_identity(path):
    p=Path(path); p.mkdir(parents=True,exist_ok=True,mode=0o700)
    k=Ed25519PrivateKey.generate()
    fd=os.open(p/'identity.key',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f: f.write(k.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())); f.flush(); os.fsync(f.fileno())
    return pub(k)

def lock_dir(path):
    import fcntl
    f=open(path/'process.lock','a+b')
    try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError: f.close(); raise Reject('witness directory already in use')
    return f

def change_msg(chain,obj,view,prepared): return msg('view-change',chain,obj,view,prepared)
def new_view_ok(changes,state,chain,view,value):
    if view==0: return changes=={}
    if type(changes) is not dict or not Q<=len(changes)<=N: return False
    prepared=[]
    for i,c in changes.items():
        if i not in tuple(str(j) for j in range(N)) or not fields(c,'prepared sig'): return False
        p=c['prepared']
        if not verify(state['roster'][int(i)],change_msg(chain,state['id'],view,p),c['sig']): return False
        if p is not None:
            if not qc_ok(p,state,chain,'prepare') or p['view']>=view: return False
            prepared.append(p)
    if not prepared: return True
    highest=max(p['view'] for p in prepared)
    return {p['value'] for p in prepared if p['view']==highest}=={value}

class Witness:
    def __init__(self,path, *, fault=None, clock=time.time):
        self.path=Path(path); self._lock=lock_dir(self.path); self.mu=threading.RLock()
        p=self.path/'identity.key'; require((p.stat().st_mode&0o077)==0,'identity key permissions')
        self.identity=Ed25519PrivateKey.from_private_bytes(p.read_bytes()); self.public=pub(self.identity)
        self.db=sqlite3.connect(self.path/'state.sqlite3',isolation_level=None,check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL'); self.db.execute('PRAGMA busy_timeout=5000')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS enrolled(id TEXT PRIMARY KEY, scope TEXT NOT NULL, pub TEXT UNIQUE NOT NULL, attest TEXT NOT NULL, pop TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS instances(id TEXT PRIMARY KEY, view INTEGER NOT NULL, votes TEXT NOT NULL, prepared TEXT, sealed_value TEXT, sealed_sig TEXT, commit_qc TEXT, released INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);''')
        # Existing development databases are migrated without changing old votes.
        if 'commit_qc' not in {r[1] for r in self.db.execute('PRAGMA table_info(instances)')}:
            self.db.execute('ALTER TABLE instances ADD COLUMN commit_qc TEXT')
        self.keys={}; self.fault=fault; self.clock=clock
        # A previous process may have crashed after persisting a seal. No private seal key
        # is reloaded; this cache is releasable only under the documented RAM-loss assumption.
        self.db.execute('UPDATE instances SET released=1 WHERE sealed_sig IS NOT NULL AND released=0')
    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try: yield; self.db.execute('COMMIT')
        except BaseException: self.db.execute('ROLLBACK'); raise
    def close(self):
        with self.mu:
            for k in self.keys.values(): k.destroy()
            self.keys.clear(); self.db.close(); self._lock.close()
    def enroll(self,scope,obj):
        require(hexstr(scope,32) and hexstr(obj,32),'enroll scope')
        with self.mu:
            old=self.db.execute('SELECT scope,pub,attest,pop FROM enrolled WHERE id=?',(obj,)).fetchone()
            if old:
                require(old[0]==scope,'conflicting scope'); require(obj in self.keys and self.keys[obj].alive,'enrolled key retired/lost; cannot regenerate')
                return {'key':old[1],'sig':old[2],'pop':old[3]}
            require(len(self.keys)<MAX_KEYS,'live key quota')
            k=SealKey(scope,obj); s=sign(self.identity,enroll_msg(scope,obj,k.public)); pop=k.sign(enroll_pop(scope,obj,k.public))
            try:
                with self.tx(): self.db.execute('INSERT INTO enrolled VALUES(?,?,?,?,?)',(obj,scope,k.public,s,pop)); self.db.execute("INSERT INTO instances(id,view,votes) VALUES(?,0,'{}')",(obj,))
            except BaseException: k.destroy(); raise
            self.keys[obj]=k; return {'key':k.public,'sig':s,'pop':pop}
    def _row(self,obj):
        r=self.db.execute('SELECT view,votes,prepared,sealed_value,sealed_sig,released,commit_qc FROM instances WHERE id=?',(obj,)).fetchone(); require(r is not None,'not enrolled')
        return {'view':r[0],'votes':decode(r[1].encode()),'prepared':decode(r[2].encode()) if r[2] else None,'value':r[3],'sig':r[4],'released':bool(r[5]),'commit':decode(r[6].encode()) if r[6] else None}
    def _state(self,g,pin,records,obj):
        require(hexstr(obj,32),'invalid instance id')
        # pin configured locally once; callers cannot select a different network.
        local=(self.path/'genesis.pin').read_text().strip(); require(local==pin,'unpinned chain')
        l=Ledger(g,pin,records); require(obj in l.unspent,'not unspent'); state=l.unspent[obj]
        require(self.public in state['roster'],'not a witness for this object')
        idx=state['roster'].index(self.public)
        r=self.db.execute('SELECT pub FROM enrolled WHERE id=?',(obj,)).fetchone(); require(r is not None and r[0]==state['seals'][idx],'seal not enrolled for this state')
        return l,state,str(idx)
    def _body(self,g,pin,records,body,max_epoch):
        require(type(body) is dict and type(body.get('core')) is dict,'body')
        l,s,i=self._state(g,pin,records,body['core'].get('input'))
        l.inspect(body)
        if body['core'].get('kind')=='mint':
            # Lab-only operator-supplied bound. Never infer real time from requester in mainnet.
            require(integer(max_epoch) and s['epoch']<=max_epoch,'emission bound')
            base=g['base']; require(self.clock()>=base['start_unix']+s['epoch']*base['round_seconds'],'local clock: emission not due')
        return s,i,decision(body)
    def prepare(self,g,pin,records,body,view,changes,max_epoch):
        with self.mu:
            state,i,v=self._body(g,pin,records,body,max_epoch); obj=state['id']; r=self._row(obj)
            require(integer(view,0,2**31-1) and view==r['view'] and new_view_ok(changes,state,pin,view,v),'invalid view')
            require(r['value'] is None or r['value']==v,'already sealed other value')
            require(obj in self.keys and self.keys[obj].alive,'seal key unavailable')
            prior=r['votes'].get(str(view)); require(prior is None or prior==v,'already prepared conflicting value')
            r['votes'][str(view)]=v
            with self.tx(): self.db.execute('UPDATE instances SET votes=? WHERE id=?',(encode(r['votes']).decode(),obj))
            return {'slot':i,'sig':sign(self.identity,vote_msg(pin,obj,'prepare',view,v))}
    def commit(self,g,pin,records,body,qc,max_epoch):
        with self.mu:
            state,i,v=self._body(g,pin,records,body,max_epoch); obj=state['id']; r=self._row(obj)
            require(qc_ok(qc,state,pin,'prepare',v) and qc['view']==r['view'],'invalid prepare QC')
            require(r['value'] is None or r['value']==v,'already sealed other value')
            require(obj in self.keys and self.keys[obj].alive,'seal key unavailable')
            require(r['prepared'] is None or r['prepared']['view']<qc['view'] or r['prepared']['value']==v,'conflicting prepared lock')
            with self.tx(): self.db.execute('UPDATE instances SET prepared=? WHERE id=?',(encode(qc).decode(),obj))
            return {'slot':i,'sig':sign(self.identity,vote_msg(pin,obj,'commit',qc['view'],v))}
    def change(self,g,pin,records,obj,view):
        with self.mu:
            _,state,i=self._state(g,pin,records,obj); r=self._row(obj)
            require(integer(view,1,2**31-1) and view>=r['view'],'non-monotone view')
            require(r['value'] is None and obj in self.keys and self.keys[obj].alive,'retired/lost state')
            with self.tx(): self.db.execute('UPDATE instances SET view=? WHERE id=?',(view,obj))
            # Prepared can change only by accepting a QC in current view. An idempotent
            # same-view change must not disclose a same-view QC as a previous-view lock.
            require(r['prepared'] is None or r['prepared']['view']<view,'already prepared in this view')
            return {'slot':i,'prepared':r['prepared'],'sig':sign(self.identity,change_msg(pin,obj,view,r['prepared']))}
    def seal(self,g,pin,records,body,qc,max_epoch):
        with self.mu:
            state,i,v=self._body(g,pin,records,body,max_epoch); obj=state['id']; r=self._row(obj)
            require(qc_ok(qc,state,pin,'commit',v),'invalid commit QC')
            if r['sig']:
                require(r['value']==v,'already sealed other value')
                # In-process exception after staging: finish erasure before release.
                if obj in self.keys:
                    self.keys[obj].destroy(); del self.keys[obj]
                if not r['released']:
                    with self.tx(): self.db.execute('UPDATE instances SET released=1 WHERE id=?',(obj,))
                return {'slot':i,'sig':r['sig']}
            require(obj in self.keys and self.keys[obj].alive,'seal key unavailable')
            key=self.keys[obj]; sig=key.sign(seal_msg(pin,obj,v))
            if self.fault: self.fault('before_stage')
            with self.tx(): self.db.execute('UPDATE instances SET sealed_value=?,sealed_sig=?,commit_qc=?,released=0 WHERE id=?',(v,sig,encode(qc).decode(),obj))
            if self.fault: self.fault('after_stage')
            key.destroy(); del self.keys[obj]
            if self.fault: self.fault('after_wipe')
            with self.tx(): self.db.execute('UPDATE instances SET released=1 WHERE id=?',(obj,))
            if self.fault: self.fault('after_release')
            return {'slot':i,'sig':sig}
    def recover(self,g,pin,records,obj):
        with self.mu:
            _,state,i=self._state(g,pin,records,obj); r=self._row(obj)
            require(r['commit'] is not None and qc_ok(r['commit'],state,pin,'commit',r['value']),'no durable commit proof')
            return {'commit':r['commit']}
    def status(self,g,pin,records,obj,nonce):
        with self.mu:
            _,state,i=self._state(g,pin,records,obj); r=self._row(obj)
            require(hexstr(nonce,32) and r['value'] is None and obj in self.keys and self.keys[obj].alive,'no live key')
            return {'slot':i,'sig':self.keys[obj].sign(status_msg(pin,obj,nonce))}
