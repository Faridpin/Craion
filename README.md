# CRAION — Canary-based Ransomware Detection Research Prototype

CRAION is a **university research prototype**. It studies how canary-file
configuration (format, size, quantity, content) and the file-monitoring
mechanism affect the reliability, latency, false-positive behaviour and
resource cost of canary-based ransomware detection.

> **What CRAION is not.** It is not an EDR, SIEM or antivirus product, and it
> has **not** been validated against real ransomware. All experiments use
> harmless synthetic files and ordinary filesystem operations inside a
> dedicated research directory. Results describe the monitor's behaviour under
> those conditions only. Nothing here demonstrates pre-encryption detection
> in the real world.

**Current version: v2.0 (improved), with the v1.0 baseline preserved.** Both
detection engines ship in the same code base: `--engine v1` runs the original
baseline unchanged, `--engine v2` (default) the improved engine. v2.0's changes
were chosen from measured baseline weaknesses (see `docs/v2_changes.md`) and
evaluated against v1.0 on a separate, previously unused test suite.

* v1 vs v2 comparison: [`reports/v2_comparison.md`](reports/v2_comparison.md)
* What changed in v2.0 and why: [`docs/v2_changes.md`](docs/v2_changes.md)

**About the v1.0 baseline.** It is a deliberately simple detector:
*any unexpected change to a registered canary raises an alert*. Its measured
weaknesses are the input for a future v2.0, which will only be built after
the baseline findings have been reviewed.

* Baseline report (measured results, weaknesses, proposed improvements):
  [`reports/baseline_report.md`](reports/baseline_report.md)
* Windows baseline report: [`reports/windows/baseline_report_windows.md`](reports/windows/baseline_report_windows.md)
* Linux vs Windows comparison: [`reports/platform_comparison.md`](reports/platform_comparison.md)
* Methodology and metric definitions: [`docs/methodology.md`](docs/methodology.md)
* Architecture: [`docs/architecture.md`](docs/architecture.md)

## Research objectives

1. Measure how reliably canary changes (modify, delete, rename, move, replace)
   are recorded.
2. Measure detection latency (mean, median, 95th percentile).
3. Quantify false positives from benign activity and false negatives.
4. Measure CPU and RAM cost as canary size and quantity grow.
5. Identify weaknesses that justify, with evidence, specific improvements.

## Installation

Requires Python ≥ 3.11. Windows is the primary target OS; Linux and macOS
also work through watchdog's native backends.

```bash
git clone <repo-url> craion && cd craion
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
pytest -q
```

Dependencies: watchdog (monitoring), reportlab / python-docx / openpyxl (real
PDF/DOCX/XLSX canaries), pandas + matplotlib (analysis and figures), psutil
(resource measurement), PyYAML (configuration), pytest (tests).

## Configuration

All settings live in [`config/default.yaml`](config/default.yaml): the
research directory, formats, quantities, sizes, content categories, seed,
monitoring, logging, experiment parameters and output directories. Relative
paths resolve against the project root. To use a different file, pass
`--config my.yaml`. CRAION refuses research directories that are a filesystem
root, your home directory or the project root.

## Usage

```bash
craion generate            # create canaries + registry (data/research/)
craion list                # registered canaries, sizes, hashes
craion verify              # integrity check against registered SHA-256
craion monitor             # watch canaries; alerts printed and logged (Ctrl+C stops)
craion stats               # summary of the events log
craion export --out events.csv
craion experiment A B --reps 5   # safe synthetic experiments (A–G or 'all')
craion analyze             # metrics -> results/baseline/summary.json
craion report              # figures + reports/baseline_report.md
craion sysinfo             # software/hardware info recorded with results
craion monitor --engine v1 # run the original baseline engine instead of v2
craion experiment final --engine v2 --seed 7919   # final suite V1-V7
craion compare-engines     # v1 vs v2 report from results/final/
```

### Dashboard (v2.0)

```bash
pip install streamlit      # included in requirements.txt
streamlit run dashboard/app.py
```

It shows the monitoring status, registered canaries, an on-demand integrity
check, alerts and incidents, the event timeline, detection statistics,
resource use, experiment results, the v1 vs v2 comparison, and CSV/JSON/report
export. It displays only real CRAION data: when data is missing, it says so.

If you did not run `pip install -e .`, use `python -m craion.cli ...` with
`PYTHONPATH=src`.

An alert looks like this (process and user cannot be determined by the
monitoring backend, so they are reported as unavailable, never guessed):

```
[CRAION ALERT #3] 2026-11-24T17:02:11.412907+00:00 canary 'report_1a2b3c4d.pdf' (pdf, id=1a2b3c4d)
MODIFIED - unexpected 'modified' on registered canary; content hash differs from registered baseline.
process=unavailable user=unavailable
```

## Reproducing the results

Final v1 vs v2 comparison:

```bash
experiments/run_final.sh 5 linux                                        # Linux / macOS
powershell -ExecutionPolicy Bypass -File experiments\run_final.ps1 -Reps 5   # Windows
craion compare-engines
```

### Baseline only

```bash
experiments/run_baseline.sh 5                                     # Linux / macOS
powershell -ExecutionPolicy Bypass -File experiments\run_baseline.ps1 -Reps 5   # Windows
```

Generation is seeded, so the same configuration produces byte-identical
canaries. Timing results depend on hardware, OS and load. Always compare runs
from the same platform, and record `craion sysinfo` alongside them. Windows
results go to `results/baseline-windows/`, kept separate from the Linux data.

## Repository layout

```
src/craion/{canary,monitoring,detection,logging,evaluation,reporting}, cli.py
config/        default configuration
tests/         pytest suite (unit + observer integration tests)
experiments/   reproduction scripts
results/       published datasets (raw per-run logs are git-ignored)
reports/       generated report and figures
docs/          methodology, architecture, findings
data/          disposable research directory (git-ignored)
```

## Known limitations

v2.0 limitations are listed in `docs/v2_changes.md` and in the v2 comparison
report. The v1.0 baseline limitations follow.

### v1.0

See section 3 of the baseline report. In short: synthetic workload only;
on Windows (measured in a VM) events arrive with about 0.6 s delay and some
are lost under heavy bursts; there is no process or user attribution; every
change alerts, including metadata-only changes, and duplicates are not
suppressed; the registry does not follow renamed canaries; hashing is
synchronous in the event thread.

## Safety considerations

* Every file operation is confined to a research directory that contains a
  marker file. Paths outside it raise an error.
* Test "attacks" are plain appends, truncations, renames, moves, replacements
  and deletions of synthetic files, using a readable ASCII marker. There is no
  encryption, no high-entropy payloads and no malware.
* The monitor only detects, records and reports. It never terminates processes,
  quarantines files or changes security settings.
* Generated content is fictional. It contains no real personal, financial or
  confidential data.

## Version history

See [CHANGELOG.md](CHANGELOG.md).

## Licence

No licence has been chosen yet; all rights reserved by the author until one is added.
