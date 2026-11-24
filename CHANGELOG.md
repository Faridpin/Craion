# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/).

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
