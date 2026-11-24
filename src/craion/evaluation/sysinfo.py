"""Record experimental conditions: software versions and hardware information."""

from __future__ import annotations

import datetime as _dt
import importlib.metadata as md
import os
import platform
import sys

import psutil

from craion import __version__

_PKGS = ["watchdog", "reportlab", "python-docx", "openpyxl", "pandas", "matplotlib", "psutil", "PyYAML", "pytest"]


def collect() -> dict:
    versions = {}
    for p in _PKGS:
        try:
            versions[p] = md.version(p)
        except md.PackageNotFoundError:
            versions[p] = None
    vm = psutil.virtual_memory()
    try:
        freq = psutil.cpu_freq()
        freq_mhz = round(freq.max or freq.current, 1) if freq else None
    except Exception:
        freq_mhz = None
    return {
        "collected_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "craion_version": __version__,
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "os": platform.system(),
        "os_release": platform.release(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
        "cpu_logical": psutil.cpu_count(logical=True),
        "cpu_physical": psutil.cpu_count(logical=False),
        "cpu_freq_mhz": freq_mhz,
        "ram_total_gb": round(vm.total / 2**30, 2),
        "filesystem_note": "see docs/methodology.md; filesystem type not auto-detected",
        "packages": versions,
        "pid": os.getpid(),
    }
