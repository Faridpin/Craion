"""Canary registry: identifiers, baseline hashes and metadata of generated canaries."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterator

REGISTRY_SCHEMA_VERSION = 1


@dataclass
class CanaryRecord:
    canary_id: str
    relative_path: str          # POSIX-style path relative to the research directory
    file_format: str
    category: str
    seed: int
    content_units: int
    target_size_bytes: int
    size_bytes: int
    sha256: str
    created_at: str             # ISO-8601 UTC
    generation_time_s: float
    extra: dict = field(default_factory=dict)

    def path(self, research_dir: Path) -> Path:
        return research_dir / Path(self.relative_path)


@dataclass
class Registry:
    research_dir: Path
    records: dict[str, CanaryRecord] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.records)

    def __iter__(self) -> Iterator[CanaryRecord]:
        return iter(self.records.values())

    def add(self, record: CanaryRecord) -> None:
        if record.canary_id in self.records:
            raise ValueError(f"Duplicate canary id {record.canary_id}")
        self.records[record.canary_id] = record

    def get(self, canary_id: str) -> CanaryRecord:
        return self.records[canary_id]

    def path_index(self) -> dict[str, CanaryRecord]:
        """Map normalised absolute path -> record (for event lookup)."""
        return {norm_path(r.path(self.research_dir)): r for r in self.records.values()}

    def save(self, path: Path) -> None:
        data = {
            "schema_version": REGISTRY_SCHEMA_VERSION,
            "metadata": self.metadata,
            "canaries": [asdict(r) for r in self.records.values()],
        }
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path, research_dir: Path) -> "Registry":
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema_version") != REGISTRY_SCHEMA_VERSION:
            raise ValueError(f"Unsupported registry schema: {data.get('schema_version')}")
        reg = cls(research_dir=research_dir.resolve(), metadata=data.get("metadata", {}))
        for item in data.get("canaries", []):
            reg.add(CanaryRecord(**item))
        return reg


def norm_path(p: Path | str) -> str:
    """Normalise a path for comparison (absolute, case-folded on Windows)."""
    return os.path.normcase(os.path.abspath(str(p)))
