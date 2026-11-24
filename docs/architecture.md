# Architecture (v1.0 baseline)

```
                 config/default.yaml
                         │
               craion.config (validated dataclasses) ── craion.safety (path guards)
                         │
   ┌─────────────────────┼──────────────────────────────┐
   │                     │                              │
craion.canary        craion.monitoring             craion.evaluation
 content.py  ──►      monitor.py ──► detection/     operations.py (labelled ops)
 writers.py           (watchdog       rules.py      harness.py   (run one condition)
 generator.py          handler)        │            experiments.py (A–G)
 registry.py ◄─────── hashing.py       ▼            runner.py    (datasets)
   (registry.json)              craion.logging      metrics.py / analysis.py
                                event_log.py        resources.py / sysinfo.py
                               (JSONL, CSV,               │
                                terminal alerts,          ▼
                                error log)          craion.reporting
                                                     figures.py / report.py
                         craion.cli (argparse entry point)
```

## Components

**Canary generator** (`craion.canary`). `content.py` produces fictional,
seeded text and tables in five categories. `writers.py` builds real PDF
(ReportLab, `invariant=1`), DOCX (python-docx), XLSX (openpyxl) and TXT
documents; ZIP containers are rewritten with fixed timestamps and core
properties so that the same seed yields byte-identical files.
`write_to_size` adjusts the number of paragraphs/rows until the file is within
the size tolerance. `generator.py` assigns seeded UUIDs, computes SHA-256 and
stores a JSON registry (path relative to the research directory, format,
category, seed, size, hash, generation time).

**Monitor** (`craion.monitoring`). One recursive watchdog observer on the
research directory. The handler maps each event to registered canaries by
normalised absolute path and classifies it:

| watchdog event | CRAION event type |
|---|---|
| modified | `modified` |
| closed (after write; Linux only) | `closed_write` |
| deleted | `deleted` |
| moved, same directory | `renamed` |
| moved, other directory | `moved` |
| moved *onto* a registered path, or created at a registered path | `replaced` |
| opened, closed_no_write | ignored (configurable) |

For non-deletion events the file is re-hashed and compared with the
**registered baseline hash** (the baseline is never updated in v1.0). Each record
contains timestamp, canary id, relative paths, format, raw and classified event
type, previous/current hash and size, integrity flag, alert flag and message,
`process: "unavailable"`, `user: "unavailable"`, hashing time and total
in-handler processing time. Hashing runs synchronously in the observer thread.

**Detection** (`craion.detection.rules.BaselineRule`). Any alerting event type
on a registered canary → alert. No de-duplication, allow-list or correlation.

**Logging** (`craion.logging.event_log`). Thread-safe JSONL writer with
per-line flush, optional terminal alert printing, CSV export, and a WARNING+
file logger for errors. Status records (`ready`, `stopped` with counters)
share the same JSONL stream.

**Evaluation** (`craion.evaluation`). See `docs/methodology.md`.

**Reporting** (`craion.reporting`). Matplotlib figures (200 dpi PNG) and a
Markdown report generated from the datasets; researcher interpretation is
kept in `docs/baseline_findings.md` and appended.

## Data layout

```
data/research/                 disposable, git-ignored
  .craion_research_dir         safety marker
  registry.json
  canaries/  scratch/  runs/
results/baseline/<EXP>/        published datasets
  trials.csv  events.csv  resources.csv  runs.csv
  experiment_meta.json  tables/*.csv
results/baseline/raw/<EXP>/<condition>/rep<k>/   git-ignored per-run JSONL logs and configs
results/baseline/summary.json
reports/baseline_report.md, reports/figures/*.png
```
