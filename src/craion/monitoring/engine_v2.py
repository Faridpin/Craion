"""CRAION v2.0 monitoring engine.

Implements the improvements approved after the v1.0 baseline evaluation:

* I1  canary identity tracking across rename/move           (``tracker.CanaryTracker``)
* I2  integrity-aware severities                            (``detection.rules_v2``)
* I3  per-canary incident correlation / alert de-duplication (``detection.incidents``)
* I4  asynchronous, coalesced hashing off the observer thread (this module)
* I7  startup integrity check + periodic stat-based sweep     (this module)

The v1.0 engine (``monitoring.monitor``) is unchanged and remains selectable,
so both versions stay independently reproducible.

As in v1.0 the agent only observes, records and reports. Process and user
attribution remain unavailable from the monitoring backend.
"""

from __future__ import annotations

import datetime as _dt
import logging
import os
import threading
import time
import zlib
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

from craion import __version__
from craion.canary.registry import Registry
from craion.config import Config
from craion.detection.incidents import IncidentManager
from craion.detection.rules_v2 import IntegrityAwareRule
from craion.logging.event_log import EventLogger
from craion.monitoring.hashing import try_hash
from craion.monitoring.tracker import CanaryTracker

log = logging.getLogger("craion.monitor.v2")
UNAVAILABLE = "unavailable"
_RAW = {"modified": "modified", "deleted": "deleted", "moved": "moved", "created": "created",
        "closed": "closed_write", "closed_no_write": "closed_no_write", "opened": "opened"}
HASH_KINDS = frozenset({"modified", "closed_write", "attrib", "replaced"})
COALESCABLE = frozenset({"modified", "closed_write", "attrib"})  # content events of one canary: hash once


def _iso(ts_ns: int) -> str:
    return _dt.datetime.fromtimestamp(ts_ns / 1e9, tz=_dt.timezone.utc).isoformat(timespec="microseconds")


@dataclass
class Job:
    canary_id: str
    kind: str
    ts_ns: int                          # earliest observation time covered by this job
    raw_types: list[str]
    src: str | None = None
    dest: str | None = None
    hash_path: str | None = None
    source: str = "event"               # event | sweep | startup
    merged: int = 1
    precomputed: tuple[str | None, int | None, float, str | None] | None = None
    started: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


class WorkerPool:
    """Hash workers. Jobs for one canary always go to the same worker (ordering);
    a pending hash job for a canary absorbs further hash jobs for it (coalescing)."""

    def __init__(self, n: int, process):
        self.n = max(1, n)
        self.process = process
        self.queues = [deque() for _ in range(self.n)]
        self.conds = [threading.Condition() for _ in range(self.n)]
        self.last_job: list[dict[str, Job]] = [dict() for _ in range(self.n)]
        self.stop_flag = False
        self.threads = [threading.Thread(target=self._run, args=(i,), daemon=True, name=f"craion-hash-{i}")
                        for i in range(self.n)]
        self.coalesced = 0
        self.max_depth = 0

    def start(self) -> None:
        for t in self.threads:
            t.start()

    def submit(self, job: Job) -> None:
        i = zlib.crc32(job.canary_id.encode()) % self.n
        with self.conds[i]:
            last = self.last_job[i].get(job.canary_id)
            if (last is not None and not last.started
                    and last.kind in COALESCABLE and job.kind in COALESCABLE and job.precomputed is None):
                last.merged += 1
                if job.raw_types[0] not in last.raw_types:
                    last.raw_types.append(job.raw_types[0])
                self.coalesced += 1
                return
            self.queues[i].append(job)
            self.last_job[i][job.canary_id] = job
            self.max_depth = max(self.max_depth, len(self.queues[i]))
            self.conds[i].notify()

    def _run(self, i: int) -> None:
        q, cond = self.queues[i], self.conds[i]
        while True:
            with cond:
                while not q and not self.stop_flag:
                    cond.wait(0.5)
                if not q and self.stop_flag:
                    return
                job = q.popleft()
                job.started = True
                if self.last_job[i].get(job.canary_id) is job:
                    del self.last_job[i][job.canary_id]
            try:
                self.process(job)
            except Exception:
                log.exception("worker failed on %r", job)

    def drain_and_stop(self, timeout: float = 10.0) -> None:
        end = time.monotonic() + timeout
        while any(self.queues) and time.monotonic() < end:
            time.sleep(0.05)
        self.stop_flag = True
        for c in self.conds:
            with c:
                c.notify_all()
        for t in self.threads:
            t.join(timeout=2)


class V2Handler(FileSystemEventHandler):
    def __init__(self, engine: "CanaryMonitorV2"):
        super().__init__()
        self.e = engine

    def on_any_event(self, event: FileSystemEvent) -> None:
        ts_ns = time.time_ns()
        try:
            if event.is_directory:
                return
            raw = _RAW.get(event.event_type, event.event_type)
            self.e.stats[f"raw:{raw}"] += 1
            if raw in self.e.ignore:
                return
            src = os.fsdecode(event.src_path)
            dest = os.fsdecode(event.dest_path) if getattr(event, "dest_path", "") else None
            jobs = self.e.classify(raw, src, dest, ts_ns)
            if not jobs:
                self.e.stats["non_canary_events"] += 1
            for j in jobs:
                self.e.pool.submit(j)
        except Exception:
            log.exception("Error while processing event %r", event)
            self.e.stats["handler_errors"] += 1


class CanaryMonitorV2:
    engine_name = "v2"

    def __init__(self, cfg: Config, registry: Registry, events_path: Path | None = None, observer_kind: str = "auto"):
        self.cfg = cfg
        self.v2 = cfg.v2
        self.registry = registry
        self.research_dir = registry.research_dir
        self.events_path = events_path or cfg.logging.events_path
        self.logger = EventLogger(self.events_path, terminal_alerts=cfg.logging.terminal_alerts)
        self.tracker = CanaryTracker(registry)
        self.rule = IntegrityAwareRule()
        self.incidents = IncidentManager(self.v2.correlation_window_s)
        self.ignore = set(cfg.monitoring.ignore_event_types)
        self.stats: Counter[str] = Counter()
        self.pool = WorkerPool(self.v2.hash_workers, self._process)
        self.observer = PollingObserver() if observer_kind == "polling" else Observer()
        self._seq = 0
        self._seq_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self.known: dict[str, tuple[int, int]] = {}       # canary -> (size, mtime_ns) last examined
        self.reported_hash: dict[str, str] = {r.canary_id: r.sha256 for r in registry}
        self._stop = threading.Event()
        self._sweep_thread: threading.Thread | None = None

    # -- helpers --------------------------------------------------------------
    def _rel(self, p: str | None) -> str | None:
        if not p:
            return None
        try:
            return Path(os.path.abspath(p)).relative_to(self.research_dir).as_posix()
        except ValueError:
            return "<outside-research-dir>"

    def _next_seq(self) -> int:
        with self._seq_lock:
            self._seq += 1
            return self._seq

    def _status(self, status: str, **extra: Any) -> None:
        ts = time.time_ns()
        self.logger.write({"record_type": "status", "status": status, "timestamp": _iso(ts), "ts_ns": ts,
                           "pid": os.getpid(), "craion_version": __version__, "engine": self.engine_name, **extra})

    # -- classification (observer thread; cheap, no hashing) ------------------
    def classify(self, raw: str, src: str, dest: str | None, ts_ns: int) -> list[Job]:
        t = self.tracker
        jobs: list[Job] = []
        src_c, dest_c = t.lookup(src), t.lookup(dest)
        if raw == "moved":
            if src_c:
                same_dir = os.path.dirname(os.path.abspath(dest or "")) == os.path.dirname(os.path.abspath(src))
                kind = "renamed" if same_dir else "moved"
                if dest and not dest_c:
                    t.moved(src_c, dest)                       # I1: follow the canary
                jobs.append(Job(src_c, kind, ts_ns, [raw], src, dest))
            if dest_c and dest_c != src_c:
                t.replaced(dest_c, dest)
                jobs.append(Job(dest_c, "replaced", ts_ns, [raw], src, dest, hash_path=dest))
            elif dest and not src_c and not dest_c:
                moved_in = t.match_created(dest)
                if moved_in:
                    t.moved(moved_in, dest)
                    jobs.append(Job(moved_in, "moved", ts_ns, [raw], src, dest, extra={"matched_by": "file_id"}))
        elif raw == "created":
            if src_c:
                t.replaced(src_c, src)
                jobs.append(Job(src_c, "replaced", ts_ns, [raw], src, None, hash_path=src))
            else:
                moved_in = t.match_created(src)            # I1: Windows reports moves as delete + create
                if moved_in:
                    old = t.path_of(moved_in)
                    t.moved(moved_in, src)
                    jobs.append(Job(moved_in, "moved", ts_ns, [raw], old, src, extra={"matched_by": "file_id"}))
        elif src_c:
            if raw == "deleted":
                t.deleted(src_c)
                jobs.append(Job(src_c, "deleted", ts_ns, [raw], src))
            else:
                jobs.append(Job(src_c, raw, ts_ns, [raw], src, hash_path=src))
        return jobs

    # -- processing (worker threads) ------------------------------------------
    def _process(self, job: Job) -> None:
        t0 = time.perf_counter()
        rec = self.registry.get(job.canary_id)
        cur_hash = cur_size = None
        hash_time = 0.0
        error = None
        if job.precomputed is not None:
            cur_hash, cur_size, hash_time, error = job.precomputed
        elif job.kind in HASH_KINDS and job.hash_path:
            cur_hash, cur_size, hash_time, error = try_hash(job.hash_path)
        integrity: bool | None = None if cur_hash is None else cur_hash != rec.sha256
        if cur_hash is not None:
            with self._state_lock:
                self.reported_hash[job.canary_id] = cur_hash
                try:
                    st = os.stat(job.hash_path) if job.hash_path else None
                    if st:
                        self.known[job.canary_id] = (st.st_size, st.st_mtime_ns)
                except OSError:
                    pass
            self.tracker.set_size(job.canary_id, cur_size)
        decision = self.rule.evaluate(job.kind, integrity, error)
        inc, raise_alert = self.incidents.observe(job.canary_id, job.ts_ns, job.kind, decision.severity, decision.alert)
        seq = self._next_seq()
        name = Path(rec.relative_path).name
        msg = (f"[CRAION v2 ALERT #{inc.incident_id}] {_iso(job.ts_ns)} canary '{name}' ({rec.file_format}, "
               f"id={rec.canary_id[:8]}) {job.kind.upper()} [{decision.severity}] - {decision.reason}. "
               f"source={job.source} process={UNAVAILABLE} user={UNAVAILABLE}")
        self.stats[f"type:{job.kind}"] += 1
        self.stats[f"severity:{decision.severity}"] += 1
        if raise_alert:
            self.stats["alerts"] += 1
        record = {
            "record_type": "event",
            "engine": self.engine_name,
            "event_seq": seq,
            "timestamp": _iso(job.ts_ns),
            "ts_ns": job.ts_ns,
            "canary_id": rec.canary_id,
            "file_path": self._rel(job.src),
            "dest_path": self._rel(job.dest),
            "file_format": rec.file_format,
            "raw_event_type": "|".join(job.raw_types),
            "event_type": job.kind,
            "source": job.source,
            "merged_events": job.merged,
            "previous_hash": rec.sha256,
            "current_hash": cur_hash,
            "previous_size": rec.size_bytes,
            "current_size": cur_size,
            "integrity_changed": integrity,
            "severity": decision.severity,
            "incident_id": inc.incident_id,
            "alert": raise_alert,
            "alert_message": msg if raise_alert else "",
            "rule": self.rule.name,
            "process": UNAVAILABLE,
            "user": UNAVAILABLE,
            "hash_time_s": round(hash_time, 9),
            "processing_time_s": round(time.perf_counter() - t0, 9),
            "queue_delay_s": round((time.time_ns() - job.ts_ns) / 1e9 - (time.perf_counter() - t0), 9),
            "error": error,
            **job.extra,
        }
        record["emitted_ts_ns"] = time.time_ns()
        self.logger.write(record)

    # -- integrity sweep (I7) --------------------------------------------------
    def sweep_once(self, source: str, full_hash: bool) -> dict[str, int]:
        """Check every canary. Stat first; hash only if (size, mtime) changed or ``full_hash``."""
        counts = Counter()
        for cid, path in self.tracker.snapshot().items():
            counts["checked"] += 1
            try:
                st = os.stat(path)
            except FileNotFoundError:
                if cid not in self.tracker.missing:
                    self.tracker.deleted(cid)
                    counts["missing"] += 1
                    self.pool.submit(Job(cid, "missing", time.time_ns(), ["sweep"], path, source=source))
                continue
            except OSError:
                counts["stat_error"] += 1
                continue
            sig = (st.st_size, st.st_mtime_ns)
            with self._state_lock:
                unchanged = self.known.get(cid) == sig
            if unchanged and not full_hash:
                continue
            counts["hashed"] += 1
            h = try_hash(path)
            with self._state_lock:
                self.known[cid] = sig
                already = self.reported_hash.get(cid)
            if h[0] is not None and h[0] != already:
                counts["changed"] += 1
                self.pool.submit(Job(cid, "integrity", time.time_ns(), ["sweep"], path, hash_path=path,
                                     source=source, precomputed=h))
        return dict(counts)

    def _sweep_loop(self) -> None:
        if self.v2.startup_check:
            t0 = time.perf_counter()
            c = self.sweep_once("startup", full_hash=True)
            self._status("startup_check", duration_s=round(time.perf_counter() - t0, 6), **c)
        interval = self.v2.sweep_interval_s
        while interval > 0 and not self._stop.wait(interval):
            t0 = time.perf_counter()
            c = self.sweep_once("sweep", full_hash=False)
            self.stats["sweeps"] += 1
            self.stats["sweep_seconds_ms"] += int((time.perf_counter() - t0) * 1000)
            if c.get("missing") or c.get("changed"):
                self._status("sweep_findings", duration_s=round(time.perf_counter() - t0, 6), **c)

    # -- lifecycle -------------------------------------------------------------
    def start(self) -> None:
        self.pool.start()
        self.observer.schedule(V2Handler(self), str(self.research_dir), recursive=self.cfg.monitoring.recursive)
        t0 = time.perf_counter()
        self.observer.start()
        self._sweep_thread = threading.Thread(target=self._sweep_loop, daemon=True, name="craion-sweep")
        self._sweep_thread.start()
        self._status("ready", canaries=len(self.registry), observer=type(self.observer).__name__,
                     startup_s=round(time.perf_counter() - t0, 6),
                     v2={"correlation_window_s": self.v2.correlation_window_s, "hash_workers": self.v2.hash_workers,
                         "sweep_interval_s": self.v2.sweep_interval_s, "startup_check": self.v2.startup_check})

    def stop(self) -> None:
        try:
            self._stop.set()
            self.observer.stop()
            self.observer.join(timeout=10)
            if self._sweep_thread:
                self._sweep_thread.join(timeout=10)
            self.pool.drain_and_stop()
        finally:
            self.stats["coalesced_events"] = self.pool.coalesced
            self.stats["max_queue_depth"] = self.pool.max_depth
            self.stats["incidents"] = self.incidents.n_incidents
            self._status("stopped", stats=dict(self.stats))
            self.logger.close()

    def run(self, duration_s: float | None = None, stop_file: Path | None = None, poll_s: float = 0.05) -> dict:
        self.start()
        deadline = time.monotonic() + duration_s if duration_s else None
        try:
            while True:
                if stop_file is not None and stop_file.exists():
                    break
                if deadline is not None and time.monotonic() >= deadline:
                    break
                time.sleep(poll_s)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()
        return dict(self.stats)
