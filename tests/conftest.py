from __future__ import annotations

from pathlib import Path

import pytest

from craion.config import config_from_dict


@pytest.fixture()
def cfg(tmp_path: Path):
    raw = {
        "research": {"directory": str(tmp_path / "research")},
        "canary": {"seed": 7, "formats": ["pdf", "docx", "xlsx", "txt"], "quantity_per_format": 2,
                   "target_size_bytes": 40000, "categories": ["report", "inventory"]},
        "logging": {"directory": str(tmp_path / "logs"), "terminal_alerts": False},
        "experiments": {"output_directory": str(tmp_path / "results"), "repetitions": 1, "settle_time_s": 1.0},
    }
    return config_from_dict(raw)
