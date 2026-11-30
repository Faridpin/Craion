"""Centralised configuration loading and validation."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "default.yaml"

SUPPORTED_FORMATS = ("pdf", "docx", "xlsx", "txt")
SUPPORTED_CATEGORIES = ("report", "contract", "spreadsheet", "memo", "inventory")


class ConfigError(ValueError):
    """Raised when the configuration is invalid."""


@dataclass
class ResearchConfig:
    directory: Path
    canary_subdir: str = "canaries"
    scratch_subdir: str = "scratch"

    @property
    def canary_dir(self) -> Path:
        return self.directory / self.canary_subdir

    @property
    def scratch_dir(self) -> Path:
        return self.directory / self.scratch_subdir


@dataclass
class CanaryConfig:
    seed: int = 42
    formats: list[str] = field(default_factory=lambda: list(SUPPORTED_FORMATS))
    quantity_per_format: int = 5
    target_size_bytes: int = 32768
    size_tolerance: float = 0.15
    categories: list[str] = field(default_factory=lambda: list(SUPPORTED_CATEGORIES))
    registry_file: str = "registry.json"


@dataclass
class MonitoringConfig:
    engine: str = "v2"
    recursive: bool = True
    hash_on_event: bool = True
    ignore_event_types: list[str] = field(default_factory=lambda: ["opened", "closed_no_write"])
    status_interval_s: float = 0.0


@dataclass
class V2Config:
    """Settings of the v2.0 engine (ignored by the v1.0 engine)."""
    correlation_window_s: float = 1.0
    hash_workers: int = 2
    sweep_interval_s: float = 30.0
    startup_check: bool = True


@dataclass
class LoggingConfig:
    directory: Path = PROJECT_ROOT / "results" / "logs"
    events_file: str = "events.jsonl"
    errors_file: str = "errors.log"
    terminal_alerts: bool = True
    level: str = "INFO"

    @property
    def events_path(self) -> Path:
        return self.directory / self.events_file

    @property
    def errors_path(self) -> Path:
        return self.directory / self.errors_file


@dataclass
class ExperimentConfig:
    output_directory: Path = PROJECT_ROOT / "results" / "baseline"
    repetitions: int = 5
    detection_deadline_s: float = 5.0
    inter_op_delay_s: float = 0.05
    settle_time_s: float = 3.0
    startup_timeout_s: float = 20.0
    resource_sample_interval_s: float = 0.1


@dataclass
class Config:
    research: ResearchConfig
    canary: CanaryConfig
    monitoring: MonitoringConfig
    logging: LoggingConfig
    experiments: ExperimentConfig
    v2: V2Config = field(default_factory=V2Config)
    source: Path | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def registry_path(self) -> Path:
        return self.research.directory / self.canary.registry_file

    def with_overrides(self, **sections: dict[str, Any]) -> "Config":
        """Return a new Config with selected section keys overridden."""
        raw = copy.deepcopy(self.raw)
        for section, values in sections.items():
            raw.setdefault(section, {}).update(values)
        return config_from_dict(raw, source=self.source)


def _resolve(path_value: str | Path, base: Path) -> Path:
    p = Path(path_value).expanduser()
    return (p if p.is_absolute() else base / p).resolve()


def config_from_dict(raw: dict[str, Any], source: Path | None = None, base: Path | None = None) -> Config:
    base = base or PROJECT_ROOT
    try:
        r = raw.get("research") or {}
        if "directory" not in r:
            raise ConfigError("research.directory must be configured explicitly")
        research = ResearchConfig(
            directory=_resolve(r["directory"], base),
            canary_subdir=str(r.get("canary_subdir", "canaries")),
            scratch_subdir=str(r.get("scratch_subdir", "scratch")),
        )
        c = raw.get("canary") or {}
        canary = CanaryConfig(
            seed=int(c.get("seed", 42)),
            formats=[str(f).lower() for f in c.get("formats", SUPPORTED_FORMATS)],
            quantity_per_format=int(c.get("quantity_per_format", 5)),
            target_size_bytes=int(c.get("target_size_bytes", 32768)),
            size_tolerance=float(c.get("size_tolerance", 0.15)),
            categories=[str(x).lower() for x in c.get("categories", SUPPORTED_CATEGORIES)],
            registry_file=str(c.get("registry_file", "registry.json")),
        )
        m = raw.get("monitoring") or {}
        monitoring = MonitoringConfig(
            engine=str(m.get("engine", "v2")).lower(),
            recursive=bool(m.get("recursive", True)),
            hash_on_event=bool(m.get("hash_on_event", True)),
            ignore_event_types=list(m.get("ignore_event_types", ["opened", "closed_no_write"])),
            status_interval_s=float(m.get("status_interval_s", 0)),
        )
        lg = raw.get("logging") or {}
        logging_cfg = LoggingConfig(
            directory=_resolve(lg.get("directory", "results/logs"), base),
            events_file=str(lg.get("events_file", "events.jsonl")),
            errors_file=str(lg.get("errors_file", "errors.log")),
            terminal_alerts=bool(lg.get("terminal_alerts", True)),
            level=str(lg.get("level", "INFO")).upper(),
        )
        e = raw.get("experiments") or {}
        experiments = ExperimentConfig(
            output_directory=_resolve(e.get("output_directory", "results/baseline"), base),
            repetitions=int(e.get("repetitions", 5)),
            detection_deadline_s=float(e.get("detection_deadline_s", 5.0)),
            inter_op_delay_s=float(e.get("inter_op_delay_s", 0.05)),
            settle_time_s=float(e.get("settle_time_s", 3.0)),
            startup_timeout_s=float(e.get("startup_timeout_s", 20.0)),
            resource_sample_interval_s=float(e.get("resource_sample_interval_s", 0.1)),
        )
        w = raw.get("v2") or {}
        v2 = V2Config(
            correlation_window_s=float(w.get("correlation_window_s", 1.0)),
            hash_workers=int(w.get("hash_workers", 2)),
            sweep_interval_s=float(w.get("sweep_interval_s", 30.0)),
            startup_check=bool(w.get("startup_check", True)),
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ConfigError):
            raise
        raise ConfigError(f"Invalid configuration value: {exc}") from exc

    cfg = Config(research, canary, monitoring, logging_cfg, experiments, v2=v2, source=source, raw=copy.deepcopy(raw))
    validate(cfg)
    return cfg


def validate(cfg: Config) -> None:
    bad = [f for f in cfg.canary.formats if f not in SUPPORTED_FORMATS]
    if bad:
        raise ConfigError(f"Unsupported canary formats: {bad}")
    bad = [c for c in cfg.canary.categories if c not in SUPPORTED_CATEGORIES]
    if bad:
        raise ConfigError(f"Unsupported content categories: {bad}")
    if not cfg.canary.categories or not cfg.canary.formats:
        raise ConfigError("At least one format and one category are required")
    if cfg.canary.quantity_per_format < 0:
        raise ConfigError("canary.quantity_per_format must be >= 0")
    if cfg.canary.target_size_bytes < 512:
        raise ConfigError("canary.target_size_bytes must be >= 512")
    if cfg.monitoring.engine not in ("v1", "v2"):
        raise ConfigError("monitoring.engine must be 'v1' or 'v2'")
    if cfg.v2.correlation_window_s < 0 or cfg.v2.hash_workers < 1 or cfg.v2.sweep_interval_s < 0:
        raise ConfigError("invalid v2 settings")
    if cfg.experiments.repetitions < 1:
        raise ConfigError("experiments.repetitions must be >= 1")
    # Import here to avoid a circular import at module load.
    from craion.safety import validate_research_directory

    validate_research_directory(cfg.research.directory)


def load_config(path: str | Path | None = None) -> Config:
    cfg_path = Path(path).resolve() if path else DEFAULT_CONFIG_PATH
    if not cfg_path.is_file():
        raise ConfigError(f"Configuration file not found: {cfg_path}")
    with cfg_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    if not isinstance(raw, dict):
        raise ConfigError("Configuration root must be a mapping")
    return config_from_dict(raw, source=cfg_path)
