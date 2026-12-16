"""Strict bounded research wire codec. No floating point or duplicate keys."""
import hashlib, json, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.exceptions import InvalidSignature
MAX_WIRE = 2 * 1024 * 1024
MAX_INT = 2**63 - 1
DOMAIN = 'OMUNTA-CASH/research/v08/ed25519'
class Reject(ValueError): pass

def require(ok, why):
    if not ok: raise Reject(why)

def integer(x, lo=0, hi=MAX_INT): return type(x) is int and lo <= x <= hi

def hexstr(x, n): return type(x) is str and len(x)==2*n and re.fullmatch('[0-9a-f]+',x) is not None

def fields(x, keys): return type(x) is dict and set(x)==set(keys.split())

def _check(x, d=0):
    require(d<=40, 'nesting limit')
    if x is None or type(x) is bool: return
    if type(x) is int: require(-MAX_INT<=x<=MAX_INT,'integer limit'); return
    if type(x) is str: require(len(x)<=MAX_WIRE and x.isascii(),'ASCII strings only'); return
    if type(x) is list: 
        require(len(x)<=8192,'array limit')
        for v in x: _check(v,d+1)
        return
    if type(x) is dict:
        require(len(x)<=8192,'map limit')
        for k,v in x.items(): require(type(k) is str and k.isascii(),'string map keys'); _check(v,d+1)
        return
    raise Reject('unsupported type')

def encode(x):
    _check(x)
    b=json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
    require(len(b)<=MAX_WIRE,'message too large'); return b

def decode(b):
    require(isinstance(b,bytes) and len(b)<=MAX_WIRE,'message too large')
    def pairs(xs):
        d={}
        for k,v in xs: require(k not in d,'duplicate key'); d[k]=v
        return d
    try: x=json.loads(b.decode('ascii'),object_pairs_hook=pairs,parse_float=lambda _: (_ for _ in ()).throw(Reject('float')),parse_constant=lambda _: (_ for _ in ()).throw(Reject('constant')))
    except (UnicodeError, ValueError, RecursionError) as e: raise Reject('invalid JSON') from e
    _check(x); return x

def H(x): return hashlib.sha3_256(encode(x)).hexdigest()
def msg(tag,*args): return [DOMAIN,tag,*args]
def pub(k): return k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex()
def sign(k,m): return k.sign(encode(m)).hex()
def verify(p,m,s):
    if not hexstr(p,32) or not hexstr(s,64): return False
    try: Ed25519PublicKey.from_public_bytes(bytes.fromhex(p)).verify(bytes.fromhex(s),encode(m)); return True
    except (ValueError,TypeError,InvalidSignature): return False
