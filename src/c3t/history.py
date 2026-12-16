"""Small verified registry index, with an optional bounded SQLite read cache."""
from collections import OrderedDict
from collections.abc import Sequence
from hashlib import sha3_256

from .core.codec import decode, require
from .storage import unpack


class History(Sequence):
    """Preserve list-style indexing without retaining all QCs in RAM.

    Only entries just authenticated by Ledger appear in the index. Hash raw
    bytes on eviction/reload so even a changed disk row cannot enter a page.
    The caller holds the ledger lock during writes and background audits.
    """

    def __init__(self, db, limit=4*1024*1024):
        self.db = db
        self.limit = limit
        self.size = 0
        self.cache = OrderedDict()
        self.digests = []
        self.base = 0        # v0.22 snapshot mode: steps below base are not stored

    def start_at(self, step, anchor_raw):
        """Begin an empty index at ``step`` with its already verified anchor record."""
        require(not self.digests and step >= 0, "history already started")
        self.base = step
        self.append_verified(anchor_raw)

    def __len__(self):
        return self.base + len(self.digests)

    def _cache(self, step, raw):
        if len(raw) > self.limit:
            return
        while self.size + len(raw) > self.limit:
            self.size -= len(self.cache.popitem(last=False)[1])
        self.cache[step] = raw
        self.size += len(raw)

    def append_verified(self, raw):
        step = len(self)
        self.digests.append(sha3_256(raw).digest())
        self._cache(step, raw)

    def raw(self, step):
        """Exact canonical bytes of an authenticated record."""
        if not 0 <= step < len(self):
            raise IndexError(step)
        require(step >= self.base, 'history before the snapshot anchor is not stored')
        raw = self.cache.get(step)
        if raw is None:
            self[step]
            raw = self.cache.get(step)
        if raw is None:     # larger than the cache: read and authenticate again
            row = self.db.execute('SELECT record FROM registry WHERE step=?', (step,)).fetchone()
            raw = None if row is None else unpack(row[0])
            require(raw is not None and sha3_256(raw).digest() == self.digests[step - self.base],
                    'modified registry record')
        return raw

    def __getitem__(self, step):
        if isinstance(step, slice):
            return [self[i] for i in range(*step.indices(len(self)))]
        if step < 0:
            step += len(self)
        if not 0 <= step < len(self):
            raise IndexError(step)
        require(step >= self.base, 'history before the snapshot anchor is not stored')
        raw = self.cache.get(step)
        if raw is None:
            row = self.db.execute('SELECT record FROM registry WHERE step=?', (step,)).fetchone()
            raw = None if row is None else unpack(row[0])
            require(raw is not None and sha3_256(raw).digest() == self.digests[step - self.base],
                    'missing or modified registry record')
            self._cache(step, raw)
        else:
            self.cache.move_to_end(step)
        return decode(raw)
