"""Ordinary-PC DSCE storage. Faults include arbitrary rollback and cloned keys.
Durable SQLite is crash-safe, NOT a nonrollbackable device. No hidden HSM.
"""
import os, sqlite3, threading, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
from .codec import H, encode, decode, pub, sign, hexstr, require
from .dsce import (Ledger, guard_group, due, decision, auth_msg, lock_msg,
                   read_msg, authorization_ok)
from .witness import lock_dir
from .ledger import MAX_RECORDS

SCHEMA='''CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE votes(obj TEXT PRIMARY KEY, value TEXT NOT NULL, evidence BLOB NOT NULL);
CREATE TABLE finals(obj TEXT PRIMARY KEY, value TEXT NOT NULL, evidence BLOB NOT NULL);'''

def provision(path,pin,role,key=None):
    require(hexstr(pin,32) and role in ('witness','guard'),'invalid provisioning')
    path=Path(path); path.mkdir(mode=0o700,parents=True,exist_ok=False)
    key=Ed25519PrivateKey.generate() if key is None else key
    fd=os.open(path/'identity.key',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f: f.write(key.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())); f.flush(); os.fsync(f.fileno())
    fd=os.open(path/'state.sqlite3',os.O_RDWR|os.O_CREAT|os.O_EXCL,0o600); os.close(fd)
    db=sqlite3.connect(path/'state.sqlite3')
    try:
        db.execute('PRAGMA synchronous=FULL'); db.executescript(SCHEMA)
        db.executemany('INSERT INTO meta VALUES (?,?)',[('pin',pin),('role',role),('public',pub(key))]); db.commit()
    finally: db.close()
    fd=os.open(path,os.O_RDONLY); os.fsync(fd); os.close(fd)
    return pub(key)

class Node:
    def __init__(self,path,*,clock=time.time,fault=None):
        self.path=Path(path); self.mu=threading.RLock(); self.db=None; self._lock=None; self.clock=clock; self.fault=fault
        try:
            self._lock=lock_dir(self.path)
            for name in ('identity.key','state.sqlite3'):
                p=self.path/name; require(p.is_file() and not p.is_symlink() and (p.stat().st_mode&0o077)==0,'missing/insecure DSCE storage; no auto reset')
            self.key=Ed25519PrivateKey.from_private_bytes((self.path/'identity.key').read_bytes()); self.public=pub(self.key)
            self.db=sqlite3.connect((self.path/'state.sqlite3').resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,check_same_thread=False)
            self.db.execute('PRAGMA trusted_schema=OFF'); self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL'); self.db.execute('PRAGMA busy_timeout=5000')
            m=dict(self.db.execute('SELECT k,v FROM meta')); require(set(m)=={'pin','role','public'} and m['public']==self.public and hexstr(m['pin'],32) and m['role'] in ('guard','witness'),'storage identity mismatch')
            self.pin=m['pin']; self.role=m['role']; self.db.execute('SELECT obj,value,evidence FROM votes LIMIT 1'); self.db.execute('SELECT obj,value,evidence FROM finals LIMIT 1')
        except BaseException: self.close(); raise
    def close(self):
        with self.mu:
            if self.db is not None: self.db.close(); self.db=None
            if self._lock is not None: self._lock.close(); self._lock=None
    def _fault(self,point):
        if self.fault: self.fault(point)
    def _ledger(self,g,records): return Ledger(g,self.pin,records)
    def _group(self,g,obj):
        require(self.role=='guard' and self.public in guard_group(g,obj),'not a guard for input'); return str(guard_group(g,obj).index(self.public))
    def _row(self,table,obj):
        # table is an internal constant, never a request parameter.
        r=self.db.execute('SELECT value,evidence FROM '+table+' WHERE obj=?',(obj,)).fetchone()
        return None if r is None else (r[0],decode(r[1]))
    def authorize(self,g,records,body):
        with self.mu:
            l=self._ledger(g,records); require(len(l.records)<MAX_RECORDS,'history bound'); s,_=l.inspect(body); require(self.role=='witness' and self.public in s['roster'],'not transaction witness'); due(body,s,g,self.clock())
            return {'slot':str(s['roster'].index(self.public)),'sig':sign(self.key,auth_msg(self.pin,s['id'],decision(body)))}
    def accept(self,g,records,body,authorization):
        with self.mu:
            l=self._ledger(g,records); require(len(l.records)<MAX_RECORDS,'history bound'); s,_=l.inspect(body); obj=s['id']; slot=self._group(g,obj); value=decision(body)
            require(authorization_ok(g,s,body,authorization),'invalid authorization'); due(body,s,g,self.clock())
            self.db.execute('BEGIN IMMEDIATE')
            try:
                final=self._row('finals',obj); require(final is None or final[0]==value,'known finalized conflicting input')
                old=self._row('votes',obj)
                if old is not None:
                    require(old[0]==value,'input locked for another decision'); sig=old[1]['sig']
                else:
                    sig=sign(self.key,lock_msg(self.pin,obj,value)); evidence={'records':list(records),'body':body,'authorization':authorization,'sig':sig}
                    self.db.execute('INSERT INTO votes VALUES (?,?,?)',(obj,value,encode(evidence)))
                    self._fault('before_commit')
                self.db.execute('COMMIT')
            except BaseException:
                if self.db.in_transaction: self.db.execute('ROLLBACK')
                raise
            # Only a committed signature can leave the process. Retry is idempotent.
            self._fault('after_commit'); return {'slot':slot,'sig':sig}
    def publish(self,g,records,record):
        with self.mu:
            l=self._ledger(g,records); l.apply(record); obj=record['body']['core']['input']; self._group(g,obj); value=decision(record['body'])
            self.db.execute('BEGIN IMMEDIATE')
            try:
                old=self._row('finals',obj); require(old is None or old[0]==value,'CONFLICT: finalized evidence equivocation')
                if old is None: self.db.execute('INSERT INTO finals VALUES (?,?,?)',(obj,value,encode({'records':list(records),'record':record})))
                self.db.execute('COMMIT')
            except BaseException:
                if self.db.in_transaction: self.db.execute('ROLLBACK')
                raise
            return {'stored':True}
    def fetch(self,obj):
        with self.mu:
            require(self.role=='guard' and hexstr(obj,32),'guard fetch'); v=self._row('votes',obj); f=self._row('finals',obj)
            return {'vote':None if v is None else v[1],'final':None if f is None else f[1]}
    def status(self,g,records,obj,challenge):
        with self.mu:
            require(hexstr(challenge,32),'challenge'); l=self._ledger(g,records); require(obj in l.unspent,'input missing/spent in prefix'); slot=self._group(g,obj)
            row=self._row('finals',obj) or self._row('votes',obj); status='UNLOCKED' if row is None else 'LOCKED'; value=None if row is None else row[0]
            return {'slot':slot,'status':status,'value':value,'sig':sign(self.key,read_msg(self.pin,obj,challenge,status,value))}
