"""Structured JSON Lines logging, terminal alerts, error logging and CSV export."""

from __future__ import annotations

import csv
import json
import logging
import sys
import threading
from pathlib import Path
from typing import Any, Iterable, TextIO

CSV_FIELDS = [
    "event_seq", "timestamp", "ts_ns", "canary_id", "file_path", "dest_path", "file_format",
    "raw_event_type", "event_type", "previous_hash", "current_hash", "previous_size",
    "current_size", "integrity_changed", "alert", "alert_message", "process", "user",
    "hash_time_s", "processing_time_s", "error",
]


class EventLogger:
    """Thread-safe JSONL writer. Each record is flushed immediately."""

    def __init__(self, path: Path, terminal_alerts: bool = True, stream: TextIO | None = None):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = path.open("a", encoding="utf-8")
        self._lock = threading.Lock()
        self.terminal_alerts = terminal_alerts
        self.stream = stream or sys.stdout

    def write(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, separators=(",", ":"), default=str)
        with self._lock:
            self._fh.write(line + "\n")
            self._fh.flush()
            if self.terminal_alerts and record.get("alert"):
                print(record.get("alert_message", ""), file=self.stream, flush=True)

    def close(self) -> None:
        with self._lock:
            if not self._fh.closed:
                self._fh.close()

    def __enter__(self) -> "EventLogger":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read a JSONL file, skipping (and counting) malformed lines."""
    records: list[dict[str, Any]] = []
    if not path.is_file():
        return records
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                logging.getLogger("craion").warning("Skipping malformed JSONL line in %s", path)
    return records


def export_events_csv(records: Iterable[dict[str, Any]], out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in records:
            if r.get("record_type", "event") != "event":
                continue
            w.writerow(r)
            n += 1
    return n


def setup_error_logging(path: Path, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("craion")
    logger.setLevel(getattr(logging, level, logging.INFO))
    path.parent.mkdir(parents=True, exist_ok=True)
    target = str(path.resolve())
    if not any(isinstance(h, logging.FileHandler) and h.baseFilename == target for h in logger.handlers):
        fh = logging.FileHandler(path, encoding="utf-8")
        fh.setLevel(logging.WARNING)
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(fh)
    return logger
