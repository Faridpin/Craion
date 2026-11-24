from __future__ import annotations

from pathlib import Path

import pytest

from craion.config import PROJECT_ROOT, ConfigError, config_from_dict, load_config
from craion.evaluation.operations import OPS, OpContext
from craion.safety import SafetyError, assert_inside, ensure_research_directory


def test_default_config_loads():
    cfg = load_config()
    assert cfg.research.directory.is_absolute()
    assert set(cfg.canary.formats) <= {"pdf", "docx", "xlsx", "txt"}


def test_research_dir_required():
    with pytest.raises(ConfigError):
        config_from_dict({"canary": {}})


@pytest.mark.parametrize("bad", [str(Path.home()), str(PROJECT_ROOT), "/"])
def test_broad_research_dirs_rejected(bad):
    with pytest.raises(SafetyError):
        config_from_dict({"research": {"directory": bad}})


def test_invalid_format_rejected(tmp_path):
    with pytest.raises(ConfigError):
        config_from_dict({"research": {"directory": str(tmp_path / "r")}, "canary": {"formats": ["exe"]}})


def test_assert_inside(tmp_path):
    root = ensure_research_directory(tmp_path / "r")
    assert assert_inside(root / "a.txt", root)
    with pytest.raises(SafetyError):
        assert_inside(tmp_path / "outside.txt", root)
    with pytest.raises(SafetyError):
        assert_inside(root / ".." / "escape.txt", root)


def test_operations_refuse_outside_paths(tmp_path):
    root = ensure_research_directory(tmp_path / "r")
    outside = tmp_path / "victim.txt"
    outside.write_text("keep me")
    ctx = OpContext(root, root / "scratch")
    for name in ("append", "delete", "overwrite_prefix", "truncate"):
        with pytest.raises(SafetyError):
            OPS[name].func(outside, ctx)
    assert outside.read_text() == "keep me"


def test_unmarked_directory_rejected(tmp_path):
    d = tmp_path / "unmarked"
    d.mkdir()
    with pytest.raises(SafetyError):
        assert_inside(d / "x", d)
