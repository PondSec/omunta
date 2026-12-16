"""Research OpenSSL 3.5+ adapter, no homemade PQ math or silent downgrade.
Raw secrets are exportable ordinary-PC bytes. NOT a validated module or secure erasure.
"""
import ctypes as C
import ctypes.util
from functools import lru_cache
from .codec import require, hexstr, encode

DSA = b'ML-DSA-65'
KEM = b'ML-KEM-768'
SIZES = {DSA: (1952, 4032), KEM: (1184, 2400)}
SIG_BYTES = 3309
CT_BYTES = 1088
P, S, I, B = C.c_void_p, C.c_size_t, C.c_int, C.c_char_p

class Provider:
    def __init__(self):
        name = ctypes.util.find_library('crypto')
        require(name is not None, 'OpenSSL libcrypto 3.5+ is required')
        self.lib = C.CDLL(name)
        def bind(name, result, *args):
            f = getattr(self.lib, name); f.restype = result; f.argtypes = list(args); return f
        self.version = bind('OpenSSL_version', B, I)(0).decode('ascii')
        v = bind('OpenSSL_version_num', C.c_ulong)()
        require(v >= 0x30500000 and v < 0x40000000, 'OpenSSL 3.5+ (3.x) required, no fallback')
        self.gen = bind('EVP_PKEY_Q_keygen', P, P, B, B)
        self.rawpub = bind('EVP_PKEY_get_raw_public_key', I, P, P, C.POINTER(S))
        self.rawpriv = bind('EVP_PKEY_get_raw_private_key', I, P, P, C.POINTER(S))
        self.newpub = bind('EVP_PKEY_new_raw_public_key_ex', P, P, B, B, P, S)
        self.newpriv = bind('EVP_PKEY_new_raw_private_key_ex', P, P, B, B, P, S)
        self.free = bind('EVP_PKEY_free', None, P)
        self.ctx = bind('EVP_MD_CTX_new', P)
        self.ctxfree = bind('EVP_MD_CTX_free', None, P)
        self.sinit = bind('EVP_DigestSignInit', I, P, P, P, P, P)
        self.vinit = bind('EVP_DigestVerifyInit', I, P, P, P, P, P)
        self.s = bind('EVP_DigestSign', I, P, P, C.POINTER(S), P, S)
        self.v = bind('EVP_DigestVerify', I, P, P, S, P, S)
        self.kctx = bind('EVP_PKEY_CTX_new_from_pkey', P, P, P, B)
        self.kfree = bind('EVP_PKEY_CTX_free', None, P)
        self.einit = bind('EVP_PKEY_encapsulate_init', I, P, P)
        self.dinit = bind('EVP_PKEY_decapsulate_init', I, P, P)
        self.enc = bind('EVP_PKEY_encapsulate', I, P, P, C.POINTER(S), P, C.POINTER(S))
        self.dec = bind('EVP_PKEY_decapsulate', I, P, P, C.POINTER(S), P, S)

    def generate(self, alg):
        p = self.gen(None, None, alg); require(p, 'PQ keygen failed')
        try: return self.extract(p, alg, False), self.extract(p, alg, True)
        finally: self.free(p)

    def extract(self, p, alg, private):
        n = S(SIZES[alg][int(private)]); out = C.create_string_buffer(n.value)
        get = self.rawpriv if private else self.rawpub
        require(get(p, out, C.byref(n)) == 1 and n.value == SIZES[alg][int(private)], 'unexpected PQ key size')
        return out.raw[:n.value]

    def imported(self, alg, key, private):
        require(type(key) is bytes and len(key) == SIZES[alg][int(private)], 'invalid PQ key length')
        f = self.newpriv if private else self.newpub
        p = f(None, alg, None, key, len(key)); require(p, 'PQ key import failed'); return p

    def public_from_secret(self, alg, key):
        p = self.imported(alg, key, True)
        try: return self.extract(p, alg, False)
        finally: self.free(p)

    def sign(self, key, message):
        p = self.imported(DSA, key, True); ctx = None
        try:
            ctx = self.ctx(); require(ctx and self.sinit(ctx, None, None, None, p) == 1, 'ML-DSA init')
            n = S(SIG_BYTES); out = C.create_string_buffer(SIG_BYTES)
            require(self.s(ctx, out, C.byref(n), message, len(message)) == 1 and n.value == SIG_BYTES, 'ML-DSA sign')
            return out.raw
        finally:
            if ctx: self.ctxfree(ctx)
            self.free(p)

    def verify(self, key, message, signature):
        if len(signature) != SIG_BYTES: return False
        p = self.imported(DSA, key, False); ctx = None
        try:
            ctx = self.ctx(); require(ctx and self.vinit(ctx, None, None, None, p) == 1, 'ML-DSA verify init')
            return self.v(ctx, signature, len(signature), message, len(message)) == 1
        finally:
            if ctx: self.ctxfree(ctx)
            self.free(p)

    def encapsulate(self, public):
        p = self.imported(KEM, public, False); ctx = None
        try:
            ctx = self.kctx(None, p, None); require(ctx and self.einit(ctx, None) == 1, 'ML-KEM encapsulate init')
            cn, kn = S(CT_BYTES), S(32); ct, secret = C.create_string_buffer(CT_BYTES), C.create_string_buffer(32)
            require(self.enc(ctx, ct, C.byref(cn), secret, C.byref(kn)) == 1 and cn.value == CT_BYTES and kn.value == 32, 'ML-KEM encapsulate')
            return ct.raw, secret.raw
        finally:
            if ctx: self.kfree(ctx)
            self.free(p)

    def decapsulate(self, private, ct):
        require(type(ct) is bytes and len(ct) == CT_BYTES, 'invalid ML-KEM ciphertext size')
        p = self.imported(KEM, private, True); ctx = None
        try:
            ctx = self.kctx(None, p, None); require(ctx and self.dinit(ctx, None) == 1, 'ML-KEM decapsulate init')
            kn = S(32); secret = C.create_string_buffer(32)
            require(self.dec(ctx, secret, C.byref(kn), ct, len(ct)) == 1 and kn.value == 32, 'ML-KEM decapsulate')
            return secret.raw
        finally:
            if ctx: self.kfree(ctx)
            self.free(p)

@lru_cache(maxsize=1)
def provider(): return Provider()

def keypair(alg=DSA):
    p, s = provider().generate(alg); return p.hex(), s

def public_key(secret, alg=DSA): return provider().public_from_secret(alg, secret).hex()
def valid_public(p): return hexstr(p, SIZES[DSA][0])
def sign(secret, message): return provider().sign(secret, encode(message)).hex()

# Bounded cache, never key secrets. Used only for already canonical byte strings.
@lru_cache(maxsize=4096)
def _verify(p, b, s): return provider().verify(bytes.fromhex(p), b, bytes.fromhex(s))

def verify(p, message, s):
    if not valid_public(p) or not hexstr(s, SIG_BYTES): return False
    try: return _verify(p, encode(message), s)
    except (ValueError, TypeError): return False
