"""Integration tests: start a real watchdog observer on a temporary research directory."""

from __future__ import annotations

import os
import sys
import time

import pytest

from craion.canary.generator import generate_canaries
from craion.cli import main
from craion.logging.event_log import export_events_csv, read_jsonl
from craion.monitoring.monitor import CanaryMonitor

pytestmark = pytest.mark.integration


def _wait_for(pred, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture()
def running(cfg):
    cfg = cfg.with_overrides(canary={"formats": ["txt"], "quantity_per_format": 6, "target_size_bytes": 4096})
    reg = generate_canaries(cfg)
    mon = CanaryMonitor(cfg, reg)
    mon.start()
    time.sleep(0.3)
    yield cfg, reg, mon
    mon.stop()


def _events(cfg):
    return [r for r in read_jsonl(cfg.logging.events_path) if r.get("record_type") == "event"]


def test_detects_modification_deletion_rename(running):
    cfg, reg, mon = running
    recs = list(reg)
    root = reg.research_dir
    with open(recs[0].path(root), "ab") as fh:
        fh.write(b"test\n")
    os.remove(recs[1].path(root))
    os.rename(recs[2].path(root), recs[2].path(root).with_name("renamed.txt"))
    os.replace(recs[3].path(root), cfg.research.scratch_dir / "moved.txt")
    # Platform difference measured in the baseline: on Windows (ReadDirectoryChangesW) a move into
    # another directory is reported as a deletion, not as a move. See docs/baseline_findings.md.
    expected = {"modified", "deleted", "renamed"} | ({"moved"} if sys.platform != "win32" else set())
    assert _wait_for(lambda: expected <= {e["event_type"] for e in _events(cfg)})
    ev = _events(cfg)
    by = {e["canary_id"]: e for e in ev}
    mod = next(e for e in ev if e["canary_id"] == recs[0].canary_id and e["event_type"] == "modified")
    assert mod["alert"] and mod["integrity_changed"] is True
    assert mod["previous_hash"] == recs[0].sha256 and mod["current_hash"] != recs[0].sha256
    assert mod["current_size"] == recs[0].size_bytes + 5
    assert by[recs[1].canary_id]["event_type"] == "deleted"
    assert all(e["process"] == "unavailable" and e["user"] == "unavailable" for e in ev)
    assert all(not os.path.isabs(e["file_path"]) for e in ev)


def test_atomic_replace_is_detected(running):
    cfg, reg, mon = running
    rec = list(reg)[4]
    target = rec.path(reg.research_dir)
    tmp = target.with_name("tmp_replacement.txt")
    tmp.write_text("synthetic replacement")
    os.replace(tmp, target)
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id and e["event_type"] == "replaced"
                                 for e in _events(cfg)))


def test_non_canary_activity_does_not_alert(running):
    cfg, reg, mon = running
    decoy = cfg.research.canary_dir / "unrelated.txt"
    decoy.write_text("x")
    decoy.unlink()
    with open(list(reg)[5].path(reg.research_dir), "rb") as fh:
        fh.read()
    time.sleep(0.8)
    assert not any(e["alert"] for e in _events(cfg))


def test_csv_export(running, tmp_path):
    cfg, reg, mon = running
    with open(list(reg)[0].path(reg.research_dir), "ab") as fh:
        fh.write(b"x")
    assert _wait_for(lambda: len(_events(cfg)) > 0)
    n = export_events_csv(read_jsonl(cfg.logging.events_path), tmp_path / "e.csv")
    assert n >= 1 and (tmp_path / "e.csv").read_text().startswith("event_seq,")


def test_cli_generate_list_verify(cfg, tmp_path, capsys):
    import yaml
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(cfg.raw))
    assert main(["--config", str(path), "generate"]) == 0
    assert main(["--config", str(path), "list"]) == 0
    assert main(["--config", str(path), "verify"]) == 0
    first = next(cfg.research.canary_dir.iterdir())
    with open(first, "ab") as fh:
        fh.write(b"x")
    assert main(["--config", str(path), "verify"]) == 1
    assert "CHANGED" in capsys.readouterr().out
