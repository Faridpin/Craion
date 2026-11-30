# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/).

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
