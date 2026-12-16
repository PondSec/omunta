"""Confidential optional payment memo, NOT anonymous or shielded ledger.
ML-KEM-768 + HKDF-SHA384 + AES-256-GCM. Recipient key must be authenticated out of band.
"""
import os, hashlib
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from .codec import encode, fields, hexstr, require, Reject
from .pq import provider, KEM, public_key, CT_BYTES
MAX_MEMO=1024

def aad(chain, recipient, context):
    require(hexstr(chain,64) and hexstr(context,64) and hexstr(recipient,1184),'memo context')
    return encode(['OMUNTA-CASH/v11/memo',chain,hashlib.sha3_512(bytes.fromhex(recipient)).hexdigest(),context])

def derive(ss, ct, ad):
    return HKDF(algorithm=hashes.SHA384(),length=32,salt=hashlib.sha3_384(ct).digest(),info=ad).derive(ss)

def encrypt(recipient, chain, context, message):
    require(type(message) is bytes and len(message)<=MAX_MEMO,'memo limit')
    ad=aad(chain,recipient,context); ct,ss=provider().encapsulate(bytes.fromhex(recipient)); n=os.urandom(12)
    # Pad length to a fixed size. This does not hide traffic or ledger amounts.
    data=len(message).to_bytes(2,'big')+message+b'\0'*(MAX_MEMO-len(message))
    return {'kem':ct.hex(),'nonce':n.hex(),'ciphertext':AESGCM(derive(ss,ct,ad)).encrypt(n,data,ad).hex()}

def valid(m):
    return fields(m,'kem nonce ciphertext') and hexstr(m['kem'],CT_BYTES) and hexstr(m['nonce'],12) and hexstr(m['ciphertext'],MAX_MEMO+2+16)

def decrypt(secret,chain,context,m):
    require(valid(m),'invalid memo envelope'); ad=aad(chain,public_key(secret,KEM),context); ct=bytes.fromhex(m['kem'])
    try: data=AESGCM(derive(provider().decapsulate(secret,ct),ct,ad)).decrypt(bytes.fromhex(m['nonce']),bytes.fromhex(m['ciphertext']),ad)
    except InvalidTag as e: raise Reject('memo authentication failed') from e
    n=int.from_bytes(data[:2],'big'); require(n<=MAX_MEMO and not any(data[2+n:]),'memo padding'); return data[2:2+n]
