"""Storage guard (v0.22).

Measures free bytes on the data directory's file system and the growth of
the node's own files, estimates the remaining run time, and stops new
signatures *before* the medium is critically full.

* ``ok``       free space above the warning threshold
* ``warn``     below ``warn_bytes`` or less than ``warn_hours`` of growth left
* ``critical`` below ``halt_bytes``: the guardian signer is paused, no new
               vote, readiness or acceptance signature is released

Pausing is safe: a guardian that does not sign behaves like a crashed one,
which the quorum tolerates. Signing into a journal that might not persist
is unsafe (an equivocation after restart). The guard never deletes data.
Every journal write in the signer still happens before release, so an
``ENOSPC`` that hits between two guard samples aborts the signature too.
"""
from __future__ import annotations

import os
import time

GIB = 1024 ** 3
MIB = 1024 ** 2


def tree_bytes(path: str) -> tuple[int, int]:
    """(allocated bytes on disk, logical bytes) of every regular file below path."""
    alloc = logical = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                st = os.lstat(os.path.join(root, name))
            except OSError:
                continue
            if os.path.isfile(os.path.join(root, name)):
                alloc += st.st_blocks * 512
                logical += st.st_size
    return alloc, logical


class DiskGuard:
    def __init__(self, path: str, *, warn_bytes: int = 2 * GIB, halt_bytes: int = 512 * MIB,
                 warn_hours: float = 24.0, statvfs=os.statvfs, measure=tree_bytes, window: int = 64):
        if halt_bytes <= 0 or warn_bytes < halt_bytes:
            raise ValueError("thresholds: 0 < halt_bytes <= warn_bytes")
        self.path = path
        self.warn_bytes, self.halt_bytes, self.warn_hours = warn_bytes, halt_bytes, warn_hours
        self._statvfs, self._measure = statvfs, measure
        self.samples: list[tuple[float, int, int]] = []    # (t, own allocated bytes, free bytes)
        self.window = window
        self.state = "unknown"
        self.last: dict = {}

    def free_bytes(self) -> int:
        st = self._statvfs(self.path)
        return st.f_bavail * st.f_frsize

    def sample(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        free = self.free_bytes()
        own, logical = self._measure(self.path)
        self.samples.append((now, own, free))
        del self.samples[:-self.window]
        rate = self.growth_rate()
        hours = None if not rate or rate <= 0 else max(0.0, (free - self.halt_bytes) / rate / 3600)
        if free <= self.halt_bytes:
            state = "critical"
        elif free <= self.warn_bytes or (hours is not None and hours < self.warn_hours):
            state = "warn"
        else:
            state = "ok"
        self.state = state
        self.last = {"state": state, "free_bytes": free, "own_allocated_bytes": own, "own_logical_bytes": logical,
                     "growth_bytes_per_hour": None if rate is None else round(rate * 3600),
                     "hours_until_halt": None if hours is None else round(hours, 2),
                     "warn_bytes": self.warn_bytes, "halt_bytes": self.halt_bytes, "samples": len(self.samples)}
        return self.last

    def growth_rate(self) -> float | None:
        """Own allocated bytes per second over the sample window (None until two samples)."""
        if len(self.samples) < 2:
            return None
        (t0, b0, _), (t1, b1, _) = self.samples[0], self.samples[-1]
        if t1 <= t0:
            return None
        return (b1 - b0) / (t1 - t0)

    def apply(self, signer) -> None:
        """Pause or resume the signer according to the current state."""
        if signer is None:
            return
        if self.state == "critical":
            signer.pause(f"free space {self.last.get('free_bytes')} <= {self.halt_bytes} bytes")
        elif (signer.paused is not None and signer.paused.startswith("free space")
              and self.last.get("free_bytes", 0) > self.halt_bytes * 5 // 4):     # hysteresis
            signer.resume()
