"""Research-only durable seal storage and independently retained state anchor.

The file anchor models a trusted, non-rollbackable storage domain. A local file is
NOT itself non-rollbackable. No physical erasure, HSM or attestation is claimed.
The SQLite database may be restored offline; the independent anchor/vault must not.
"""
import ctypes as C
import fcntl
import hashlib
import json
import os
import secrets
import stat
import sqlite3
from pathlib import Path
from .codec import decode, encode, fields, hexstr, integer, require, Reject
from .secure import SealKey, sodium

CONFIG = 'durable.config.json'
ANCHOR = 'anchor.json'


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def private_dir(path):
    s = path.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid == os.geteuid() and not s.st_mode & 0o077,
            'durable directory must be private, owned and not a symlink')


def open_private(path, flags=os.O_RDONLY):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_uid == os.geteuid() and not s.st_mode & 0o077 and s.st_nlink == 1,
                'durable file must be private, owned, regular and not hardlinked')
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_private(path, limit=65536):
    fd = open_private(path)
    try:
        with os.fdopen(fd, 'rb', closefd=False) as f:
            data = f.read(limit + 1)
        require(len(data) <= limit, 'durable file size')
        return data
    finally:
        os.close(fd)


def atomic_private(path, data):
    tmp = path.with_name('.tmp-' + secrets.token_hex(16))
    fd = open_private(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as f:
            f.write(data); f.flush(); os.fsync(fd)
        os.replace(tmp, path)
        syncdir(path.parent)
    finally:
        os.close(fd)
        tmp.unlink(missing_ok=True)


def digest_db(db):
    """Logical, ordered state commitment; includes schema and all key capsules.
    O(total witness state) per transaction; intentionally unoptimized reference.
    No SQLite byte-level dependency; checkpointing WAL leaves the digest unchanged.
    """
    h = hashlib.sha3_256(b'OMUNTA/SSE/database/v1\0')
    for query in (
        'SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name',
        'SELECT * FROM meta ORDER BY k',
        'SELECT * FROM enrolled ORDER BY id',
        'SELECT * FROM instances ORDER BY id',
        'SELECT * FROM durable_keys ORDER BY id',
    ):
        h.update(query.encode('ascii') + b'\0')
        for row in db.execute(query):
            b = json.dumps(row, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')
            h.update(len(b).to_bytes(8, 'big')); h.update(b)
    return h.hexdigest()


class FileAnchor:
    """Exclusive local reference anchor with fsync + atomic replace.
    Pending protocol: anchor(old,new) -> SQLite commit -> anchor(new).
    No external signature may be released until anchor(new) is durable.
    """
    def __init__(self, path, ident, anchor_id):
        self.path = Path(path); private_dir(self.path)
        self.ident = ident; self.anchor_id = anchor_id
        self.fd = open_private(self.path / 'anchor.lock', os.O_RDWR | os.O_CREAT)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.load()
        except BaseException:
            self.close(); raise

    def close(self):
        if self.fd is not None:
            os.close(self.fd); self.fd = None

    def load(self):
        require(self.fd is not None, 'anchor closed')
        x = decode(read_private(self.path / ANCHOR))
        require(fields(x, 'id identity seq head pending') and x['id'] == self.anchor_id and x['identity'] == self.ident
                and integer(x['seq']) and hexstr(x['head'], 32), 'wrong or invalid anchor')
        p = x['pending']
        require(p is None or (fields(p, 'next head') and integer(p['next']) and p['next'] == x['seq'] + 1
                              and hexstr(p['head'], 32) and p['head'] != x['head']), 'invalid pending anchor')
        return x

    def _save(self, x):
        atomic_private(self.path / ANCHOR, encode(x))

    def reconcile(self, actual):
        x = self.load(); p = x['pending']
        if p is None:
            require(actual == x['head'], 'STATE_ROLLBACK_OR_CORRUPTION: anchor head mismatch')
            return
        # No acknowledgement was permitted for an unfinished pending transaction.
        if actual == p['head']:
            x['seq'], x['head'] = p['next'], p['head']
        else:
            require(actual == x['head'], 'STATE_ROLLBACK_OR_CORRUPTION: neither pending nor committed state')
        x['pending'] = None; self._save(x)

    def check(self, actual):
        x = self.load()
        require(x['pending'] is None and x['head'] == actual, 'STATE_ROLLBACK_OR_CORRUPTION: anchor mismatch')
        return x

    def begin(self, old, new):
        x = self.check(old)
        if new == old:
            return False
        x['pending'] = {'next': x['seq'] + 1, 'head': new}
        self._save(x); return True

    def finish(self, new):
        x = self.load(); p = x['pending']
        require(p is not None and p['head'] == new, 'anchor CAS failure')
        x['seq'], x['head'], x['pending'] = p['next'], p['head'], None
        self._save(x)


class NativeWrap:
    """32-byte wrapping key in guarded native memory; never returned as bytes."""
    def __init__(self):
        self.l = sodium(); self.ptr = self.l.sodium_malloc(32)
        if not self.ptr:
            raise MemoryError('wrapping key allocation')
        if self.l.sodium_mlock(self.ptr, 32) != 0:
            self.close(); raise RuntimeError('wrapping key mlock failed')

    def __enter__(self): return self
    def __exit__(self, *exc): self.close()

    def view(self): return (C.c_ubyte * 32).from_address(self.ptr)

    def random(self): self.l.randombytes_buf(self.ptr, 32)

    def read(self, path):
        fd = open_private(path)
        try:
            require(os.fstat(fd).st_size == 32, 'invalid wrapping key size')
            require(os.readv(fd, [self.view()]) == 32, 'short wrapping key read')
            require(self.l.sodium_is_zero(self.ptr, 32) == 0, 'wrapping key retired')
        finally: os.close(fd)

    def write(self, path):
        fd = open_private(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            require(os.writev(fd, [self.view()]) == 32, 'short wrapping key write')
            os.fsync(fd)
        finally: os.close(fd)
        syncdir(path.parent)

    def close(self):
        if self.ptr:
            self.l.sodium_memzero(self.ptr, 32); self.l.sodium_free(self.ptr); self.ptr = None


class SoftwareVault:
    """Per-object wrapping keys live OUTSIDE state.sqlite3 backup domain.
    Overwrite+unlink is logical deletion, not a physical disk erasure guarantee.
    Backups/snapshots of this vault or arbitrary code execution defeat the model.
    """
    def __init__(self, path, anchor_id):
        self.path = Path(path); private_dir(self.path); self.anchor_id = anchor_id

    def _path(self, public):
        require(hexstr(public, 32), 'bad key handle'); return self.path / (public + '.wrap')

    def _aad(self, scope, obj, public): return encode(['OMUNTA/SSE/capsule/v1', self.anchor_id, scope, obj, public])

    def create(self, scope, obj):
        key = SealKey(scope, obj)
        try:
            with NativeWrap() as wrap:
                wrap.random()
                capsule = key.wrap(wrap.ptr, self._aad(scope, obj, key.public))
                wrap.write(self._path(key.public))
            return key, capsule
        except BaseException:
            key.destroy(); raise

    def load(self, scope, obj, public, capsule):
        with NativeWrap() as wrap:
            wrap.read(self._path(public))
            return SealKey.unwrap(scope, obj, public, capsule, wrap.ptr, self._aad(scope, obj, public))

    def retire(self, public, *, orphan=False, fault=None):
        p = self._path(public)
        try: fd = open_private(p, os.O_WRONLY)
        except FileNotFoundError:
            # Idempotence only for a caller with a durably staged signature.
            syncdir(self.path); return
        try:
            size=os.fstat(fd).st_size
            require(size == 32 or (orphan and 0 <= size <= 32), 'bad retirement key file')
            require(os.write(fd, bytes(32)) == 32, 'short key overwrite')
            os.fsync(fd)
            if fault: fault('vault_after_overwrite')
        finally: os.close(fd)
        p.unlink()
        if fault: fault('vault_after_unlink')
        syncdir(self.path)

    def exists(self, public): return self._path(public).exists()

    def cleanup_orphans(self, referenced):
        # Only after anchor reconciliation. Unpublished enrollments cannot count.
        for p in self.path.iterdir():
            if p.name.endswith('.wrap') and hexstr(p.stem, 32) and p.stem not in referenced:
                self.retire(p.stem, orphan=True)


def provision(path, anchor_dir):
    """Explicit fresh identity only. Identity is created INSIDE the vault domain.
    Interrupted provision is not auto-reset. No migration of published identities.
    """
    from .witness import WITNESS_SCHEMA, lock_dir
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
    from .codec import pub
    p = Path(path).resolve(); p.mkdir(mode=0o700,parents=True,exist_ok=True); private_dir(p)
    lock=lock_dir(p)
    db=None
    try:
        require(not any((p/name).exists() or (p/name).is_symlink() for name in (CONFIG,'state.sqlite3','identity.key','genesis.pin')), 'durable provisioning requires a fresh, unpublished witness directory')
        anchor_dir = Path(anchor_dir).resolve()
        require(anchor_dir != p and p not in anchor_dir.parents and anchor_dir not in p.parents, 'anchor and database directories must be disjoint')
        anchor_dir.mkdir(mode=0o700, exist_ok=False); private_dir(anchor_dir)
        vault = anchor_dir / 'vault'; vault.mkdir(mode=0o700); syncdir(anchor_dir)
        k=Ed25519PrivateKey.generate(); ident=pub(k)
        # Identity is a long-lived software key, not an irreversible seal key.
        atomic_private(anchor_dir/'identity.key', k.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption()))
        del k
        aid=secrets.token_hex(32)
        dp=p/'state.sqlite3'; fd=open_private(dp,os.O_WRONLY|os.O_CREAT|os.O_EXCL); os.close(fd); syncdir(p)
        db=sqlite3.connect(dp,isolation_level=None)
        db.execute('PRAGMA trusted_schema=OFF'); db.execute('PRAGMA journal_mode=WAL'); db.execute('PRAGMA synchronous=FULL')
        db.executescript(WITNESS_SCHEMA)
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE durable_keys(id TEXT PRIMARY KEY REFERENCES enrolled(id), capsule TEXT NOT NULL)')
        db.execute('INSERT INTO meta VALUES(?,?)', ('durable_anchor', aid))
        db.execute('INSERT INTO meta VALUES(?,?)', ('durable_identity', ident))
        db.execute('COMMIT'); head=digest_db(db)
        atomic_private(anchor_dir / ANCHOR, encode({'id': aid, 'identity': ident, 'seq': 0, 'head': head, 'pending': None}))
        atomic_private(p / CONFIG, encode({'mode': 'software-reference', 'anchor_dir': str(anchor_dir), 'id': aid}))
        syncdir(anchor_dir.parent)
        return {'mode': 'software-reference', 'identity': ident, 'anchor_dir': str(anchor_dir), 'hardware_verified': False}
    finally:
        if db is not None: db.close()
        lock.close()
