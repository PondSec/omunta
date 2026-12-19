"""Native post-quantum primitives: ML-DSA-65 (FIPS 204) and ML-KEM-768 (FIPS 203).

No homemade lattice code and **no classical fallback**. Two native OpenSSL
backends are supported and must interoperate bit-for-bit:

* ``libcrypto`` – the system OpenSSL 3.5+ (e.g. Debian trixie in our Docker
  images), bound with ctypes (evolved from the v0.11–v0.18 ``pq.py``).
* ``pyca`` – the OpenSSL statically bundled with a capable
  ``pyca/cryptography`` build (``mldsa`` / ``mlkem`` modules).

Secrets are stored in the standard *seed* form (32 bytes for ML-DSA-65 key
generation seed ``xi``, 64 bytes ``d || z`` for ML-KEM-768), so keys are
portable between backends. Signatures use the pure ML-DSA mode with an empty
context string; domain separation is part of every signed message.

The provider runs a known-answer self test before first use. If no backend
passes, every cryptographic call raises ``CryptoUnavailable``.
"""
from __future__ import annotations

import ctypes as C
import ctypes.util
import hashlib
import os
import threading
import time
from collections import OrderedDict
from functools import lru_cache

from cryptography.exceptions import UnsupportedAlgorithm

from .codec import Reject, encode, hexstr, require

DSA_PUB, DSA_SEED, DSA_SIG = 1952, 32, 3309
KEM_PUB, KEM_SEED, KEM_CT, KEM_SS = 1184, 64, 1088, 32

# Known answers (SHA3-256 of the public key derived from a fixed seed).
# Identical with system OpenSSL 3.5.9 (ctypes) and pyca/cryptography 50 (OpenSSL 4.0.2).
KAT_DSA_SEED = bytes(range(32))
KAT_KEM_SEED = bytes(range(64))
KAT_DSA_PUB_SHA3 = "1800725067e388d837d911fe4f66101cc1961b1bb755030dc574272cfb00013f"
KAT_KEM_PUB_SHA3 = "a24e16d8f8f9383a95b77050f4d9fd2f5733eec1d63ef3c23ebf9918173669a7"


class CryptoUnavailable(RuntimeError):
    pass


class _OsslParam(C.Structure):
    _fields_ = [("key", C.c_char_p), ("data_type", C.c_uint), ("data", C.c_void_p),
                ("data_size", C.c_size_t), ("return_size", C.c_size_t)]


class LibcryptoBackend:
    """System libcrypto >= 3.5 via ctypes (ML-DSA-65, ML-KEM-768)."""

    name = "libcrypto"

    def __init__(self, path: str | None = None):
        path = path or os.environ.get("OMUNTA_LIBCRYPTO") or ctypes.util.find_library("crypto")
        if not path:
            raise CryptoUnavailable("system libcrypto not found")
        lib = C.CDLL(path)
        P, S, I, B = C.c_void_p, C.c_size_t, C.c_int, C.c_char_p

        def bind(name, res, *args):
            f = getattr(lib, name)
            f.restype = res
            f.argtypes = list(args)
            return f

        try:
            num = bind("OpenSSL_version_num", C.c_ulong)()
        except AttributeError as e:
            raise CryptoUnavailable("not an OpenSSL 3 libcrypto") from e
        if not (0x30500000 <= num < 0x50000000):
            raise CryptoUnavailable("system OpenSSL %x has no native ML-DSA/ML-KEM (needs 3.5+)" % num)
        self.version = bind("OpenSSL_version", B, I)(0).decode("ascii")
        self._ctx_new = bind("EVP_PKEY_CTX_new_from_name", P, P, B, B)
        self._ctx_from_pkey = bind("EVP_PKEY_CTX_new_from_pkey", P, P, P, B)
        self._ctx_free = bind("EVP_PKEY_CTX_free", None, P)
        self._keygen_init = bind("EVP_PKEY_keygen_init", I, P)
        self._set_params = bind("EVP_PKEY_CTX_set_params", I, P, C.POINTER(_OsslParam))
        self._generate = bind("EVP_PKEY_generate", I, P, C.POINTER(P))
        self._octet = bind("OSSL_PARAM_construct_octet_string", _OsslParam, B, P, S)
        self._end = bind("OSSL_PARAM_construct_end", _OsslParam)
        self._raw_pub = bind("EVP_PKEY_get_raw_public_key", I, P, P, C.POINTER(S))
        self._new_pub = bind("EVP_PKEY_new_raw_public_key_ex", P, P, B, B, P, S)
        self._free = bind("EVP_PKEY_free", None, P)
        self._md_new = bind("EVP_MD_CTX_new", P)
        self._md_free = bind("EVP_MD_CTX_free", None, P)
        self._sign_init = bind("EVP_DigestSignInit", I, P, P, P, P, P)
        self._verify_init = bind("EVP_DigestVerifyInit", I, P, P, P, P, P)
        self._sign = bind("EVP_DigestSign", I, P, P, C.POINTER(S), P, S)
        self._verify = bind("EVP_DigestVerify", I, P, P, S, P, S)
        self._encap_init = bind("EVP_PKEY_encapsulate_init", I, P, P)
        self._decap_init = bind("EVP_PKEY_decapsulate_init", I, P, P)
        self._encap = bind("EVP_PKEY_encapsulate", I, P, P, C.POINTER(S), P, C.POINTER(S))
        self._decap = bind("EVP_PKEY_decapsulate", I, P, P, C.POINTER(S), P, S)

    def _from_seed(self, alg: bytes, seed: bytes):
        ctx = self._ctx_new(None, alg, None)
        if not ctx:
            raise CryptoUnavailable("algorithm unavailable in libcrypto")
        try:
            buf = C.create_string_buffer(seed, len(seed))
            params = (_OsslParam * 2)(self._octet(b"seed", C.cast(buf, C.c_void_p), len(seed)), self._end())
            out = C.c_void_p()
            require(self._keygen_init(ctx) == 1 and self._set_params(ctx, params) == 1
                    and self._generate(ctx, C.byref(out)) == 1 and out.value, "PQ keygen from seed failed")
            return out.value
        finally:
            self._ctx_free(ctx)

    def _pub_raw(self, pkey, n: int) -> bytes:
        size = C.c_size_t(n)
        out = C.create_string_buffer(n)
        require(self._raw_pub(pkey, out, C.byref(size)) == 1 and size.value == n, "public key export")
        return out.raw

    def dsa_public(self, seed: bytes) -> bytes:
        p = self._from_seed(b"ML-DSA-65", seed)
        try:
            return self._pub_raw(p, DSA_PUB)
        finally:
            self._free(p)

    def dsa_sign(self, seed: bytes, msg: bytes) -> bytes:
        p = self._from_seed(b"ML-DSA-65", seed)
        ctx = self._md_new()
        try:
            require(ctx and self._sign_init(ctx, None, None, None, p) == 1, "ML-DSA sign init")
            n = C.c_size_t(DSA_SIG)
            out = C.create_string_buffer(DSA_SIG)
            require(self._sign(ctx, out, C.byref(n), msg, len(msg)) == 1 and n.value == DSA_SIG, "ML-DSA sign")
            return out.raw
        finally:
            if ctx:
                self._md_free(ctx)
            self._free(p)

    def dsa_verify(self, pub: bytes, msg: bytes, sig: bytes) -> bool:
        p = self._new_pub(None, b"ML-DSA-65", None, pub, len(pub))
        if not p:
            return False
        ctx = self._md_new()
        try:
            if not ctx or self._verify_init(ctx, None, None, None, p) != 1:
                return False
            return self._verify(ctx, sig, len(sig), msg, len(msg)) == 1
        finally:
            if ctx:
                self._md_free(ctx)
            self._free(p)

    def kem_public(self, seed: bytes) -> bytes:
        p = self._from_seed(b"ML-KEM-768", seed)
        try:
            return self._pub_raw(p, KEM_PUB)
        finally:
            self._free(p)

    def kem_encapsulate(self, pub: bytes) -> tuple[bytes, bytes]:
        p = self._new_pub(None, b"ML-KEM-768", None, pub, len(pub))
        require(p, "ML-KEM public key import")
        ctx = self._ctx_from_pkey(None, p, None)
        try:
            require(ctx and self._encap_init(ctx, None) == 1, "ML-KEM encapsulate init")
            cn, kn = C.c_size_t(KEM_CT), C.c_size_t(KEM_SS)
            ct, ss = C.create_string_buffer(KEM_CT), C.create_string_buffer(KEM_SS)
            require(self._encap(ctx, ct, C.byref(cn), ss, C.byref(kn)) == 1
                    and cn.value == KEM_CT and kn.value == KEM_SS, "ML-KEM encapsulate")
            return ct.raw, ss.raw
        finally:
            if ctx:
                self._ctx_free(ctx)
            self._free(p)

    def kem_decapsulate(self, seed: bytes, ct: bytes) -> bytes:
        p = self._from_seed(b"ML-KEM-768", seed)
        ctx = self._ctx_from_pkey(None, p, None)
        try:
            require(ctx and self._decap_init(ctx, None) == 1, "ML-KEM decapsulate init")
            kn = C.c_size_t(KEM_SS)
            ss = C.create_string_buffer(KEM_SS)
            require(self._decap(ctx, ss, C.byref(kn), ct, len(ct)) == 1 and kn.value == KEM_SS, "ML-KEM decapsulate")
            return ss.raw
        finally:
            if ctx:
                self._ctx_free(ctx)
            self._free(p)


class PycaBackend:
    """OpenSSL bundled in pyca/cryptography (capability-tested at startup)."""

    name = "pyca"

    def __init__(self):
        try:
            from cryptography.hazmat.backends.openssl import backend
            from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem
        except ImportError as e:
            raise CryptoUnavailable("pyca/cryptography without ML-DSA/ML-KEM") from e
        self._dsa, self._kem = mldsa, mlkem
        self.version = backend.openssl_version_text()

    def dsa_public(self, seed):
        return self._dsa.MLDSA65PrivateKey.from_seed_bytes(seed).public_key().public_bytes_raw()

    def dsa_sign(self, seed, msg):
        return self._dsa.MLDSA65PrivateKey.from_seed_bytes(seed).sign(msg)

    def dsa_verify(self, pub, msg, sig):
        from cryptography.exceptions import InvalidSignature
        try:
            self._dsa.MLDSA65PublicKey.from_public_bytes(pub).verify(sig, msg)
            return True
        except (InvalidSignature, ValueError):
            return False

    def kem_public(self, seed):
        return self._kem.MLKEM768PrivateKey.from_seed_bytes(seed).public_key().public_bytes_raw()

    def kem_encapsulate(self, pub):
        ss, ct = self._kem.MLKEM768PublicKey.from_public_bytes(pub).encapsulate()
        return ct, ss

    def kem_decapsulate(self, seed, ct):
        return self._kem.MLKEM768PrivateKey.from_seed_bytes(seed).decapsulate(ct)


def _self_test(b) -> None:
    pub = b.dsa_public(KAT_DSA_SEED)
    require(len(pub) == DSA_PUB, "ML-DSA public size")
    if KAT_DSA_PUB_SHA3:
        require(hashlib.sha3_256(pub).hexdigest() == KAT_DSA_PUB_SHA3, "ML-DSA known answer mismatch")
    sig = b.dsa_sign(KAT_DSA_SEED, b"OMT self-test")
    require(len(sig) == DSA_SIG and b.dsa_verify(pub, b"OMT self-test", sig), "ML-DSA sign/verify")
    bad = bytes([sig[0] ^ 1]) + sig[1:]
    require(not b.dsa_verify(pub, b"OMT self-test", bad), "ML-DSA accepted a forged signature")
    require(not b.dsa_verify(pub, b"OMT self-tesT", sig), "ML-DSA accepted a wrong message")
    kp = b.kem_public(KAT_KEM_SEED)
    require(len(kp) == KEM_PUB, "ML-KEM public size")
    if KAT_KEM_PUB_SHA3:
        require(hashlib.sha3_256(kp).hexdigest() == KAT_KEM_PUB_SHA3, "ML-KEM known answer mismatch")
    ct, ss = b.kem_encapsulate(kp)
    require(len(ct) == KEM_CT and b.kem_decapsulate(KAT_KEM_SEED, ct) == ss, "ML-KEM round trip")


_lock = threading.Lock()


@lru_cache(maxsize=1)
def backend():
    """Select and self-test a backend. ``OMUNTA_PQ_BACKEND`` = auto|libcrypto|pyca."""
    want = os.environ.get("OMUNTA_PQ_BACKEND", "auto")
    require(want in ("auto", "libcrypto", "pyca"), "OMUNTA_PQ_BACKEND must be auto, libcrypto or pyca")
    order = {"auto": (LibcryptoBackend, PycaBackend), "libcrypto": (LibcryptoBackend,),
             "pyca": (PycaBackend,)}[want]
    errors = []
    for cls in order:
        try:
            b = cls()
            _self_test(b)
            return b
        except (CryptoUnavailable, Reject, OSError, AttributeError, UnsupportedAlgorithm) as e:
            errors.append(f"{cls.name}: {e}")
    raise CryptoUnavailable("no native ML-DSA-65/ML-KEM-768 provider; no fallback: " + "; ".join(errors))


def info() -> dict:
    b = backend()
    return {"backend": b.name, "openssl": b.version, "signature": "ML-DSA-65", "kem": "ML-KEM-768",
            "classical_fallback": False}


# ---------------------------------------------------------------- public API

def new_seed(nbytes: int = DSA_SEED) -> bytes:
    return os.urandom(nbytes)


def valid_public(p: object) -> bool:
    return hexstr(p, DSA_PUB)


def public_key(seed: bytes) -> str:
    require(type(seed) is bytes and len(seed) == DSA_SEED, "ML-DSA seed must be 32 bytes")
    return backend().dsa_public(seed).hex()


def keypair() -> tuple[str, bytes]:
    seed = new_seed(DSA_SEED)
    return public_key(seed), seed


def sign(seed: bytes, message: object) -> str:
    require(type(seed) is bytes and len(seed) == DSA_SEED, "ML-DSA seed must be 32 bytes")
    t0 = time.perf_counter()
    try:
        return backend().dsa_sign(seed, encode(message)).hex()
    finally:
        STATS["sign_calls"] += 1
        STATS["sign_seconds"] += time.perf_counter() - t0


STATS = {"verify_calls": 0, "verify_backend": 0, "verify_seconds": 0.0, "sign_calls": 0, "sign_seconds": 0.0,
         "verify_cache_hits": 0}


def _backend_verify(pub: str, msg: bytes, sig: str) -> bool:
    t0 = time.perf_counter()
    try:
        return backend().dsa_verify(bytes.fromhex(pub), msg, bytes.fromhex(sig))
    finally:
        STATS["verify_backend"] += 1
        STATS["verify_seconds"] += time.perf_counter() - t0


VERIFY_CACHE_MAX = 65536
_VERIFIED: "OrderedDict[bytes, bool]" = OrderedDict()


def _verify_cached(pub: str, msg: bytes, sig: str) -> bool:
    """Verification memo keyed by a SHA3-256 digest of (key, message, signature).

    v0.24: the v0.23 functools cache kept the full hex strings (about 11 KB
    per entry) and only 4096 entries, which a 64-guardian step exceeds. The
    digest key costs 32 bytes, so 65536 entries fit in a few MiB. Only
    successful and failed *backend* results are memoised; the digest binds
    all three inputs, so a hit can never validate a different signature."""
    k = hashlib.sha3_256(b"%d:" % len(pub) + pub.encode() + b"%d:" % len(msg) + msg + sig.encode()).digest()
    hit = _VERIFIED.get(k)
    if hit is not None:
        _VERIFIED.move_to_end(k)
        STATS["verify_cache_hits"] += 1
        return hit
    ok = _backend_verify(pub, msg, sig)
    _VERIFIED[k] = ok
    if len(_VERIFIED) > VERIFY_CACHE_MAX:
        _VERIFIED.popitem(last=False)
    return ok


def verify(pub: object, message: object, sig: object) -> bool:
    """Total function: malformed input returns False, never raises."""
    if not valid_public(pub) or not hexstr(sig, DSA_SIG):
        return False
    STATS["verify_calls"] += 1
    try:
        msg = encode(message)
        if len(msg) > 65536:
            return _backend_verify(pub, msg, sig)
        return _verify_cached(pub, msg, sig)
    except (Reject, ValueError, TypeError):
        return False


def key_id(pub: str) -> str:
    """Short stable identifier (SHA3-256 of the raw public key)."""
    require(type(pub) is str and len(pub) == 2 * DSA_PUB, "ML-DSA public key format")
    return _public_id(pub)


@lru_cache(maxsize=1024)
def _public_id(pub: str) -> str:
    """A relay repeatedly classifies the same authenticated peers and roster."""
    require(valid_public(pub), "ML-DSA public key format")
    return hashlib.sha3_256(bytes.fromhex(pub)).hexdigest()


def kem_keypair() -> tuple[str, bytes]:
    seed = new_seed(KEM_SEED)
    return backend().kem_public(seed).hex(), seed


def kem_public(seed: bytes) -> str:
    require(type(seed) is bytes and len(seed) == KEM_SEED, "ML-KEM seed must be 64 bytes")
    return backend().kem_public(seed).hex()


def kem_encapsulate(pub_hex: str) -> tuple[bytes, bytes]:
    require(hexstr(pub_hex, KEM_PUB), "ML-KEM public key format")
    return backend().kem_encapsulate(bytes.fromhex(pub_hex))


def kem_decapsulate(seed: bytes, ct: bytes) -> bytes:
    require(type(seed) is bytes and len(seed) == KEM_SEED, "ML-KEM seed must be 64 bytes")
    require(type(ct) is bytes and len(ct) == KEM_CT, "ML-KEM ciphertext size")
    return backend().kem_decapsulate(seed, ct)
