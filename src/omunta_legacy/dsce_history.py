"""Local monotone proof cache for a client with retained honest storage.
Not a trusted clock, global checkpoint, or defense against client disk rollback.
"""
import os, tempfile, threading
from pathlib import Path
from .codec import H, decode, encode, fields, require
from .dsce import Ledger, merge_histories, validate_genesis
from .witness import lock_dir

class History:
    def __init__(self,path,g,pin):
        validate_genesis(g,pin); self.path=Path(path); self.g=g; self.pin=pin; self.mu=threading.RLock(); self.poisoned=False
        self.path.mkdir(mode=0o700,parents=True,exist_ok=True); self._lock=lock_dir(self.path)
        self.file=self.path/'verified.json'
        try:
            if self.file.exists():
                x=decode(self.file.read_bytes()); require(fields(x,'genesis records') and H(x['genesis'])==pin,'history pin mismatch'); self.records=list(Ledger(g,pin,x['records']).records)
            else: self.records=[]; self._save([])
        except BaseException: self.close(); raise
    def close(self):
        if self._lock is not None: self._lock.close(); self._lock=None
    def _save(self,records):
        fd,name=tempfile.mkstemp(prefix='.history-',dir=self.path)
        try:
            with os.fdopen(fd,'wb') as f: f.write(encode({'genesis':self.g,'records':records})); f.flush(); os.fsync(f.fileno())
            os.replace(name,self.file); fd=os.open(self.path,os.O_RDONLY); os.fsync(fd); os.close(fd)
        finally:
            if os.path.exists(name): os.unlink(name)
    def add(self,*histories):
        with self.mu:
            require(not self.poisoned,'history write uncertain; reopen and verify')
            records=merge_histories(self.g,self.pin,self.records,*histories)
            try: self._save(records)
            except BaseException:
                self.poisoned=True; raise
            self.records=records; return list(records)
