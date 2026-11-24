"""Integrity helpers."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

CHUNK = 1024 * 1024


def sha256_file(path: Path | str) -> tuple[str, float]:
    """Return (hex digest, seconds spent hashing)."""
    t0 = time.perf_counter()
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(CHUNK):
            h.update(chunk)
    return h.hexdigest(), time.perf_counter() - t0


def try_hash(path: Path | str) -> tuple[str | None, int | None, float, str | None]:
    """Hash a file that may be missing or locked.

    Returns (digest|None, size|None, seconds, error|None). Errors are returned,
    not raised, because files can legitimately disappear between an event and
    its processing.
    """
    t0 = time.perf_counter()
    try:
        p = Path(path)
        size = p.stat().st_size
        digest, _ = sha256_file(p)
        return digest, size, time.perf_counter() - t0, None
    except FileNotFoundError:
        return None, None, time.perf_counter() - t0, "not_found"
    except OSError as exc:  # e.g. sharing violation on Windows
        return None, None, time.perf_counter() - t0, f"{type(exc).__name__}: {exc}"
