"""Portable advisory file lock with the fcntl.flock interface.

macOS/Linux use fcntl unchanged. Windows (development machines only) falls back to
msvcrt byte-range locking on the first byte, which is enough for the engine's
single-writer lock files. Usage stays ``flock(fh, LOCK_EX | LOCK_NB)``.
"""
from __future__ import annotations

try:  # POSIX: the real thing, identical semantics to before.
    from fcntl import LOCK_EX, LOCK_NB, LOCK_SH, LOCK_UN, flock  # noqa: F401
except ImportError:  # pragma: no cover - exercised on Windows only
    import msvcrt
    import os
    import time

    LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN = 1, 2, 4, 8

    def _fd(f):
        return f if isinstance(f, int) else f.fileno()

    def flock(f, op):
        fd = _fd(f)
        pos = os.lseek(fd, 0, os.SEEK_CUR)
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            if op & LOCK_UN:
                try:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
                return
            if op & LOCK_NB:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                except OSError as exc:
                    raise BlockingIOError(*exc.args) from exc
                return
            while True:  # blocking: LK_LOCK gives up after ~10 s, so retry.
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    return
                except OSError:
                    time.sleep(0.05)
        finally:
            os.lseek(fd, pos, os.SEEK_SET)
