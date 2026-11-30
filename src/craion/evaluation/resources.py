"""Background CPU / RAM sampler for the monitor process.

The monitor's process *tree* is measured, not just the spawned PID: on Windows
a virtual-environment ``python.exe`` is a small launcher that starts the real
interpreter as a child process, so sampling only the spawned PID measures the
launcher (about 2.5 MiB, 0 % CPU). CPU% and RSS are summed over the spawned
process and all of its descendants.
"""

from __future__ import annotations

import threading
import time

import psutil


class ResourceSampler(threading.Thread):
    """Samples CPU% (of one logical core) and RSS of a process tree at a fixed interval."""

    def __init__(self, pid: int, interval_s: float = 0.1):
        super().__init__(daemon=True)
        self.proc = psutil.Process(pid)
        self.interval = interval_s
        self.samples: list[dict] = []
        self.marks: list[tuple[int, str]] = []
        self._stop_evt = threading.Event()
        self._known: dict[int, psutil.Process] = {}
        self.cpu_times_start: float | None = None
        self.cpu_times_end: float | None = None
        self.n_processes_seen = 0

    def _tree(self) -> list[psutil.Process]:
        try:
            procs = [self.proc] + self.proc.children(recursive=True)
        except psutil.NoSuchProcess:
            return []
        out = []
        for p in procs:
            if p.pid not in self._known:
                self._known[p.pid] = p
                try:
                    p.cpu_percent(None)  # prime the per-process CPU counter
                except psutil.Error:
                    continue
            out.append(self._known[p.pid])
        self.n_processes_seen = max(self.n_processes_seen, len(out))
        return out

    def _cpu_total(self) -> float:
        total = 0.0
        for p in self._tree():
            try:
                t = p.cpu_times()
                total += t.user + t.system
            except psutil.Error:
                pass
        return total

    def mark(self, label: str) -> None:
        self.marks.append((time.time_ns(), label))

    def run(self) -> None:
        self.cpu_times_start = self._cpu_total()
        while not self._stop_evt.wait(self.interval):
            cpu, rss, n = 0.0, 0, 0
            for p in self._tree():
                try:
                    with p.oneshot():
                        cpu += p.cpu_percent(None)
                        rss += p.memory_info().rss
                    n += 1
                except psutil.Error:
                    pass
            if n == 0:
                break
            self.samples.append({"ts_ns": time.time_ns(), "cpu_percent": cpu, "rss_bytes": rss, "n_processes": n})
        self.cpu_times_end = self._cpu_total() or self.cpu_times_end

    def stop(self) -> None:
        self._stop_evt.set()
        self.join(timeout=5)
