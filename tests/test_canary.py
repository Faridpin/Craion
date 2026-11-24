from __future__ import annotations

import hashlib
import zipfile

import docx
import openpyxl
import pytest

from craion.canary.content import SYNTHETIC_NOTICE
from craion.canary.generator import generate_canaries, load_registry
from craion.canary.writers import write_to_size


def test_generates_valid_documents(cfg):
    reg = generate_canaries(cfg)
    assert len(reg) == 8
    for r in reg:
        p = r.path(reg.research_dir)
        assert p.is_file()
        assert p.stat().st_size == r.size_bytes
        assert hashlib.sha256(p.read_bytes()).hexdigest() == r.sha256
        if r.file_format == "pdf":
            data = p.read_bytes()
            assert data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]
        elif r.file_format == "docx":
            text = "\n".join(par.text for par in docx.Document(str(p)).paragraphs)
            assert SYNTHETIC_NOTICE in text
        elif r.file_format == "xlsx":
            ws = openpyxl.load_workbook(p).active
            assert ws["A1"].value == SYNTHETIC_NOTICE
        else:
            assert p.read_text(encoding="utf-8").startswith(SYNTHETIC_NOTICE)


def test_generation_is_reproducible(cfg, tmp_path):
    a = generate_canaries(cfg)
    hashes_a = {r.canary_id: r.sha256 for r in a}
    other = cfg.with_overrides(research={"directory": str(tmp_path / "research2")})
    b = generate_canaries(other)
    assert {r.canary_id: r.sha256 for r in b} == hashes_a


def test_different_seed_changes_ids(cfg):
    a = generate_canaries(cfg, save=False)
    b = generate_canaries(cfg, seed=999, save=False, subdir="other")
    assert {r.canary_id for r in a}.isdisjoint({r.canary_id for r in b})


def test_registry_roundtrip(cfg):
    reg = generate_canaries(cfg)
    loaded = load_registry(cfg)
    assert [r.sha256 for r in loaded] == [r.sha256 for r in reg]
    assert loaded.metadata["seed"] == cfg.canary.seed


def test_files_stay_in_research_dir(cfg):
    reg = generate_canaries(cfg)
    root = cfg.research.directory.resolve()
    assert all(root in r.path(reg.research_dir).resolve().parents for r in reg)


@pytest.mark.parametrize("fmt", ["txt", "pdf", "xlsx"])
def test_size_targeting(tmp_path, fmt):
    target = 100_000
    _, size = write_to_size(tmp_path / f"f.{fmt}", fmt, 1, "report", target, tolerance=0.15)
    assert abs(size - target) / target <= 0.15


def test_docx_is_normalised_zip(tmp_path):
    p = tmp_path / "f.docx"
    write_to_size(p, "docx", 1, "memo", 60_000)
    with zipfile.ZipFile(p) as z:
        assert {i.date_time for i in z.infolist()} == {(2020, 1, 1, 0, 0, 0)}
