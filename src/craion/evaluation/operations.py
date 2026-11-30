"""Labelled synthetic test operations.

Every operation is an ordinary filesystem call (append, truncate, rename,
copy, utime, ...) on disposable synthetic files inside the research
directory. Nothing here encrypts data, enumerates the system, spreads,
or imitates the operational behaviour of real ransomware. Overwrites use a
fixed, human-readable ASCII marker - not random or encrypted bytes.

Ground truth
------------
``label = 1`` (should alert): the operation changes a canary's content or
availability - append, overwrite, truncate, delete, rename, move, replace.

``label = 0`` (should not alert): the operation preserves canary content and
location - read, stat, copy-out, metadata-only timestamp/attribute changes,
opening for write without writing, and activity on non-canary decoy files.
This labelling is a methodological choice documented in docs/methodology.md.
"""

from __future__ import annotations

import os
import shutil
import stat
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from craion.canary.writers import write_txt
from craion.safety import assert_inside

MARKER = b"CRAION-SYNTHETIC-TEST-MODIFICATION\n"


@dataclass
class OpContext:
    research_dir: Path
    scratch_dir: Path


@dataclass
class OpSpec:
    name: str
    label: int                       # ground truth: 1 should alert, 0 should not
    expected_types: tuple[str, ...]  # CRAION event types that correctly describe the op
    targets_canary: bool = True
    func: Callable[[Path, OpContext], Path | None] = field(repr=False, default=lambda p, c: None)


def _append(p: Path, c: OpContext) -> Path:
    with open(assert_inside(p, c.research_dir), "ab") as fh:
        fh.write(MARKER)
    return p


def _overwrite_prefix(p: Path, c: OpContext) -> Path:
    with open(assert_inside(p, c.research_dir), "r+b") as fh:
        fh.seek(0)
        fh.write(MARKER)
    return p


def _truncate(p: Path, c: OpContext) -> Path:
    with open(assert_inside(p, c.research_dir), "r+b") as fh:
        fh.truncate(max(0, os.path.getsize(p) // 2))
    return p


def _delete(p: Path, c: OpContext) -> None:
    os.remove(assert_inside(p, c.research_dir))
    return None


def _rename(p: Path, c: OpContext) -> Path:
    dst = assert_inside(p.with_name(p.name + ".renamed"), c.research_dir)
    os.rename(assert_inside(p, c.research_dir), dst)
    return dst


def _move(p: Path, c: OpContext) -> Path:
    dst = assert_inside(c.scratch_dir / p.name, c.research_dir)
    os.replace(assert_inside(p, c.research_dir), dst)
    return dst


def _replace_atomic(p: Path, c: OpContext) -> Path:
    tmp = assert_inside(p.with_name("~tmp_" + p.name), c.research_dir)
    write_txt(tmp, 0, "memo", 3)
    os.replace(tmp, assert_inside(p, c.research_dir))
    return p


def _delete_recreate(p: Path, c: OpContext) -> Path:
    target = assert_inside(p, c.research_dir)
    os.remove(target)
    write_txt(target, 0, "memo", 3)
    return p


def _read_full(p: Path, c: OpContext) -> Path:
    with open(assert_inside(p, c.research_dir), "rb") as fh:
        while fh.read(1 << 20):
            pass
    return p


def _stat_only(p: Path, c: OpContext) -> Path:
    os.stat(assert_inside(p, c.research_dir))
    return p


def _copy_out(p: Path, c: OpContext) -> Path:
    shutil.copyfile(assert_inside(p, c.research_dir), assert_inside(c.scratch_dir / ("copy_" + p.name), c.research_dir))
    return p


def _touch_mtime(p: Path, c: OpContext) -> Path:
    t = time.time()
    os.utime(assert_inside(p, c.research_dir), (t, t))
    return p


def _attr_toggle(p: Path, c: OpContext) -> Path:
    target = assert_inside(p, c.research_dir)
    mode = os.stat(target).st_mode
    os.chmod(target, mode & ~stat.S_IWRITE)
    os.chmod(target, mode)
    return p


def _open_rw_no_write(p: Path, c: OpContext) -> Path:
    with open(assert_inside(p, c.research_dir), "r+b"):
        pass
    return p


def _save_identical(p: Path, c: OpContext) -> Path:
    """Atomic save of byte-identical content (as an editor does when saving unchanged data)."""
    target = assert_inside(p, c.research_dir)
    tmp = assert_inside(p.with_name("~save_" + p.name), c.research_dir)
    shutil.copyfile(target, tmp)
    os.replace(tmp, target)
    return p


def _decoy_create(p: Path, c: OpContext) -> Path:
    write_txt(assert_inside(p, c.research_dir), 1, "memo", 3)
    return p


def _decoy_modify(p: Path, c: OpContext) -> Path:
    target = assert_inside(p, c.research_dir)
    if not target.exists():
        write_txt(target, 1, "memo", 3)
    with open(target, "ab") as fh:
        fh.write(MARKER)
    return p


def _decoy_delete(p: Path, c: OpContext) -> None:
    target = assert_inside(p, c.research_dir)
    if not target.exists():
        write_txt(target, 1, "memo", 3)
    os.remove(target)
    return None


OPS: dict[str, OpSpec] = {s.name: s for s in [
    OpSpec("append", 1, ("modified", "closed_write"), func=_append),
    OpSpec("overwrite_prefix", 1, ("modified", "closed_write"), func=_overwrite_prefix),
    OpSpec("truncate", 1, ("modified", "closed_write"), func=_truncate),
    OpSpec("delete", 1, ("deleted",), func=_delete),
    OpSpec("rename", 1, ("renamed",), func=_rename),
    OpSpec("move", 1, ("moved",), func=_move),
    OpSpec("replace_atomic", 1, ("replaced",), func=_replace_atomic),
    OpSpec("delete_recreate", 1, ("deleted", "replaced"), func=_delete_recreate),
    OpSpec("read_full", 0, (), func=_read_full),
    OpSpec("stat_only", 0, (), func=_stat_only),
    OpSpec("copy_out", 0, (), func=_copy_out),
    OpSpec("touch_mtime", 0, (), func=_touch_mtime),
    OpSpec("attr_toggle", 0, (), func=_attr_toggle),
    OpSpec("open_rw_no_write", 0, (), func=_open_rw_no_write),
    OpSpec("save_identical", 0, (), func=_save_identical),
    OpSpec("decoy_create", 0, (), targets_canary=False, func=_decoy_create),
    OpSpec("decoy_modify", 0, (), targets_canary=False, func=_decoy_modify),
    OpSpec("decoy_delete", 0, (), targets_canary=False, func=_decoy_delete),
]}

POSITIVE_OPS = [n for n, s in OPS.items() if s.label == 1]
BENIGN_CANARY_OPS = [n for n, s in OPS.items() if s.label == 0 and s.targets_canary and n != "save_identical"]
FINAL_ONLY_BENIGN_OPS = ["save_identical"]  # used only in the final (unseen) evaluation suite
DECOY_OPS = [n for n, s in OPS.items() if not s.targets_canary]
