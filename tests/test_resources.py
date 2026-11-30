"""The resource sampler must measure the whole process tree (Windows venv launchers spawn a child)."""

from __future__ import annotations

import subprocess
import sys
import time

from craion.evaluation.resources import ResourceSampler

CHILD = "import time; x = b'x' * (40 * 1024 * 1024); time.sleep(3)"  # written bytes: resident on every OS
PARENT = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {CHILD!r}])"


def test_sampler_includes_child_processes():
    proc = subprocess.Popen([sys.executable, "-c", PARENT])
    try:
        time.sleep(0.8)
        s = ResourceSampler(proc.pid, interval_s=0.1)
        s.start()
        time.sleep(1.0)
        s.stop()
    finally:
        proc.wait(timeout=10)
    assert s.n_processes_seen >= 2
    assert max(x["rss_bytes"] for x in s.samples) > 40 * 1024 * 1024
