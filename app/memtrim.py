"""Give freed memory back to the operating system.

The server runs on a 512 MB instance. Python frees objects, but glibc keeps the freed heap pages
(spread over one arena per thread), so the process size only ever ratchets up after each big job
or burst of page requests until Render restarts it for exceeding the limit (5, 6 and 11 Dec 2026).
trim() runs a garbage collection and asks glibc to return free pages; the scheduler calls it after
every job and every 5 minutes.
"""
from __future__ import annotations

import ctypes
import gc
import logging

log = logging.getLogger("vigiradar.memtrim")
try:
    _libc = ctypes.CDLL("libc.so.6")
except OSError:                      # not glibc (e.g. macOS in development)
    _libc = None


def rss_mb() -> float:
    try:
        with open("/proc/self/status") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


def trim() -> float:
    gc.collect()
    if _libc is not None:
        try:
            _libc.malloc_trim(0)
        except Exception:
            pass
    return rss_mb()
