"""Canary file generation."""

from __future__ import annotations

import datetime as _dt
import platform
import random
import time
import uuid
from pathlib import Path

from craion import __version__
from craion.canary.registry import CanaryRecord, Registry
from craion.canary.writers import write_to_size
from craion.config import Config
from craion.monitoring.hashing import sha256_file
from craion.safety import assert_inside, ensure_research_directory


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="microseconds")


def generate_canaries(
    cfg: Config,
    *,
    formats: list[str] | None = None,
    quantity_per_format: int | None = None,
    target_size_bytes: int | None = None,
    categories: list[str] | None = None,
    seed: int | None = None,
    subdir: str | None = None,
    registry: Registry | None = None,
    save: bool = True,
) -> Registry:
    """Generate canary files and register them.

    Categories are assigned round-robin per format so that every category is
    represented evenly. Identifiers are UUIDs derived from the seeded RNG, so a
    given configuration always yields the same identifiers and file names.
    """
    research_dir = ensure_research_directory(cfg.research.directory)
    formats = formats or cfg.canary.formats
    qty = cfg.canary.quantity_per_format if quantity_per_format is None else quantity_per_format
    target = target_size_bytes or cfg.canary.target_size_bytes
    categories = categories or cfg.canary.categories
    seed = cfg.canary.seed if seed is None else seed
    out_dir = research_dir / (subdir or cfg.research.canary_subdir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg.research.scratch_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    reg = registry or Registry(research_dir=research_dir)
    reg.metadata.update({
        "craion_version": __version__,
        "seed": seed,
        "generated_at": _utc_now(),
        "python": platform.python_version(),
        "platform": platform.platform(),
    })

    for fmt in formats:
        for i in range(qty):
            category = categories[i % len(categories)]
            file_seed = rng.randrange(2**31)
            cid = str(uuid.UUID(int=rng.getrandbits(128), version=4))
            name = f"{category}_{cid[:8]}.{fmt}"
            path = assert_inside(out_dir / name, research_dir)
            t0 = time.perf_counter()
            units, size = write_to_size(path, fmt, file_seed, category, target, cfg.canary.size_tolerance)
            gen_time = time.perf_counter() - t0
            digest, _ = sha256_file(path)
            reg.add(CanaryRecord(
                canary_id=cid,
                relative_path=path.relative_to(research_dir).as_posix(),
                file_format=fmt,
                category=category,
                seed=file_seed,
                content_units=units,
                target_size_bytes=target,
                size_bytes=size,
                sha256=digest,
                created_at=_utc_now(),
                generation_time_s=gen_time,
            ))
    if save:
        reg.save(cfg.registry_path)
    return reg


def load_registry(cfg: Config) -> Registry:
    path = cfg.registry_path
    if not path.is_file():
        raise FileNotFoundError(f"No canary registry at {path}. Run 'craion generate' first.")
    return Registry.load(path, cfg.research.directory)
