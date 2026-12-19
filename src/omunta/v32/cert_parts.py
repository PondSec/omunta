"""SCALE-001h. One disposable receiver per trusted AQ7 statement and source.
The expected pin must come from the caller, never from an incoming frame.
"""
from ..core import pq
from ..core.certs import ConfigView, check_sigs
from ..core.codec import H, canonical, encode, hexstr, integer, require, sha3
from ..core.quorum import AQ7
from .epochs import check_quorum

WIDTH = 32
LIMIT = 256 * 1024
MAX_ACTIVE_DOWNLOADS = 2
DOMAIN = "OMUNTA/v32/lab/cert-parts/1"
REGISTRY_DOMAIN = "OMUNTA/v32/registry/cert-parts/1"


def config_view(cfg):
    return cfg if isinstance(cfg, ConfigView) else cfg.view


def _domain(cfg):
    return REGISTRY_DOMAIN if isinstance(cfg, ConfigView) else DOMAIN


def _check_quorum(cfg, message, signatures, what):
    if isinstance(cfg, ConfigView):
        require(cfg.geometry.rule == AQ7 and cfg.geometry.satisfied(check_sigs(cfg, signatures, message)),
                f"{what} does not satisfy the registry AQ7 rule")
    else:
        check_quorum(cfg, signatures, message, what)


def _pin(cfg, message, count, frames):
    return H([_domain(cfg), cfg.digest, H(message), count, [sha3(f) for f in frames]])


def split(cfg, message, signatures):
    _check_quorum(cfg, message, signatures, "outgoing certificate")
    frames = [encode([i // WIDTH, signatures[i:i + WIDTH]])
              for i in range(0, len(signatures), WIDTH)]
    require(all(len(f) <= LIMIT for f in frames), "frame size")
    return _pin(cfg, message, len(signatures), frames), frames


def announcement(cfg, message, round_number, source, count, pin):
    """Statement signed by the guardian offering the certificate parts."""
    view = config_view(cfg)
    require(view.geometry.rule == AQ7, "certificate parts require AQ7")
    require(type(source) is str and source in view.eligible, "announcement source")
    require(integer(round_number) and integer(count, 1, view.geometry.n)
            and hexstr(pin, 32), "announcement header")
    return [_domain(cfg), "offer", cfg.digest, round_number, source, H(message), count, pin]


class Receiver:
    def __init__(self, cfg, message, count, pin):
        self.view = config_view(cfg)
        require(self.view.geometry.rule == AQ7, "certificate parts require AQ7")
        require(integer(count, 1, self.view.geometry.n) and hexstr(pin, 32), "certificate header")
        self.cfg = cfg
        self.message = canonical(encode(message))
        self.count = count
        self.pin = pin
        self.parts = (count + WIDTH - 1) // WIDTH
        self._frames = {}
        self._closed = False

    def add(self, frame):
        require(not self._closed, "closed")
        require(type(frame) is bytes and 0 < len(frame) <= LIMIT, "frame size")
        part = canonical(frame)
        require(type(part) is list and len(part) == 2, "part")
        index, rows = part
        require(integer(index, 0, self.parts - 1) and index not in self._frames, "part index")
        require(type(rows) is list and len(rows) == min(WIDTH, self.count - index * WIDTH), "rows")
        for row in rows:
            require(type(row) is list and len(row) == 2 and type(row[0]) is str
                    and row[0] in self.view.eligible and hexstr(row[1], pq.DSA_SIG), "signature row")
        self._frames[index] = frame

    @property
    def buffered_bytes(self):
        return sum(map(len, self._frames.values()))

    def abort(self):
        self._closed = True
        self._frames.clear()

    def finish(self):
        require(not self._closed and len(self._frames) == self.parts, "incomplete")
        try:
            frames = [self._frames[i] for i in range(self.parts)]
            require(_pin(self.cfg, self.message, self.count, frames) == self.pin, "foreign parts")
            signatures = [row for frame in frames for row in canonical(frame)[1]]
            _check_quorum(self.cfg, self.message, signatures, "received certificate")
            return signatures
        finally:
            self.abort()


class RoundDownloads:
    """Bound downloads for one locally selected AQ7 statement and round."""

    def __init__(self, cfg, message, round_number):
        require(integer(round_number), "download round")
        self.cfg = cfg
        self.message = canonical(encode(message))
        self.round_number = round_number
        self._active = {}
        self._closed = False

    def open(self, source, count, pin, signature, *, resume=False):
        require(not self._closed, "download round closed")
        offer = announcement(self.cfg, self.message, self.round_number, source, count, pin)
        existing = self._active.get(source)
        if existing is not None:
            require(resume, "source already downloading")
            require((existing.count, existing.pin) == (count, pin), "different retry offer")
        else:
            require(len(self._active) < MAX_ACTIVE_DOWNLOADS, "certificate download slots full")
        require(pq.verify(config_view(self.cfg).key_of[source], offer, signature), "announcement signature")
        if existing is None:
            self._active[source] = Receiver(self.cfg, self.message, count, pin)

    def _receiver(self, source):
        require(type(source) is str and source in self._active, "no download from source")
        return self._active[source]

    def add(self, source, frame):
        self._receiver(source).add(frame)

    def missing(self, source):
        receiver = self._receiver(source)
        return [i for i in range(receiver.parts) if i not in receiver._frames]

    def buffered_bytes(self, source):
        return self._receiver(source).buffered_bytes

    def finish(self, source):
        receiver = self._receiver(source)
        try:
            return receiver.finish()
        finally:
            self.abort(source)

    def abort(self, source):
        self._receiver(source).abort()
        del self._active[source]

    def close(self):
        for receiver in self._active.values():
            receiver.abort()
        self._active.clear()
        self._closed = True
