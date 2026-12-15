"""Native guarded-memory Ed25519 seal keys. Research hardening, NOT attested erasure.
No serialization, seed, or private-key bytes returned to Python. Linux/macOS POSIX.
The OS/hypervisor, libsodium stack/register copies and pre-erasure compromise remain in TCB.
"""
import ctypes as C, ctypes.util, resource, sys, os, threading
from .codec import encode, require, Reject, DOMAIN, hexstr

def harden_process():
    # Call only in dedicated witness/demo processes. Fail closed on Linux errors.
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if sys.platform.startswith('linux'):
        libc=C.CDLL(None,use_errno=True)
        if libc.prctl(4,0,0,0,0)!=0: raise OSError(C.get_errno(),'PR_SET_DUMPABLE failed')

class Sodium:
    def __init__(self):
        path=ctypes.util.find_library('sodium')
        if not path: raise RuntimeError('libsodium runtime required; no insecure fallback')
        self.lib=C.CDLL(path)
        specs={'sodium_init':([],C.c_int),'sodium_malloc':([C.c_size_t],C.c_void_p),'sodium_mlock':([C.c_void_p,C.c_size_t],C.c_int),'sodium_memzero':([C.c_void_p,C.c_size_t],None),'sodium_is_zero':([C.c_void_p,C.c_size_t],C.c_int),'sodium_free':([C.c_void_p],None),'sodium_mprotect_noaccess':([C.c_void_p],C.c_int),'sodium_mprotect_readwrite':([C.c_void_p],C.c_int),'sodium_mprotect_readonly':([C.c_void_p],C.c_int),'crypto_sign_keypair':([C.c_void_p,C.c_void_p],C.c_int),'crypto_sign_detached':([C.c_void_p,C.POINTER(C.c_ulonglong),C.c_void_p,C.c_ulonglong,C.c_void_p],C.c_int),'sodium_stackzero':([C.c_size_t],None)}
        for name,(args,restype) in specs.items():
            f=getattr(self.lib,name); f.argtypes=args; f.restype=restype
        require(self.lib.sodium_init()>=0,'sodium_init failed')
_S=None

def sodium():
    global _S
    if _S is None: _S=Sodium()
    return _S.lib

class SealKey:
    __slots__=('_ptr','public','_pid','_obj','_scope','_final','_mu','_wiped')
    def __init__(self,scope,obj):
        require(hexstr(scope,32) and hexstr(obj,32),'key scope')
        self._scope=scope; self._obj=obj; self._final=None; self._mu=threading.RLock(); self._wiped=False
        l=sodium(); self._ptr=None; self._pid=os.getpid()
        p=l.sodium_malloc(64)
        if not p: raise MemoryError('secure allocation')
        if l.sodium_mlock(p,64)!=0:
            l.sodium_free(p); raise RuntimeError('mlock failed; no fallback')
        pk=C.create_string_buffer(32)
        if l.crypto_sign_keypair(pk,p)!=0:
            l.sodium_free(p); raise RuntimeError('key generation failed')
        if l.sodium_mprotect_noaccess(p)!=0:
            l.sodium_free(p); raise RuntimeError('guard failed')
        self._ptr=p; self.public=pk.raw.hex()
        l.sodium_stackzero(4096)
    def __reduce__(self): raise TypeError('seal keys cannot be serialized')
    def __copy__(self): raise TypeError('seal keys cannot be copied')
    def __deepcopy__(self,memo): raise TypeError('seal keys cannot be copied')
    @property
    def alive(self): return self._ptr is not None and self._pid==os.getpid()
    @property
    def wiped(self): return self._wiped
    def sign(self,message):
        with self._mu:
            require(self.alive,'seal key unavailable')
            require(type(message) is list and len(message)==5 and message[0]==DOMAIN and message[3]==self._obj,'key domain/object')
            tag=message[1]
            if tag=='enroll-pop': require(message[2]==self._scope and message[4]==self.public and self._final is None,'invalid enrollment use')
            elif tag=='live-status': require(hexstr(message[2],32) and hexstr(message[4],32) and self._final is None,'seal already staged')
            elif tag=='seal':
                require(hexstr(message[2],32) and hexstr(message[4],32),'invalid seal')
                if self._final is not None:
                    require(self._final[0]==encode(message),'one-time key already bound')
                    return self._final[1]
            else: raise Reject('forbidden seal-key domain')
            sig=self._sign(message)
            if tag=='seal': self._final=(encode(message),sig)
            return sig
    def _sign(self,message):
        require(self.alive,'seal key unavailable')
        b=encode(message); l=sodium(); out=C.create_string_buffer(64); n=C.c_ulonglong()
        if l.sodium_mprotect_readonly(self._ptr)!=0: raise RuntimeError('guard failed')
        try: require(l.crypto_sign_detached(out,C.byref(n),b,len(b),self._ptr)==0 and n.value==64,'native signature failed')
        finally:
            if l.sodium_mprotect_noaccess(self._ptr)!=0:
                self.destroy(); raise RuntimeError('guard restoration failed')
            l.sodium_stackzero(4096)
        return out.raw.hex()
    def destroy(self):
        with self._mu:
            if self._ptr is None: return
            require(self._pid==os.getpid(),'forked key cannot be used')
            l=sodium(); p=self._ptr
            if l.sodium_mprotect_readwrite(p)!=0: raise RuntimeError('cannot unprotect key for wipe')
            l.sodium_memzero(p,64)
            # Native check of the target buffer before release; not proof of all copies.
            require(l.sodium_is_zero(p,64)==1,'native zeroization check failed')
            l.sodium_free(p); self._ptr=None; self._wiped=True
            l.sodium_stackzero(4096)
    def __del__(self):
        try:
            if self.alive: self.destroy()
        except Exception: pass
