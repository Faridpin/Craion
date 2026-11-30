# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/).

## [2.0.0] — 2026-11-30 — Improved engine

Developed on branch `develop-v2`. Improvements were selected from the measured
baseline weaknesses; see `docs/v2_changes.md` for each change's problem, rationale,
design and measured effect.

### Added
- v2.0 detection engine (`monitoring.engine: v2`, `--engine v2`); v1.0 engine unchanged and still selectable.
- I1: canary tracking across rename/move, including file-ID matching for Windows moves.
- I2: integrity-aware severities (high / medium / info); metadata-only changes are informational.
- I3: per-canary incident correlation, one alert per incident.
- I4: asynchronous, coalesced hashing in background workers.
- I6: event-based and sequence-level evaluation metrics.
- I7: startup integrity check and periodic stat-based integrity sweep.
- Final evaluation suite V1–V7 (new scenarios, seed 7919), `experiments/run_final.*`,
  `craion compare-engines` and `reports/v2_comparison.md`.
- Streamlit dashboard (`dashboard/app.py`) with a tested data layer (`craion.dashboard_data`).
- New benign test operation `save_identical` (used only in the final suite).

### Changed
- Default engine is v2. Baseline scripts now pass `--engine v1` explicitly.

## [1.0.1] — 2026-11-30 — Windows baseline

### Added
- Windows baseline datasets (`results/baseline-windows/`), produced in a Windows 10
  VirtualBox VM, with a Windows report (`reports/windows/`).
- `craion compare`: generated Linux vs Windows comparison (`reports/platform_comparison.md`).
- `craion report --findings` option; `docs/platform_findings.md`.

### Fixed
- Resource sampling now measures the monitor's whole process tree. On Windows a
  virtual-environment `python.exe` is a launcher, so the PID that was sampled before
  was the launcher, not the monitor. Windows Experiment G was re-run with the fix;
  the invalid Windows resource samples for A–F are kept only under an explicit
  `resources_INVALID_launcher_process_only.csv` name.
- The cross-directory move test is platform-aware: Windows reports such a move as a deletion.

## [1.0.0] — 2026-11-24 — Baseline

### Added
- Seeded canary generator producing valid PDF, DOCX, XLSX and TXT documents with
  fictional content in five categories, size targeting, UUIDs, SHA-256 hashes,
  and a JSON registry. DOCX/XLSX are normalised for byte-reproducibility.
- Watchdog-based monitoring agent. It classifies modified, closed-after-write,
  deleted, renamed, moved and replaced events on registered canaries, re-hashes
  them against the registered baseline, and records process/user as "unavailable".
- Baseline detection rule: any change to a registered canary raises an alert.
- JSONL event log, terminal alerts, CSV export and error log.
- Centralised YAML configuration with validation and research-directory safety guards.
- CLI: generate, list, verify, monitor, stats, export, experiment, analyze, report, sysinfo.
- Experiment harness. The monitor runs as a separate process, the harness records
  ground truth for each operation and attributes alerts post hoc, and CPU/RAM are
  sampled. Experiments A–G are included.
- Metrics (precision, recall, F1, FPR, FNR, latency mean/median/p95, reliability,
  resource use), figures and a Markdown baseline report.
- Pytest suite: unit tests plus observer integration tests.
- Documentation: README, methodology, architecture, baseline findings.
