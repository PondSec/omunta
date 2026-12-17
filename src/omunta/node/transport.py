"""Authenticated, encrypted P2P transport: TLS 1.3 + ML-DSA-65 channel binding.

Transport encryption is plain TLS 1.3 from OpenSSL (no homemade transport
crypto). Key exchange is whatever the OpenSSL default offers; OpenSSL 3.5+
(our Docker images) prefers the hybrid X25519MLKEM768 group, i.e. the session
keys are post-quantum protected *if both sides run OpenSSL 3.5+*. The TLS
certificates are ephemeral self-signed Ed25519 certificates and therefore
classical; peer authentication comes from the in-band handshake:

    each side signs (chain, role, own cert fingerprint, peer cert fingerprint,
    own nonce, peer nonce) with its ML-DSA-65 P2P identity key.

A man in the middle terminating TLS presents a different certificate, so the
fingerprints signed by the honest endpoints do not match and the connection
is dropped. P2P identity keys are separate from guardian and wallet keys.
"""
from __future__ import annotations

import asyncio
import datetime
import hashlib
import os
import ssl
import struct
import time

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

from ..core import messages as M, pq
from ..core.codec import MAX_WIRE, Reject, canonical, encode, fields, hexstr, require

HANDSHAKE_TIMEOUT = 10.0
READ_TIMEOUT = 120.0
MAX_FRAME = MAX_WIRE
THROTTLE = True            # v0.24: backpressure instead of a ban for rate excess
MAX_THROTTLE_WAIT = 5.0    # a peer that would need longer is still rejected


def make_tls_identity(directory: str) -> tuple[str, str]:
    """Create (once) an ephemeral-style self-signed Ed25519 TLS certificate."""
    cert_path = os.path.join(directory, "tls-cert.pem")
    key_path = os.path.join(directory, "tls-key.pem")
    if os.path.exists(cert_path) and os.path.exists(key_path):
        return cert_path, key_path
    key = Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "omunta-p2p")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650)).sign(key, None))
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def server_context(cert: str, key: str) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    ctx.verify_mode = ssl.CERT_NONE   # client identity is proven in-band with ML-DSA
    return ctx


def client_context() -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE   # server identity is proven in-band with ML-DSA
    return ctx


def cert_fingerprint(der: bytes | None) -> str:
    require(der, "peer presented no TLS certificate")
    return hashlib.sha3_256(der).hexdigest()


class TokenBucket:
    def __init__(self, rate: float, burst: float):
        self.rate, self.burst, self.tokens, self.t = rate, burst, burst, time.monotonic()

    def take(self, n: float = 1.0) -> bool:
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
        self.t = now
        if self.tokens >= n:
            self.tokens -= n
            return True
        return False

    def delay(self, n: float = 1.0) -> float:
        """Seconds until ``n`` tokens are available (0 if available now)."""
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.t) * self.rate)
        self.t = now
        return 0.0 if self.tokens >= n else (n - self.tokens) / self.rate


class Conn:
    """One authenticated peer connection."""

    def __init__(self, reader, writer, *, outbound: bool, addr):
        self.reader, self.writer, self.outbound, self.addr = reader, writer, outbound, addr
        self.peer_key: str | None = None
        self.peer_info: dict = {}
        self.msgs = TokenBucket(400, 2000)
        self.evidence_rate = TokenBucket(4, 8)
        self.delivery_rate = TokenBucket(12, 24)
        self.bytes = TokenBucket(8 * 1024 * 1024, 32 * 1024 * 1024)
        self.score = 0
        self.closed = False
        self.send_lock = asyncio.Lock()
        self.queue: asyncio.PriorityQueue = asyncio.PriorityQueue(maxsize=256)
        self.queued_bytes = 0
        self.heal_bytes = 0
        self.sequence = 0
        self.sent_bytes = self.received_bytes = 0
        self.throttled = 0.0

    async def send(self, obj: dict) -> None:
        await self.send_payload(encode(obj))

    async def send_payload(self, data: bytes) -> None:
        async with self.send_lock:
            self.writer.write(struct.pack(">I", len(data)) + data)
            await self.writer.drain()
            self.sent_bytes += 4 + len(data)

    def enqueue(self, obj: dict, data: bytes | None = None) -> bool:
        """Bound actual queued bytes and reserve headroom for consensus."""
        try:
            data = encode(obj) if data is None else data
            message = obj["m"] if obj["t"] == "flood" else obj
            t = message["t"]
            priority = 0 if t in ("proposal", "vote", "qc", "newview") else 2 if t.startswith("heal_") else 1
            limit = (2 if priority == 0 else 1) * MAX_FRAME
            if self.queued_bytes + len(data) > limit or priority and self.queue.qsize() >= 192:
                return False
            if priority == 2 and (self.heal_bytes + len(data) > MAX_FRAME // 2 or self.queue.qsize() >= 64):
                return False      # repair data has its own small budget; payments and consensus first
            if priority == 2:
                self.heal_bytes += len(data)
            self.sequence += 1
            self.queue.put_nowait((priority, self.sequence, data))
            self.queued_bytes += len(data)
            return True
        except (Reject, asyncio.QueueFull):
            return False

    async def next_payload(self):
        priority, _, data = await self.queue.get()
        self.queued_bytes -= len(data)
        if priority == 2:
            self.heal_bytes -= len(data)
        return data

    async def recv(self, timeout: float = READ_TIMEOUT) -> dict:
        hdr = await asyncio.wait_for(self.reader.readexactly(4), timeout)
        (n,) = struct.unpack(">I", hdr)
        require(0 < n <= MAX_FRAME, "frame size")
        if THROTTLE:
            # v0.24 adaptive flow control: an honest peer above the budget is
            # slowed down through TCP backpressure instead of being banned.
            # A burst of certificates under load must not partition guardians.
            wait = self.bytes.delay(n)
            if wait > MAX_THROTTLE_WAIT:
                raise Reject("bandwidth limit")
            if wait:
                self.throttled += wait
                await asyncio.sleep(wait)
            self.bytes.take(n)
        else:
            require(self.bytes.take(n), "bandwidth limit")
        data = await asyncio.wait_for(self.reader.readexactly(n), timeout)
        if THROTTLE:
            wait = self.msgs.delay()
            if wait > MAX_THROTTLE_WAIT:
                raise Reject("message rate limit")
            if wait:
                self.throttled += wait
                await asyncio.sleep(wait)
            self.msgs.take()
        else:
            require(self.msgs.take(), "message rate limit")
        self.received_bytes += 4 + n
        return canonical(data)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                self.writer.close()
            except Exception:
                pass


async def handshake(conn: Conn, *, chain: str, p2p_seed: bytes, info: dict, own_server_fp: str) -> None:
    """Mutual ML-DSA authentication bound to the server's TLS certificate.

    Both sides sign (chain, role, server certificate fingerprint, client
    nonce, server nonce). A MITM must present its own certificate to the
    client, so the fingerprint the client sees differs from the one the real
    server signs, and both directions fail. No client certificate is needed.
    """
    sslobj = conn.writer.get_extra_info("ssl_object")
    require(sslobj is not None and sslobj.version() == "TLSv1.3", "TLS 1.3 required")
    server_fp = cert_fingerprint(sslobj.getpeercert(binary_form=True)) if conn.outbound else own_server_fp
    nonce = os.urandom(32).hex()
    me = pq.public_key(p2p_seed)
    await conn.send({"t": "hello", "protocol": M.PROTOCOL, "chain": chain, "key": me, "nonce": nonce, "info": info})
    hello = await conn.recv(HANDSHAKE_TIMEOUT)
    require(fields(hello, "t protocol chain key nonce info") and hello["t"] == "hello", "hello")
    require(hello["protocol"] == M.PROTOCOL, "protocol version mismatch")
    require(hello["chain"] == chain, "peer is on another chain (genesis fingerprint mismatch)")
    require(pq.valid_public(hello["key"]) and hexstr(hello["nonce"], 32) and type(hello["info"]) is dict
            and len(encode(hello["info"])) <= 4096, "hello fields")
    require(hello["key"] != me, "connected to self")
    cn, sn = (nonce, hello["nonce"]) if conn.outbound else (hello["nonce"], nonce)
    role, peer_role = ("client", "server") if conn.outbound else ("server", "client")
    sig = pq.sign(p2p_seed, M.handshake(chain, role, server_fp, "", cn, sn))
    await conn.send({"t": "auth", "sig": sig})
    auth = await conn.recv(HANDSHAKE_TIMEOUT)
    require(fields(auth, "t sig") and auth["t"] == "auth", "auth")
    require(pq.verify(hello["key"], M.handshake(chain, peer_role, server_fp, "", cn, sn), auth["sig"]),
            "peer failed ML-DSA channel-bound authentication")
    conn.peer_key = hello["key"]
    conn.peer_info = hello["info"]


def own_fingerprint(cert_path: str) -> str:
    pem = open(cert_path, "rb").read()
    return cert_fingerprint(x509.load_pem_x509_certificate(pem).public_bytes(serialization.Encoding.DER))
