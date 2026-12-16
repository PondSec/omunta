"""Per-object, persistent 3-phase BFT register; authenticated new-view proofs.
Inspired by Basic HotStuff/PBFT, not a proof of full HotStuff or an Internet pacemaker.
Safety assumes <= f Byzantine identities per historical roster and intact honest state.
No signing service is exposed by the public relay mesh.
"""
import copy, hashlib
import os, sqlite3, threading, time, secrets
from contextlib import contextmanager
from pathlib import Path
from . import pq, v12_admission
from .codec import encode, decode, fields, integer, hexstr, require, Reject, MAX_WIRE
from .v11_ledger import (dm,digest,quorum,value,qc_ok,sigs_ok,vote_msg,view_msg,ready_msg,
                         validate_genesis,validate_body,check_core,due,Ledger,merge,MAX_VIEW,MAX_RECORDS,HistoricalConflict)
from .witness import lock_dir

ERRORS=(ValueError,TypeError,KeyError,AttributeError,IndexError,OSError,TimeoutError)
SYNC_BATCH=16
PAGE_BUDGET=MAX_WIRE-128*1024
SCHEMA='''CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE instances(obj TEXT PRIMARY KEY, view INTEGER NOT NULL, report BLOB NOT NULL, high BLOB, high_body BLOB, locked BLOB);
CREATE TABLE votes(obj TEXT NOT NULL, view INTEGER NOT NULL, phase TEXT NOT NULL, value TEXT NOT NULL, sig TEXT NOT NULL, evidence BLOB NOT NULL, PRIMARY KEY(obj,view,phase));
CREATE TABLE known(obj TEXT PRIMARY KEY, record BLOB NOT NULL);'''

def high_ref(qc): return None if qc is None else {'view':qc['view'],'value':qc['value']}
def ref_id(ref): return digest(dm('high-reference',ref))
def mkqc(phase,view,v,sigs): return {'phase':phase,'view':view,'value':v,'sigs':sigs}

def check_changes(changes,state,pin,view):
    """Returns highest certified prepare reference; must be carried by proposal."""
    require(fields(changes,'reports proofs') and integer(view,0,MAX_VIEW),'new-view fields'); keys=state['config']['roster']; reports=changes['reports']; proofs=changes['proofs']; slots={str(j) for j in range(len(keys))}
    require(type(reports) is dict and quorum(len(keys))<=len(reports)<=len(keys) and type(proofs) is dict and len(proofs)<=len(reports),'new-view quorum')
    checked={}; highest=None
    for i,r in reports.items():
        require(i in slots and fields(r,'high sig'),'invalid report')
        h=r['high']; require(pq.verify(keys[int(i)],view_msg(pin,state['id'],view,h),r['sig']),'invalid view signature')
        if h is None: continue
        require(fields(h,'view value') and integer(h['view'],0,view-1) and hexstr(h['value'],64),'invalid historical prepare reference')
        k=ref_id(h)
        if k not in checked:
            q=proofs.get(k); require(qc_ok(q,state,pin,'prepare',h['value']) and q['view']==h['view'],'invalid high QC'); checked[k]=h
        if highest is None or h['view']>highest['view']: highest=h
        elif h['view']==highest['view']: require(h['value']==highest['value'],'conflicting high QCs')
    require(set(proofs)==set(checked),'unused new-view evidence')
    return highest

def provision(path,pin,secret):
    require(hexstr(pin,64),'pin'); p=Path(path); p.mkdir(mode=0o700,parents=True,exist_ok=False); public=pq.public_key(secret)
    for name,data in [('identity.key',secret),('genesis.pin',pin.encode('ascii'))]:
        fd=os.open(p/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
    fd=os.open(p/'state.sqlite3',os.O_RDWR|os.O_CREAT|os.O_EXCL,0o600); os.close(fd)
    db=sqlite3.connect(p/'state.sqlite3')
    try:
        db.execute('PRAGMA synchronous=FULL'); db.executescript(SCHEMA)
        db.executemany('INSERT INTO meta VALUES (?,?)',[('pin',pin),('public',public)]); db.commit()
    finally: db.close()
    fd=os.open(p,os.O_RDONLY); os.fsync(fd); os.close(fd)
    return public

class Guardian:
    def __init__(self,path,g,pin,*,clock=time.time,fault=None,admission=None):
        validate_genesis(g,pin); self.path=Path(path); self.g=g; self.pin=pin; self.clock=clock; self.fault=fault
        # Operator admission policy can reject any rotation, but cannot prove that keys are independent.
        self.admission=admission if admission is not None else (lambda state,core: v12_admission.is_enabled(g))
        self.mu=threading.RLock(); self.db=None; self._lock=None
        try:
            self._lock=lock_dir(self.path)
            for name in ('identity.key','state.sqlite3','genesis.pin'):
                p=self.path/name; require(p.is_file() and not p.is_symlink() and (p.stat().st_mode&0o077)==0,'missing/insecure guardian storage')
            require((self.path/'genesis.pin').read_text()==pin,'guardian pin')
            self.secret=(self.path/'identity.key').read_bytes(); self.public=pq.public_key(self.secret)
            self.db=sqlite3.connect((self.path/'state.sqlite3').resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,check_same_thread=False)
            self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL'); self.db.execute('PRAGMA busy_timeout=5000')
            meta=dict(self.db.execute('SELECT k,v FROM meta')); self.quarantined=meta.pop('quarantine',None) is not None
            require(meta=={'pin':pin,'public':self.public},'guardian storage identity')
            self.db.execute('SELECT obj FROM instances LIMIT 1'); self.db.execute('SELECT obj FROM votes LIMIT 1'); self.db.execute('SELECT obj FROM known LIMIT 1')
        except BaseException: self.close(); raise
    def close(self):
        with self.mu:
            if self.db is not None: self.db.close(); self.db=None
            if self._lock is not None: self._lock.close(); self._lock=None
    def _fault(self,point):
        if self.fault: self.fault(point)
    @contextmanager
    def tx(self):
        require(not self.quarantined,'CONFLICT: guardian quarantined')
        self.db.execute('BEGIN IMMEDIATE')
        try: yield; self.db.execute('COMMIT')
        except BaseException as e:
            if self.db.in_transaction: self.db.execute('ROLLBACK')
            if isinstance(e,HistoricalConflict):
                self.quarantined=True; self.db.execute("INSERT OR REPLACE INTO meta VALUES('quarantine','certified-history-conflict')")
            raise
    def _local(self):
        # Reuse only the exact, already verified prefix. No remote inventory
        # can populate this cache. A rollback, rewrite or changed genesis
        # forces validation from scratch, including every historical QC.
        rows = [r[0] for r in self.db.execute('SELECT record FROM known ORDER BY rowid')]
        hashes = tuple(hashlib.sha3_256(raw).digest() for raw in rows)
        genesis = hashlib.sha3_256(encode(self.g)).digest()
        old = getattr(self, '_verified_prefix', None)
        if old and old[0] == (self.pin, genesis) and hashes[:len(old[1])] == old[1]:
            ledger = copy.deepcopy(old[2])
            for raw in rows[len(old[1]):]:
                ledger.apply(decode(raw))
        else:
            ledger = Ledger(self.g, self.pin, [decode(raw) for raw in rows])
        self._verified_prefix = ((self.pin, genesis), hashes, copy.deepcopy(ledger))
        return ledger
    def _sync(self,records):
        local=self._local()
        if not records: return local
        l=merge(local,records)
        for r in l.records:
            obj=r['body']['core']['input']; self.db.execute('INSERT OR IGNORE INTO known VALUES (?,?)',(obj,encode(r)))
        return l
    def _state(self,records,obj):
        require(hexstr(obj,64),'invalid object'); l=self._sync(records); require(obj in l.unspent,'missing or finalized input'); s=l.unspent[obj]; keys=s['config']['roster']; require(self.public in keys,'not member of current object roster'); return s,str(keys.index(self.public)),l
    def _check(self,s,b,l):
        validate_body(self.g,self.pin,s,b,registry=l.registry); due(self.g,s,b,self.clock())
        if b['core']['kind']=='rotate': require(self.admission(s,b['core']),'operator rotation policy rejects candidate')
        return value(b['core'])
    def _row(self,obj):
        r=self.db.execute('SELECT view,report,high,high_body,locked FROM instances WHERE obj=?',(obj,)).fetchone()
        require(r is not None,'new-view required'); return (r[0],decode(r[1]),*(None if x is None else decode(x) for x in r[2:]))
    def new_view(self,records,obj,view):
        require(integer(view,0,MAX_VIEW),'view bound')
        with self.mu:
            with self.tx():
                s,i,l=self._state(records,obj); row=self.db.execute('SELECT view,report,high,high_body FROM instances WHERE obj=?',(obj,)).fetchone()
                if row is not None and row[0]==view: report=decode(row[1])
                else:
                    require(row is None or view>row[0],'view rollback'); high=None if row is None or row[2] is None else decode(row[2]); b=None if row is None or row[3] is None else decode(row[3]); h=high_ref(high)
                    require(h is None or h['view']<view,'high proof must predate view')
                    report={'slot':i,'high':h,'proof':high,'body':b,'sig':pq.sign(self.secret,view_msg(self.pin,obj,view,h))}
                    if row is None: self.db.execute('INSERT INTO instances VALUES (?,?,?,NULL,NULL,NULL)',(obj,view,encode(report)))
                    else: self.db.execute('UPDATE instances SET view=?,report=? WHERE obj=?',(view,encode(report),obj))
                self._fault('new_view_before_commit')
            self._fault('new_view_after_commit'); return report
    def _vote(self,obj,i,view,phase,v,evidence):
        old=self.db.execute('SELECT value,sig FROM votes WHERE obj=? AND view=? AND phase=?',(obj,view,phase)).fetchone()
        if old is not None:
            require(old[0]==v,'conflicting vote in same view'); sig=old[1]
        else:
            sig=pq.sign(self.secret,vote_msg(self.pin,obj,phase,view,v)); self.db.execute('INSERT INTO votes VALUES (?,?,?,?,?,?)',(obj,view,phase,v,sig,encode(evidence)))
        return {'slot':i,'sig':sig}
    def prepare(self,records,b,view,changes):
        obj=b['core']['input']
        with self.mu:
            with self.tx():
                s,i,l=self._state(records,obj); v=self._check(s,b,l); current,_,_,_,locked=self._row(obj); require(current==view,'wrong current view')
                high=check_changes(changes,s,self.pin,view); require(high is None or high['value']==v,'proposal ignores highest certified value')
                require(locked is None or locked['value']==v or (high is not None and high['view']>locked['view']),'unsafe proposal for local lock')
                result=self._vote(obj,i,view,'prepare',v,{'body':b}); self._fault('prepare_before_commit')
            self._fault('prepare_after_commit'); return result
    def _store_high(self,obj,old,q,b):
        require(old is None or q['view']>=old['view'],'high QC rollback')
        require(old is None or q['view']!=old['view'] or q['value']==old['value'],'conflicting prepare QC')
        self.db.execute('UPDATE instances SET high=?,high_body=? WHERE obj=?',(encode(q),encode(b),obj))
    def precommit(self,records,b,prepared):
        obj=b['core']['input']
        with self.mu:
            with self.tx():
                s,i,l=self._state(records,obj); v=self._check(s,b,l); current,_,high,_,locked=self._row(obj)
                require(qc_ok(prepared,s,self.pin,'prepare',v) and prepared['view']==current,'invalid prepare QC/current view')
                require(locked is None or locked['value']==v or current>locked['view'],'local lock conflict')
                self._store_high(obj,high,prepared,b); result=self._vote(obj,i,current,'precommit',v,{'body':b,'prepare':prepared}); self._fault('precommit_before_commit')
            self._fault('precommit_after_commit'); return result
    def commit(self,records,b,prepared,precommitted):
        obj=b['core']['input']
        with self.mu:
            with self.tx():
                s,i,l=self._state(records,obj); v=self._check(s,b,l); current,_,high,_,locked=self._row(obj)
                require(qc_ok(prepared,s,self.pin,'prepare',v) and qc_ok(precommitted,s,self.pin,'precommit',v) and prepared['view']==precommitted['view']==current,'invalid commit justification')
                require(locked is None or locked['value']==v or current>locked['view'],'local lock conflict')
                self._store_high(obj,high,prepared,b); self.db.execute('UPDATE instances SET locked=? WHERE obj=?',(encode(high_ref(precommitted)),obj))
                result=self._vote(obj,i,current,'commit',v,{'body':b,'prepare':prepared,'precommit':precommitted}); self._fault('commit_before_commit')
            self._fault('commit_after_commit'); return result
    def ready(self,records,core):
        # Readiness is an informed statement about this exact handoff, not authority to spend.
        with self.mu:
            with self.tx():
                l=self._sync(records); obj=core.get('input'); require(obj in l.unspent,'missing handoff parent'); s=l.unspent[obj]; check_core(self.g,self.pin,s,core,registry=l.registry)
                require(core['kind']=='rotate' and self.admission(s,core),'rotation policy'); keys=core['next']['roster']; require(self.public in keys,'not a successor member')
                return {'slot':str(keys.index(self.public)),'sig':pq.sign(self.secret,ready_msg(self.pin,obj,value(core)))}
    def observe(self,records,r):
        with self.mu:
            with self.tx():
                l=self._sync(records); obj=r['body']['core']['input']; v=value(r['body']['core'])
                if obj in l.consumed:
                    idx=next(i for i,x in enumerate(l.records) if x['body']['core']['input']==obj)
                    Ledger(self.g,self.pin,l.records[:idx]).apply(r)
                    if l.consumed[obj]!=v: raise HistoricalConflict('CONFLICT: two valid receipts')
                    return True
                l.apply(r); self.db.execute('INSERT INTO known VALUES (?,?)',(obj,encode(r))); self._fault('observe_before_commit')
            self._fault('observe_after_commit'); return True
    def ingest(self,records):
        """Append a bounded, independently validated delta. Never trust a remote tip."""
        require(type(records) is list and 1<=len(records)<=SYNC_BATCH,'ingest batch bound')
        require(len(encode(records))<=PAGE_BUDGET,'ingest byte bound')
        with self.mu:
            with self.tx():
                l=self._local(); added=0
                for r in records:
                    require(fields(r,'body commit') and fields(r['body'],'core owner_sig ready') and type(r['body']['core']) is dict,'receipt fields')
                    obj=r['body']['core'].get('input'); require(hexstr(obj,64),'receipt input'); v=value(r['body']['core'])
                    if obj in l.consumed:
                        if l.consumed[obj]==v: continue # known proof remains immutable
                        idx=next(i for i,x in enumerate(l.records) if x['body']['core']['input']==obj)
                        Ledger(self.g,self.pin,l.records[:idx]).apply(r)
                        raise HistoricalConflict('CONFLICT: two valid receipts')
                    l.apply(r); self.db.execute('INSERT INTO known VALUES (?,?)',(obj,encode(r))); added+=1
            return added
    def inventory(self):
        with self.mu:
            l=self._local()
            return [[r['body']['core']['input'],value(r['body']['core'])] for r in l.records]
    def history_page(self,offset,limit):
        require(integer(offset,0,MAX_RECORDS) and integer(limit,1,SYNC_BATCH),'history page bound')
        with self.mu:
            rows=self.db.execute('SELECT record FROM known ORDER BY rowid LIMIT ? OFFSET ?',(limit,offset))
            return self._bounded_page(rows)
    @staticmethod
    def _bounded_page(rows):
        result=[]; size=2
        for row in rows:
            item=decode(row[0]); n=len(row[0])+1
            require(n<=PAGE_BUDGET-2,'single receipt exceeds page budget')
            if size+n>PAGE_BUDGET: break
            result.append(item); size+=n
        return result
    def archive_final(self,obj):
        require(hexstr(obj,64),'archive input')
        with self.mu:
            row=self.db.execute('SELECT record FROM known WHERE obj=?',(obj,)).fetchone()
            return None if row is None else decode(row[0])
    def archive_page(self,obj,offset,limit):
        require(hexstr(obj,64) and integer(offset,0,64) and integer(limit,1,SYNC_BATCH),'archive page bound')
        with self.mu:
            rows=self.db.execute("SELECT view,value,sig,evidence FROM votes WHERE obj=? AND phase='commit' ORDER BY view DESC LIMIT ? OFFSET ?",(obj,min(limit,64-offset),offset))
            return self._bounded_page((encode({'view':v,'value':value0,'sig':sig,'evidence':decode(ev)}),) for v,value0,sig,ev in rows)
    def quiet(self,records,obj,challenge):
        # Conservative fresh status, NOT an authorization, payment finality or
        # promise of future unspent state. A hidden earlier commit leaves votes.
        require(hexstr(challenge,32),'status challenge')
        with self.mu:
            with self.tx():
                s,i,l=self._state(records,obj)
                require(self.db.execute('SELECT 1 FROM votes WHERE obj=? LIMIT 1',(obj,)).fetchone() is None,'pending or committed vote')
                return {'slot':i,'sig':pq.sign(self.secret,quiet_msg(self.pin,obj,challenge))}
    def archive(self,obj):
        require(hexstr(obj,64),'archive input')
        with self.mu:
            r=self.db.execute('SELECT record FROM known WHERE obj=?',(obj,)).fetchone(); final=None if r is None else decode(r[0]); votes=[]
            for view,v,sig,ev in self.db.execute("SELECT view,value,sig,evidence FROM votes WHERE obj=? AND phase='commit' ORDER BY view DESC LIMIT 64",(obj,)):
                votes.append({'view':view,'value':v,'sig':sig,'evidence':decode(ev)})
            return {'final':final,'votes':votes}
    def history(self):
        with self.mu: return self._local().records

def _collect(peers,keys,message,method,*args):
    out={}
    for p in peers:
        try:
            i=str(keys.index(p.public)); r=getattr(p,method)(*args)
            require(fields(r,'slot sig') and r['slot']==i and pq.verify(p.public,message,r['sig']),'bad vote'); out[i]=r['sig']
        except ERRORS: pass
    return out

def readiness(l,core,peers):
    s=l.unspent[core['input']]; check_core(l.g,l.pin,s,core,registry=l.registry); require(core['kind']=='rotate','rotation required'); keys=core['next']['roster']
    sigs=_collect(peers,keys,ready_msg(l.pin,s['id'],value(core)),'ready',l.records,core)
    require(sigs_ok(sigs,keys,ready_msg(l.pin,s['id'],value(core))),'no successor readiness quorum'); return sigs

def collect_changes(l,obj,view,peers):
    s=l.unspent[obj]; keys=s['config']['roster']; reports={}; proofs={}; bodies={}
    for p in peers:
        try:
            i=str(keys.index(p.public)); r=p.new_view(l.records,obj,view)
            require(fields(r,'slot high proof body sig') and r['slot']==i and pq.verify(p.public,view_msg(l.pin,obj,view,r['high']),r['sig']),'bad new-view')
            h=r['high']; q=r['proof']; b=r['body']
            if h is None: require(q is None and b is None,'unexpected proof')
            else:
                require(fields(h,'view value') and integer(h['view'],0,view-1) and qc_ok(q,s,l.pin,'prepare',h['value']) and high_ref(q)==h,'bad high certificate')
                validate_body(l.g,l.pin,s,b,registry=l.registry); require(value(b['core'])==h['value'],'missing prepared body'); proofs.setdefault(ref_id(h),q); bodies[h['value']]=b
            reports[i]={'high':h,'sig':r['sig']}
        except ERRORS: continue
    changes={'reports':reports,'proofs':proofs}; highest=check_changes(changes,s,l.pin,view)
    return changes,None if highest is None else bodies[highest['value']]

def phase(l,b,view,peers,phase,changes=None,prepared=None,precommitted=None):
    s,_=l.inspect(b); v=value(b['core']); keys=s['config']['roster']; args={'prepare':(l.records,b,view,changes),'precommit':(l.records,b,prepared),'commit':(l.records,b,prepared,precommitted)}[phase]
    sigs=_collect(peers,keys,vote_msg(l.pin,s['id'],phase,view,v),phase,*args); q=mkqc(phase,view,v,sigs)
    require(qc_ok(q,s,l.pin,phase,v),f'no {phase} quorum ({len(sigs)}/{quorum(len(keys))})'); return q

def run_view(l,b,view,peers,*,publish=True):
    obj=b['core']['input']; changes,highest=collect_changes(l,obj,view,peers); selected=b if highest is None else highest
    a=phase(l,selected,view,peers,'prepare',changes=changes); c=phase(l,selected,view,peers,'precommit',prepared=a); d=phase(l,selected,view,peers,'commit',prepared=a,precommitted=c)
    r={'body':selected,'commit':d}; Ledger(l.g,l.pin,l.records,required=l.required).apply(r)
    if publish: disseminate(l,r,peers)
    return r

def disseminate(l,r,peers):
    count=0
    for p in peers:
        try:
            if p.observe(l.records,r) is True: count+=1
        except ERRORS: pass
    return count

def recover(l,obj,peers):
    s=l.unspent[obj]; keys=s['config']['roster']; by={}; final={}
    for p in peers:
        try: i=str(keys.index(p.public)); ar=p.archive(obj); require(fields(ar,'final votes'),'archive')
        except ERRORS: continue
        try:
            r=ar['final']; require(r is not None and r['body']['core']['input']==obj,'wrong archive'); Ledger(l.g,l.pin,l.records,required=l.required).apply(r); final[value(r['body']['core'])]=r
        except ERRORS: pass
        if type(ar['votes']) is not list: continue
        for x in ar['votes'][:64]:
            try:
                require(fields(x,'view value sig evidence') and integer(x['view'],0,MAX_VIEW),'archive vote'); e=x['evidence']; require(fields(e,'body prepare precommit'),'archive evidence'); b=e['body']; validate_body(l.g,l.pin,s,b,registry=l.registry); v=value(b['core']); view=x['view']
                require(v==x['value'] and qc_ok(e['prepare'],s,l.pin,'prepare',v) and qc_ok(e['precommit'],s,l.pin,'precommit',v) and e['prepare']['view']==e['precommit']['view']==view and pq.verify(p.public,vote_msg(l.pin,obj,'commit',view,v),x['sig']),'invalid archive evidence')
                z=by.setdefault((view,v),{'body':b,'sigs':{}}); z['sigs'][i]=x['sig']
            except ERRORS: continue
    for (view,v),x in by.items():
        q=mkqc('commit',view,v,x['sigs'])
        if qc_ok(q,s,l.pin,'commit',v): final.setdefault(v,{'body':x['body'],'commit':q})
    require(len(final)<=1,'CONFLICT: two final certificates'); require(final,'no recoverable commit'); return next(iter(final.values()))

def progress(l,b,peers,*,first_view=0,max_views=8):
    """Local bounded recovery driver, not a fully autonomous network pacemaker."""
    obj=b['core']['input']; require(integer(first_view,0,MAX_VIEW) and integer(max_views,1,128),'view budget')
    for v in range(first_view,min(MAX_VIEW+1,first_view+max_views)):
        try:
            r=recover(l,obj,peers)
        except Reject as e:
            if 'CONFLICT' in str(e): raise
        else: disseminate(l,r,peers); return r
        try: return run_view(l,b,v,peers)
        except Reject as e:
            if 'CONFLICT' in str(e): raise
    raise Reject('no progress within view budget; no threshold reduction')


def quiet_msg(pin,obj,challenge): return dm('fresh-quiet-status',pin,obj,challenge)

def quiet_ok(l,obj,challenge,sigs):
    return hexstr(challenge,32) and obj in l.unspent and sigs_ok(sigs,l.unspent[obj]['config']['roster'],quiet_msg(l.pin,obj,challenge))

def collect_quiet(l,obj,peers,challenge=None):
    challenge=secrets.token_hex(32) if challenge is None else challenge; require(hexstr(challenge,32) and obj in l.unspent,'status query'); l.assert_checkpoint()
    keys=l.unspent[obj]['config']['roster']; sigs=_collect(peers,keys,quiet_msg(l.pin,obj,challenge),'quiet',l.records,obj,challenge)
    require(quiet_ok(l,obj,challenge,sigs),'no fresh quiet quorum; state uncertain'); return {'challenge':challenge,'sigs':sigs}
