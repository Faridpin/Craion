"""Lightweight watchdog-based monitoring agent for registered canary files.

The agent only *observes, records and reports*. It never terminates
processes, quarantines files or changes any system setting.

Process and user attribution: watchdog (inotify on Linux,
ReadDirectoryChangesW on Windows, FSEvents on macOS) does not expose the
responsible process or user, so every record states ``"unavailable"``.
"""

from __future__ import annotations

import datetime as _dt
import logging
import os
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

from craion import __version__
from craion.canary.registry import CanaryRecord, Registry, norm_path
from craion.config import Config
from craion.detection.rules import BaselineRule
from craion.logging.event_log import EventLogger
from craion.monitoring.hashing import try_hash

log = logging.getLogger("craion.monitor")

UNAVAILABLE = "unavailable"

# watchdog event_type -> CRAION raw type name
_RAW = {"modified": "modified", "deleted": "deleted", "moved": "moved", "created": "created",
        "closed": "closed_write", "closed_no_write": "closed_no_write", "opened": "opened"}


def _iso(ts_ns: int) -> str:
    return _dt.datetime.fromtimestamp(ts_ns / 1e9, tz=_dt.timezone.utc).isoformat(timespec="microseconds")


class CanaryEventHandler(FileSystemEventHandler):
    def __init__(self, registry: Registry, logger: EventLogger, cfg: Config):
        super().__init__()
        self.registry = registry
        self.index = registry.path_index()
        self.logger = logger
        self.cfg = cfg
        self.rule = BaselineRule()
        self.ignore = set(cfg.monitoring.ignore_event_types)
        self.research_dir = registry.research_dir
        self._seq = 0
        self._seq_lock = threading.Lock()
        self.stats: Counter[str] = Counter()

    # -- helpers -------------------------------------------------------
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

    def _lookup(self, p: str | None) -> CanaryRecord | None:
        return self.index.get(norm_path(p)) if p else None

    # -- main entry point ---------------------------------------------
    def on_any_event(self, event: FileSystemEvent) -> None:
        ts_ns = time.time_ns()
        t0 = time.perf_counter()
        try:
            if event.is_directory:
                return
            raw = _RAW.get(event.event_type, event.event_type)
            self.stats[f"raw:{raw}"] += 1
            if raw in self.ignore:
                return
            src = os.fsdecode(event.src_path)
            dest = os.fsdecode(event.dest_path) if getattr(event, "dest_path", "") else None
            for record, kind, path_for_hash in self._classify(raw, src, dest):
                self._emit(ts_ns, t0, raw, kind, record, src, dest, path_for_hash)
            if not self._lookup(src) and not self._lookup(dest):
                self.stats["non_canary_events"] += 1
        except Exception:  # never let the observer thread die
            log.exception("Error while processing event %r", event)
            self.stats["handler_errors"] += 1

    def _classify(self, raw: str, src: str, dest: str | None) -> list[tuple[CanaryRecord, str, str | None]]:
        out: list[tuple[CanaryRecord, str, str | None]] = []
        src_rec, dest_rec = self._lookup(src), self._lookup(dest)
        if raw == "moved":
            if src_rec:
                same_dir = dest is not None and os.path.dirname(os.path.abspath(dest)) == os.path.dirname(os.path.abspath(src))
                out.append((src_rec, "renamed" if same_dir else "moved", dest))
            if dest_rec and dest_rec is not src_rec:
                out.append((dest_rec, "replaced", dest))
        elif raw == "created":
            if src_rec:
                out.append((src_rec, "replaced", src))
        elif src_rec:
            out.append((src_rec, raw, None if raw == "deleted" else src))
        return out

    def _emit(self, ts_ns: int, t0: float, raw: str, kind: str, rec: CanaryRecord,
              src: str, dest: str | None, path_for_hash: str | None) -> None:
        cur_hash = cur_size = None
        hash_time = 0.0
        error = None
        if path_for_hash and self.cfg.monitoring.hash_on_event:
            cur_hash, cur_size, hash_time, error = try_hash(path_for_hash)
        integrity_changed: bool | None
        if kind == "deleted" or (kind in ("renamed", "moved") and error == "not_found"):
            integrity_changed = None
        elif cur_hash is None:
            integrity_changed = None
        else:
            integrity_changed = cur_hash != rec.sha256
        decision = self.rule.evaluate(kind, True, integrity_changed)
        seq = self._next_seq()
        name = Path(rec.relative_path).name
        msg = (f"[CRAION ALERT #{seq}] {_iso(ts_ns)} canary '{name}' ({rec.file_format}, id={rec.canary_id[:8]}) "
               f"{kind.upper()} - {decision.reason}. process={UNAVAILABLE} user={UNAVAILABLE}")
        self.stats[f"type:{kind}"] += 1
        if decision.alert:
            self.stats["alerts"] += 1
        record: dict[str, Any] = {
            "record_type": "event",
            "event_seq": seq,
            "timestamp": _iso(ts_ns),
            "ts_ns": ts_ns,
            "canary_id": rec.canary_id,
            "file_path": self._rel(src),
            "dest_path": self._rel(dest),
            "file_format": rec.file_format,
            "raw_event_type": raw,
            "event_type": kind,
            "previous_hash": rec.sha256,
            "current_hash": cur_hash,
            "previous_size": rec.size_bytes,
            "current_size": cur_size,
            "integrity_changed": integrity_changed,
            "alert": decision.alert,
            "alert_message": msg if decision.alert else "",
            "rule": self.rule.name,
            "process": UNAVAILABLE,
            "user": UNAVAILABLE,
            "hash_time_s": round(hash_time, 9),
            "processing_time_s": round(time.perf_counter() - t0, 9),
            "error": error,
        }
        record["emitted_ts_ns"] = time.time_ns()  # alert emission time (after hashing)
        self.logger.write(record)


class CanaryMonitor:
    """Owns the observer thread and the event logger."""

    def __init__(self, cfg: Config, registry: Registry, events_path: Path | None = None,
                 observer_kind: str = "auto"):
        self.cfg = cfg
        self.registry = registry
        self.events_path = events_path or cfg.logging.events_path
        self.logger = EventLogger(self.events_path, terminal_alerts=cfg.logging.terminal_alerts)
        self.handler = CanaryEventHandler(registry, self.logger, cfg)
        self.observer = PollingObserver() if observer_kind == "polling" else Observer()
        self.observer_kind = observer_kind
        self._started_ns: int | None = None

    def _status(self, status: str, **extra: Any) -> None:
        ts = time.time_ns()
        self.logger.write({"record_type": "status", "status": status, "timestamp": _iso(ts), "ts_ns": ts,
                           "pid": os.getpid(), "craion_version": __version__, **extra})

    def start(self) -> None:
        watch_dir = self.registry.research_dir
        self.observer.schedule(self.handler, str(watch_dir), recursive=self.cfg.monitoring.recursive)
        t0 = time.perf_counter()
        self.observer.start()
        self._started_ns = time.time_ns()
        self._status("ready", canaries=len(self.registry), observer=type(self.observer).__name__,
                     startup_s=round(time.perf_counter() - t0, 6))

    def stop(self) -> None:
        try:
            self.observer.stop()
            self.observer.join(timeout=10)
        finally:
            self._status("stopped", stats=dict(self.handler.stats))
            self.logger.close()

    def run(self, duration_s: float | None = None, stop_file: Path | None = None, poll_s: float = 0.05) -> dict:
        self.start()
        deadline = time.monotonic() + duration_s if duration_s else None
        last_status = time.monotonic()
        try:
            while True:
                if stop_file is not None and stop_file.exists():
                    break
                if deadline is not None and time.monotonic() >= deadline:
                    break
                interval = self.cfg.monitoring.status_interval_s
                if interval and time.monotonic() - last_status >= interval:
                    print(f"[CRAION] monitoring {len(self.registry)} canaries; stats={dict(self.handler.stats)}",
                          flush=True)
                    last_status = time.monotonic()
                time.sleep(poll_s)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()
        return dict(self.handler.stats)
