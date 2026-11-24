"""Background CPU / RAM sampler for the monitor process."""

from __future__ import annotations

import threading
import time

import psutil


class ResourceSampler(threading.Thread):
    """Samples CPU% (of one logical core) and RSS of a process at a fixed interval."""

    def __init__(self, pid: int, interval_s: float = 0.1):
        super().__init__(daemon=True)
        self.proc = psutil.Process(pid)
        self.interval = interval_s
        self.samples: list[dict] = []
        self.marks: list[tuple[int, str]] = []
        self._stop_evt = threading.Event()
        self.cpu_times_start: float | None = None
        self.cpu_times_end: float | None = None

    def _cpu_total(self) -> float:
        t = self.proc.cpu_times()
        return t.user + t.system

    def mark(self, label: str) -> None:
        self.marks.append((time.time_ns(), label))

    def run(self) -> None:
        try:
            self.cpu_times_start = self._cpu_total()
            self.proc.cpu_percent(None)
            while not self._stop_evt.wait(self.interval):
                with self.proc.oneshot():
                    self.samples.append({
                        "ts_ns": time.time_ns(),
                        "cpu_percent": self.proc.cpu_percent(None),
                        "rss_bytes": self.proc.memory_info().rss,
                    })
            self.cpu_times_end = self._cpu_total()
        except psutil.NoSuchProcess:
            pass

    def stop(self) -> None:
        self._stop_evt.set()
        self.join(timeout=5)
