"""Fail-closed witness; optional anchored durable software seal backend.
One process per DB and anchor; no regeneration of published keys.
This PBFT-inspired view-change implementation needs independent formal review.
"""
import os, sqlite3, threading, time
from pathlib import Path
from contextlib import contextmanager
from .codec import *
from .ledger import *
from .secure import SealKey
from .continuity import CONFIG, FileAnchor, SoftwareVault, digest_db, read_private, private_dir, open_private
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

MAX_KEYS=256
WITNESS_SCHEMA = 'CREATE TABLE IF NOT EXISTS enrolled(id TEXT PRIMARY KEY, scope TEXT NOT NULL, pub TEXT UNIQUE NOT NULL, attest TEXT NOT NULL, pop TEXT NOT NULL);\n                CREATE TABLE IF NOT EXISTS instances(id TEXT PRIMARY KEY, view INTEGER NOT NULL, votes TEXT NOT NULL, prepared TEXT, sealed_value TEXT, sealed_sig TEXT, commit_qc TEXT, released INTEGER NOT NULL DEFAULT 0);\n                CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);'

def init_identity(path):
    p=Path(path); p.mkdir(parents=True,exist_ok=True,mode=0o700)
    require(not any((p/name).exists() or (p/name).is_symlink() for name in (CONFIG,'state.sqlite3','genesis.pin')),'identity initialization requires fresh witness directory')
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
        self.anchor=None; self.vault=None; self.db=None; self.keys={}; self.fault=fault; self.clock=clock; self.poisoned=False
        try:
            p=self.path/'identity.key'
            config=self.path/CONFIG; durable=config.exists() or config.is_symlink()
            if durable:
                private_dir(self.path)
                c=decode(read_private(config)); require(fields(c,'mode anchor_dir id') and c['mode']=='software-reference' and hexstr(c['id'],32) and type(c['anchor_dir']) is str,'invalid durable configuration')
                ap=Path(c['anchor_dir']); require(ap.is_absolute() and self.path.resolve()!=ap.resolve() and self.path.resolve() not in ap.resolve().parents and ap.resolve() not in self.path.resolve().parents,'anchor and DB must be disjoint')
                private_dir(ap); self.identity=Ed25519PrivateKey.from_private_bytes(read_private(ap/'identity.key')); self.public=pub(self.identity)
                self.anchor=FileAnchor(ap,self.public,c['id']); self.vault=SoftwareVault(ap/'vault',c['id'])
                # Never create a missing database or reinitialize a missing anchor.
                dp=self.path/'state.sqlite3'
                for file in (dp,dp.with_name(dp.name+'-wal'),dp.with_name(dp.name+'-shm')):
                    if file==dp or file.exists() or file.is_symlink():
                        fd=open_private(file); os.close(fd)
                self.db=sqlite3.connect(dp.resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,check_same_thread=False)
            else:
                require(p.is_file() and (p.stat().st_mode&0o077)==0,'legacy identity missing or insecure; no durable fallback')
                self.identity=Ed25519PrivateKey.from_private_bytes(p.read_bytes()); self.public=pub(self.identity)
                self.db=sqlite3.connect(self.path/'state.sqlite3',isolation_level=None,check_same_thread=False)
            self.db.execute('PRAGMA trusted_schema=OFF')
            self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL'); self.db.execute('PRAGMA busy_timeout=5000')
            if durable:
                require(self.db.execute('SELECT v FROM meta WHERE k=?',('durable_anchor',)).fetchone()==(c['id'],) and self.db.execute('SELECT v FROM meta WHERE k=?',('durable_identity',)).fetchone()==(self.public,),'durable database identity mismatch')
                self.anchor.reconcile(digest_db(self.db))
                # Only a verified state may drive destructive recovery.
                self.vault.cleanup_orphans({r[0] for r in self.db.execute('SELECT pub FROM enrolled')})
                for obj,public,released in self.db.execute('SELECT enrolled.id,enrolled.pub,instances.released FROM enrolled JOIN instances USING(id) WHERE instances.sealed_sig IS NOT NULL').fetchall():
                    if not released or self.vault.exists(public): self._retire(obj,public)
                    if not released:
                        with self.tx(): self.db.execute('UPDATE instances SET released=1 WHERE id=?',(obj,))
            else:
                # A deleted configuration must not silently downgrade an existing durable DB.
                require(not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='durable_keys'").fetchone(),'durable configuration missing; refusing legacy fallback')
                self.db.executescript(WITNESS_SCHEMA)
                require(not self.db.execute("SELECT 1 FROM meta WHERE k='durable_anchor'").fetchone(),'durable configuration missing')
                if 'commit_qc' not in {r[1] for r in self.db.execute('PRAGMA table_info(instances)')}:
                    self.db.execute('ALTER TABLE instances ADD COLUMN commit_qc TEXT')
                # Legacy RAM backend only: documented assumption that process exit loses keys.
                self.db.execute('UPDATE instances SET released=1 WHERE sealed_sig IS NOT NULL AND released=0')
        except BaseException:
            self.close(); raise
    def _check(self):
        require(not self.poisoned,'security state uncertain; restart and reconcile')
        if self.anchor:
            try: self.anchor.check(digest_db(self.db))
            except BaseException:
                self.poisoned=True; raise
    def _fault(self,point):
        if self.fault: self.fault(point)
    @contextmanager
    def tx(self):
        self._check(); self.db.execute('BEGIN IMMEDIATE'); anchoring=False
        try:
            old=digest_db(self.db) if self.anchor else None
            yield
            if self.anchor:
                new=digest_db(self.db)
                anchoring=True
                changed=self.anchor.begin(old,new)
                if changed: self._fault('anchor_pending')
            self.db.execute('COMMIT')
            if self.anchor and changed:
                self._fault('anchor_db_committed'); self.anchor.finish(new); self._fault('anchor_finalized')
        except BaseException:
            if self.db.in_transaction: self.db.execute('ROLLBACK')
            if anchoring: self.poisoned=True
            raise
    def close(self):
        with self.mu:
            try:
                for k in self.keys.values(): k.destroy()
            finally:
                self.keys.clear()
                if self.db is not None: self.db.close(); self.db=None
                if self.anchor: self.anchor.close(); self.anchor=None
                if self._lock is not None: self._lock.close(); self._lock=None
    def _key(self,obj):
        self._check()
        if obj in self.keys and self.keys[obj].alive: return self.keys[obj]
        if self.vault:
            row=self.db.execute('SELECT scope,pub,capsule FROM enrolled JOIN durable_keys USING(id) JOIN instances USING(id) WHERE enrolled.id=? AND instances.sealed_sig IS NULL',(obj,)).fetchone()
            require(row is not None,'seal key retired/lost; cannot regenerate')
            try: self.keys[obj]=self.vault.load(row[0],obj,row[1],row[2])
            except FileNotFoundError as e: raise Reject('seal wrapping key missing; cannot regenerate') from e
            return self.keys[obj]
        raise Reject('seal key unavailable')
    def _retire(self,obj,public=None):
        if obj in self.keys:
            self.keys[obj].destroy(); del self.keys[obj]
        if self.vault:
            if public is None:
                row=self.db.execute('SELECT pub FROM enrolled WHERE id=?',(obj,)).fetchone(); require(row is not None,'unknown retirement key'); public=row[0]
            self.vault.retire(public,fault=self.fault)
    def enroll(self,scope,obj):
        require(hexstr(scope,32) and hexstr(obj,32),'enroll scope')
        with self.mu:
            self._check(); old=self.db.execute('SELECT scope,pub,attest,pop FROM enrolled WHERE id=?',(obj,)).fetchone()
            if old:
                require(old[0]==scope,'conflicting scope'); self._key(obj)
                return {'key':old[1],'sig':old[2],'pop':old[3]}
            count=self.db.execute('SELECT count(*) FROM durable_keys').fetchone()[0] if self.vault else len(self.keys)
            require(count<MAX_KEYS,'live key quota')
            if self.vault: k,capsule=self.vault.create(scope,obj)
            else: k=SealKey(scope,obj); capsule=None
            try:
                s=sign(self.identity,enroll_msg(scope,obj,k.public)); pop=k.sign(enroll_pop(scope,obj,k.public))
                if self.vault: self._fault('enroll_key_created')
                with self.tx():
                    self.db.execute('INSERT INTO enrolled VALUES(?,?,?,?,?)',(obj,scope,k.public,s,pop)); self.db.execute("INSERT INTO instances(id,view,votes) VALUES(?,0,'{}')",(obj,))
                    if self.vault: self.db.execute('INSERT INTO durable_keys VALUES(?,?)',(obj,capsule))
            except BaseException:
                k.destroy()
                # Do not delete the file if the DB commit may already have succeeded.
                # The verified restart reconciles and cleans uncommitted orphan keys.
                raise
            self.keys[obj]=k; return {'key':k.public,'sig':s,'pop':pop}
    def _row(self,obj):
        self._check(); r=self.db.execute('SELECT view,votes,prepared,sealed_value,sealed_sig,released,commit_qc FROM instances WHERE id=?',(obj,)).fetchone(); require(r is not None,'not enrolled')
        return {'view':r[0],'votes':decode(r[1].encode()),'prepared':decode(r[2].encode()) if r[2] else None,'value':r[3],'sig':r[4],'released':bool(r[5]),'commit':decode(r[6].encode()) if r[6] else None}
    def _state(self,g,pin,records,obj):
        require(hexstr(obj,32),'invalid instance id')
        # pin configured locally once; callers cannot select a different network.
        self._check(); local=(self.path/'genesis.pin').read_text().strip(); require(local==pin,'unpinned chain')
        l=Ledger(g,pin,records); require(obj in l.unspent,'not unspent'); state=l.unspent[obj]
        require(self.public in state['roster'],'not a witness for this object')
        idx=state['roster'].index(self.public)
        r=self.db.execute('SELECT pub FROM enrolled WHERE id=?',(obj,)).fetchone(); require(r is not None and r[0]==state['seals'][idx],'seal not enrolled for this state')
        if self.anchor:
            bound=self.db.execute("SELECT v FROM meta WHERE k='genesis_pin'").fetchone()
            require(bound is None or bound==(pin,),'anchored genesis mismatch')
            if bound is None:
                with self.tx(): self.db.execute("INSERT INTO meta VALUES('genesis_pin',?)",(pin,))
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
            self._key(obj)
            prior=r['votes'].get(str(view)); require(prior is None or prior==v,'already prepared conflicting value')
            r['votes'][str(view)]=v
            with self.tx(): self.db.execute('UPDATE instances SET votes=? WHERE id=?',(encode(r['votes']).decode(),obj))
            return {'slot':i,'sig':sign(self.identity,vote_msg(pin,obj,'prepare',view,v))}
    def commit(self,g,pin,records,body,qc,max_epoch):
        with self.mu:
            state,i,v=self._body(g,pin,records,body,max_epoch); obj=state['id']; r=self._row(obj)
            require(qc_ok(qc,state,pin,'prepare',v) and qc['view']==r['view'],'invalid prepare QC')
            require(r['value'] is None or r['value']==v,'already sealed other value')
            self._key(obj)
            require(r['prepared'] is None or r['prepared']['view']<qc['view'] or r['prepared']['value']==v,'conflicting prepared lock')
            with self.tx(): self.db.execute('UPDATE instances SET prepared=? WHERE id=?',(encode(qc).decode(),obj))
            return {'slot':i,'sig':sign(self.identity,vote_msg(pin,obj,'commit',qc['view'],v))}
    def change(self,g,pin,records,obj,view):
        with self.mu:
            _,state,i=self._state(g,pin,records,obj); r=self._row(obj)
            require(integer(view,1,2**31-1) and view>=r['view'],'non-monotone view')
            require(r['value'] is None,'retired/lost state'); self._key(obj)
            # Validate before making the persistent change.
            require(r['prepared'] is None or r['prepared']['view']<view,'already prepared in this view')
            with self.tx(): self.db.execute('UPDATE instances SET view=? WHERE id=?',(view,obj))
            return {'slot':i,'prepared':r['prepared'],'sig':sign(self.identity,change_msg(pin,obj,view,r['prepared']))}
    def seal(self,g,pin,records,body,qc,max_epoch):
        with self.mu:
            state,i,v=self._body(g,pin,records,body,max_epoch); obj=state['id']; r=self._row(obj)
            require(qc_ok(qc,state,pin,'commit',v),'invalid commit QC')
            if r['sig']:
                require(r['value']==v,'already sealed other value')
                # In-process exception after staging: finish erasure before release.
                self._retire(obj)
                if not r['released']:
                    with self.tx(): self.db.execute('UPDATE instances SET released=1 WHERE id=?',(obj,))
                return {'slot':i,'sig':r['sig']}
            key=self._key(obj); sig=key.sign(seal_msg(pin,obj,v))
            if self.fault: self.fault('before_stage')
            with self.tx():
                self.db.execute('UPDATE instances SET sealed_value=?,sealed_sig=?,commit_qc=?,released=0 WHERE id=?',(v,sig,encode(qc).decode(),obj))
                if self.vault: self.db.execute('DELETE FROM durable_keys WHERE id=?',(obj,))
            if self.fault: self.fault('after_stage')
            self._retire(obj)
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
            require(hexstr(nonce,32) and r['value'] is None,'no live key')
            return {'slot':i,'sig':self._key(obj).sign(status_msg(pin,obj,nonce))}
