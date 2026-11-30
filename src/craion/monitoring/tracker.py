"""Canary identity tracking across rename and move (improvement I1).

Problem (baseline F2, W3, W6): the v1 registry maps canaries by their original
path only. After one rename or move, later changes to the canary produced no
event at all (0/100 follow-up operations on Linux and on Windows). On Windows a
move into another folder is reported only as ``deleted``, with no destination.

The tracker keeps:

* the canary's *current* path (updated on rename/move events), and
* the canary's *file identity* ``(st_dev, st_ino)``. On NTFS ``st_ino`` is the
  file index, so it survives renames and same-volume moves.

A ``created`` event at an unknown path whose file identity matches a canary is
recognised as that canary having been moved there (the Windows case).
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from craion.canary.registry import Registry, norm_path

FileId = tuple[int, int]


def file_id(path: str | Path) -> FileId | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    if not st.st_ino:
        return None  # filesystem without stable file ids
    return (st.st_dev, st.st_ino)


class CanaryTracker:
    def __init__(self, registry: Registry):
        self.registry = registry
        self._lock = threading.RLock()
        self.current: dict[str, str] = {}          # canary_id -> current absolute path
        self.by_path: dict[str, str] = {}          # norm path -> canary_id
        self.by_fid: dict[FileId, str] = {}        # file id -> canary_id
        self.fid_of: dict[str, FileId] = {}        # canary_id -> file id
        self.missing: dict[str, int] = {}          # canary_id -> monotonic ns when reported absent
        self.size_of: dict[str, int] = {}          # canary_id -> last known size
        self.match_window_ns = int(10e9)           # deletion -> re-appearance window for id matching
        for rec in registry:
            p = str(rec.path(registry.research_dir))
            self._set_path(rec.canary_id, p)
            self.size_of[rec.canary_id] = rec.size_bytes
            fid = file_id(p)
            if fid:
                self._set_fid(rec.canary_id, fid)

    # -- internal (call with lock held) --------------------------------------
    def _set_path(self, cid: str, path: str) -> None:
        old = self.current.get(cid)
        if old is not None:
            self.by_path.pop(norm_path(old), None)
        self.current[cid] = path
        self.by_path[norm_path(path)] = cid

    def _set_fid(self, cid: str, fid: FileId) -> None:
        old = self.fid_of.get(cid)
        if old is not None and self.by_fid.get(old) == cid:
            self.by_fid.pop(old, None)
        self.fid_of[cid] = fid
        self.by_fid[fid] = cid

    # -- public ---------------------------------------------------------------
    def lookup(self, path: str | None) -> str | None:
        if not path:
            return None
        with self._lock:
            return self.by_path.get(norm_path(path))

    def path_of(self, cid: str) -> str:
        with self._lock:
            return self.current[cid]

    def moved(self, cid: str, new_path: str) -> None:
        with self._lock:
            self._set_path(cid, new_path)
            self.missing.pop(cid, None)
            fid = file_id(new_path)
            if fid:
                self._set_fid(cid, fid)

    def deleted(self, cid: str) -> None:
        with self._lock:
            self.missing[cid] = time.monotonic_ns()

    def set_size(self, cid: str, size: int | None) -> None:
        if size is not None:
            with self._lock:
                self.size_of[cid] = size

    def replaced(self, cid: str, path: str) -> None:
        """A new file now occupies the canary's path; it has a new file id."""
        with self._lock:
            self.missing.pop(cid, None)
            fid = file_id(path)
            if fid:
                self._set_fid(cid, fid)

    def match_created(self, path: str) -> str | None:
        """Return the canary that re-appeared at ``path`` after a reported deletion, if any.

        Accepted only if (a) the new file's identity equals the canary's,
        (b) the canary was reported deleted within ``match_window_ns``, and
        (c) the sizes agree. (b) and (c) guard against inode reuse on Linux,
        where a new, unrelated file can receive a just-freed inode number.
        """
        fid = file_id(path)
        if fid is None:
            return None
        try:
            size = os.path.getsize(path)
        except OSError:
            return None
        with self._lock:
            cid = self.by_fid.get(fid)
            if cid is None or norm_path(self.current[cid]) == norm_path(path):
                return None
            gone = self.missing.get(cid)
            if gone is None or time.monotonic_ns() - gone > self.match_window_ns:
                return None
            if self.size_of.get(cid) not in (None, size):
                return None
            return cid

    def snapshot(self) -> dict[str, str]:
        with self._lock:
            return dict(self.current)
