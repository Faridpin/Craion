# CRAION v1.0 — Baseline Experimental Report

*Generated 2026-11-30 16:44 UTC from the datasets in `results/baseline`. All numbers below are computed from recorded measurements; none are estimated or hand-entered.*

> **Scope.** These are synthetic filesystem experiments on disposable, harmless files. They measure the behaviour of the CRAION monitor; they do **not** establish effectiveness against real ransomware, and no pre-encryption detection claim is made.

## 1. Experimental platform

| property | value |
|---|---|
| OS / platform | Linux 6.18.44-fc-v819 (Linux-6.18.44-fc-v819-x86_64-with-glibc2.39) |
| CPU (logical / physical) | 2 / 2 |
| RAM | 7.84 GB |
| Python | 3.13.18 (CPython) |
| CRAION | 1.0.0 |
| watchdog / psutil | 6.0.0 / 7.2.2 |
| reportlab / python-docx / openpyxl | 5.0.1 / 1.2.0 / 3.1.5 |
| pandas / matplotlib | 3.0.5 / 3.11.2 |

Methodology, ground-truth labels and metric definitions: see `docs/methodology.md`. Unit of classification: one labelled synthetic operation (*trial*). Latency is measured from wall-clock timestamps (`time.time_ns()`) taken by the harness around each operation and by the monitor when it processes the event. Intervals `± x` are 95% Student-t confidence half-widths across independent repetitions.

## 2. Results

### Experiment A — File format comparison (PDF/DOCX/XLSX/TXT, 64 KB, 'report' content, all 8 test operations)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all_formats | 480 | 480 | 0 | 0 | 0 | 1 | 1 | n/a | 1.124 | 1.043 | 1.637 | 1.75 | 1 |

Monitor process resources while test operations were running:

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| all_formats | 2.762 ± 0.16 | 19.9 | 23.401 ± 0.042 | 23.543 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| all_formats | append | 60 | 1 | 1 | 2 | 2 | 1 | 0.823 | closed_write; modified |
| all_formats | delete | 60 | 1 | 1 | 1 | 1 | 1 | 0.0794 | deleted |
| all_formats | delete_recreate | 60 | 1 | 1 | 4 | 4 | 1 | -0.247 | closed_write; deleted; modified; replaced |
| all_formats | move | 60 | 1 | 1 | 1 | 1 | 1 | 0.869 | moved |
| all_formats | overwrite_prefix | 60 | 1 | 1 | 2 | 2 | 1 | 0.781 | closed_write; modified |
| all_formats | rename | 60 | 1 | 1 | 1 | 1 | 1 | 0.848 | renamed |
| all_formats | replace_atomic | 60 | 1 | 1 | 1 | 1 | 1 | 0.248 | replaced |
| all_formats | truncate | 60 | 1 | 1 | 2 | 2 | 1 | 0.585 | closed_write; modified |

</details>


![A_alerts_per_op.png](figures/A_alerts_per_op.png)

*Figure 1. Mean number of alerts raised by one test operation (Experiment A, all formats). Values above the dashed line (1.0) are duplicate alerts.*


![A_latency_by_format.png](figures/A_latency_by_format.png)

*Figure 2. Detection latency per positive trial by file format (Experiment A). Negative values: the alert was logged before the test operation returned. Symmetric-log y axis.*


![A_latency_cdf.png](figures/A_latency_cdf.png)

*Figure 3. Empirical CDF of latency from test-operation start to first alert, by format (Experiment A).*

### Experiment B — File size comparison (TXT, 4 KB-16 MB)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| size_4KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.074 | 0.927 | 1.758 | 1.5 | 1 |
| size_64KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.061 | 0.967 | 1.443 | 1.5 | 1 |
| size_1024KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.465 | 1.59 | 2.298 | 1.5 | 1 |
| size_16384KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 8.435 | 8.118 | 16.992 | 1.5 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| size_4KB | 3.948 ± 0.064 | 0.635 ± 0.17 | 0.0222 ± 0.0042 | 0.355 ± 0.067 | 110.695 ± 22.42 | 0.338 | 0.542 |
| size_64KB | 59.51 ± 0.16 | 3.188 ± 1 | 0.0845 ± 0.016 | 1.353 ± 0.26 | 98.21 ± 9.43 | 0.36 | 0.59 |
| size_1024KB | 950.216 ± 2.53 | 48.346 ± 13.13 | 1.01 ± 0.27 | 16.162 ± 4.31 | 97.239 ± 19.35 | 1.195 | 1.733 |
| size_16384KB | 15,201 ± 39.66 | 670.528 ± 69.45 | 15.522 ± 3.35 | 248.349 ± 53.58 | 105.739 ± 17.08 | 14.041 | 16.543 |


![B_latency_vs_size.png](figures/B_latency_vs_size.png)

*Figure 4. Median and 95th-percentile latency from operation start to first alert vs canary size (Experiment B).*


![B_processing_vs_size.png](figures/B_processing_vs_size.png)

*Figure 5. Median in-handler processing time per recorded event (dominated by re-hashing) vs size (Experiment B).*


![B_verify_time_vs_size.png](figures/B_verify_time_vs_size.png)

*Figure 6. Mean full-file SHA-256 verification time per canary vs size (Experiment B, mean ± SD over repetitions).*

### Experiment C — File quantity comparison (10-5000 TXT canaries of 4 KB)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qty_10 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 0.895 | 0.86 | 1.381 | 1.5 | 1 |
| qty_100 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 1.075 | 0.888 | 3.183 | 1.5 | 1 |
| qty_1000 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 0.877 | 0.846 | 1.19 | 1.5 | 1 |
| qty_5000 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 0.895 | 0.845 | 1.157 | 1.5 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| qty_10 | 3.942 ± 0.055 | 0.627 ± 0.064 | 0.0213 ± 0.0016 | 0.213 ± 0.016 | 102.659 ± 27.08 | 0.303 | 0.566 |
| qty_100 | 3.937 ± 0.036 | 0.627 ± 0.2 | 0.0244 ± 0.005 | 2.437 ± 0.5 | 100.187 ± 15.86 | 0.315 | 0.523 |
| qty_1000 | 3.938 ± 0.011 | 0.664 ± 0.085 | 0.0256 ± 0.01 | 25.574 ± 10.45 | 127.541 ± 32.43 | 0.271 | 0.513 |
| qty_5000 | 3.939 ± 0.0033 | 0.812 ± 0.11 | 0.0224 ± 0.0029 | 111.947 ± 14.34 | 169.879 ± 5.54 | 0.298 | 0.531 |

Monitor process resources during the idle phase (before operations):

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| qty_10 | 0.275 ± 0.19 | 10 | 23.049 ± 0.047 | 23.105 |
| qty_100 | 0.138 ± 0.23 | 10 | 23.227 ± 0.014 | 23.242 |
| qty_1000 | 0.206 ± 0.23 | 10 | 25.163 ± 0.064 | 25.215 |
| qty_5000 | 0.207 ± 0.23 | 10 | 33.946 ± 0.023 | 33.957 |


![C_rss_vs_quantity.png](figures/C_rss_vs_quantity.png)

*Figure 7. Peak resident memory of the monitor process vs number of canaries (Experiment C, mean ± SD).*


![C_time_vs_quantity.png](figures/C_time_vs_quantity.png)

*Figure 8. Full SHA-256 integrity-scan time and monitor start-up time vs number of canaries (Experiment C, mean ± SD).*

### Experiment D — Content category comparison (TXT and DOCX, 64 KB)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| content_report | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.185 | 1.118 | 1.566 | 1.5 | 1 |
| content_contract | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.204 | 1.118 | 1.622 | 1.5 | 1 |
| content_spreadsheet | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.35 | 1.152 | 2.138 | 1.5 | 1 |
| content_memo | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.281 | 1.158 | 1.787 | 1.5 | 1 |
| content_inventory | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 1.267 | 1.195 | 1.74 | 1.5 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| content_report | 57.174 ± 0.081 | 265.51 ± 35.54 | 0.0847 ± 0.012 | 1.356 ± 0.19 | 102.596 ± 21.78 | 0.417 | 0.576 |
| content_contract | 57.119 ± 0.044 | 281.237 ± 7.8 | 0.0771 ± 0.0064 | 1.234 ± 0.1 | 120.252 ± 19.21 | 0.4 | 0.557 |
| content_spreadsheet | 58.368 ± 0.033 | 1,397 ± 44.05 | 0.0761 ± 0.0044 | 1.217 ± 0.071 | 106.442 ± 26.83 | 0.423 | 0.577 |
| content_memo | 57.508 ± 0.13 | 228.006 ± 14.67 | 0.0738 ± 0.0021 | 1.18 ± 0.034 | 98.914 ± 16.56 | 0.416 | 0.607 |
| content_inventory | 58.477 ± 0.0072 | 1,398 ± 37.67 | 0.0806 ± 0.0043 | 1.29 ± 0.069 | 122.692 ± 28.84 | 0.408 | 0.588 |


![D_generation_by_category.png](figures/D_generation_by_category.png)

*Figure 9. Mean generation time per canary by content category (Experiment D, mean ± SD over repetitions). Includes the iterative size-targeting search.*

### Experiment E — False-positive analysis (mixed benign and test operations, all formats)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mixed_benign_and_test | 460 | 160 | 0 | 120 | 180 | 0.571 | 1 | 0.4 | 1.158 | 1.075 | 1.696 | 1.75 | 1 |

Monitor process resources while test operations were running:

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| mixed_benign_and_test | 1.912 ± 0.19 | 10 | 23.352 ± 0.057 | 23.48 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| mixed_benign_and_test | append | 20 | 1 | 1 | 2 | 2 | 1 | 0.814 | closed_write; modified |
| mixed_benign_and_test | attr_toggle | 40 | 0 | 1 | 1 | 1 | nan | nan | modified |
| mixed_benign_and_test | copy_out | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_create | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_delete | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_modify | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | delete | 20 | 1 | 1 | 1 | 1 | 1 | 0.0608 | deleted |
| mixed_benign_and_test | delete_recreate | 20 | 1 | 1 | 4 | 4 | 1 | -0.246 | closed_write; deleted; modified; replaced |
| mixed_benign_and_test | move | 20 | 1 | 1 | 1 | 1 | 1 | 0.877 | moved |
| mixed_benign_and_test | open_rw_no_write | 40 | 0 | 1 | 1 | 1 | nan | nan | closed_write |
| mixed_benign_and_test | overwrite_prefix | 20 | 1 | 1 | 2 | 2 | 1 | 0.841 | closed_write; modified |
| mixed_benign_and_test | read_full | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | rename | 20 | 1 | 1 | 1 | 1 | 1 | 0.926 | renamed |
| mixed_benign_and_test | replace_atomic | 20 | 1 | 1 | 1 | 1 | 1 | 0.159 | replaced |
| mixed_benign_and_test | stat_only | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | touch_mtime | 40 | 0 | 1 | 1 | 1 | nan | nan | modified |
| mixed_benign_and_test | truncate | 20 | 1 | 1 | 2 | 2 | 1 | 0.626 | closed_write; modified |

</details>


![E_alert_rate_by_op.png](figures/E_alert_rate_by_op.png)

*Figure 10. Share of trials raising at least one alert, per operation (Experiment E, all formats, all repetitions). Orange bars above 0% are false positives.*

### Experiment F — Monitoring reliability (bursts, chained and repeated operations)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| burst_10 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 4.102 | 3.573 | 7.115 | 2 | 1 |
| burst_100 | 500 | 500 | 0 | 0 | 0 | 1 | 1 | n/a | 12.737 | 10.197 | 29.328 | 2 | 1 |
| burst_500 | 2500 | 2500 | 0 | 0 | 0 | 1 | 1 | n/a | 62.49 | 51.548 | 139.293 | 2 | 1 |
| chained_rename_then_append | 100 | 50 | 50 | 0 | 0 | 1 | 0.5 | n/a | 1.161 | 1.069 | 1.731 | 1 | 0.5 |
| chained_rename_then_delete | 100 | 50 | 50 | 0 | 0 | 1 | 0.5 | n/a | 1.187 | 1.064 | 1.466 | 1 | 0.5 |
| repeat_append_x5 | 250 | 52 | 198 | 0 | 0 | 1 | 0.208 | n/a | 8.621 | 5.959 | 20.606 | 9.615 | 0.208 |

Monitor process resources while test operations were running:

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| burst_10 | 0 ± 0 | 0 | 23.081 ± 0.061 | 23.133 |
| burst_100 | 0 ± 0 | 0 | 23.238 ± 0.073 | 23.285 |
| burst_500 | 9.56 ± 26.54 | 95.6 | 24.154 ± 0.13 | 24.629 |
| chained_rename_then_append | 1.633 ± 0.5 | 10 | 23.101 ± 0.088 | 23.23 |
| chained_rename_then_delete | 1.815 ± 0.0062 | 10 | 23.089 ± 0.043 | 23.133 |
| repeat_append_x5 | 0 ± 0 | 0 | 23.055 ± 0.033 | 23.078 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| burst_10 | append | 50 | 1 | 1 | 2 | 2 | 1 | 3.438 | closed_write; modified |
| burst_100 | append | 500 | 1 | 1 | 2 | 2 | 1 | 10.125 | closed_write; modified |
| burst_500 | append | 2500 | 1 | 1 | 2 | 2 | 1 | 51.417 | closed_write; modified |
| chained_rename_then_append | append | 50 | 1 | 0 | 0 | 0 | 0 | nan | nan |
| chained_rename_then_append | rename | 50 | 1 | 1 | 1 | 1 | 1 | 0.806 | renamed |
| chained_rename_then_delete | delete | 50 | 1 | 0 | 0 | 0 | 0 | nan | nan |
| chained_rename_then_delete | rename | 50 | 1 | 1 | 1 | 1 | 1 | 0.823 | renamed |
| repeat_append_x5 | append | 250 | 1 | 0.208 | 2 | 2 | 0.208 | 5.874 | closed_write; modified |

</details>


![F_burst_latency.png](figures/F_burst_latency.png)

*Figure 11. Detection latency vs number of back-to-back modifications (Experiment F).*

### Experiment G — Resource consumption (idle and sustained load)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| idle_10 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| idle_1000 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| idle_5000 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| load_4KB_20ops_s | 1000 | 1000 | 0 | 0 | 0 | 1 | 1 | n/a | 0.942 | 0.894 | 1.204 | 2 | 1 |
| load_1MB_10ops_s | 250 | 250 | 0 | 0 | 0 | 1 | 1 | n/a | 2.019 | 1.857 | 2.608 | 2 | 1 |

Monitor process resources during the idle phase (before operations):

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| idle_10 | 0.242 ± 0.069 | 10 | 23.08 ± 0.073 | 23.168 |
| idle_1000 | 0.261 ± 0.069 | 10 | 25.205 ± 0.032 | 25.23 |
| idle_5000 | 0.222 ± 0.056 | 10 | 33.916 ± 0.044 | 33.957 |
| load_4KB_20ops_s | 0.316 ± 0.36 | 10 | 23.431 ± 0.038 | 23.461 |
| load_1MB_10ops_s | 0.421 ± 0.72 | 10 | 23.099 ± 0.0088 | 23.105 |

Monitor process resources while test operations were running:

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| load_4KB_20ops_s | 2.866 ± 0.084 | 19.9 | 23.609 ± 0.048 | 23.676 |
| load_1MB_10ops_s | 3.562 ± 0.27 | 19.9 | 24.226 ± 0.022 | 24.273 |


![G_cpu.png](figures/G_cpu.png)

*Figure 12. Mean CPU utilisation of the monitor process (% of one logical core) during idle monitoring and sustained modification load (Experiment G, mean ± SD over repetitions).*


![G_rss.png](figures/G_rss.png)

*Figure 13. Peak resident memory of the monitor process (Experiment G, mean ± SD over repetitions).*

## 3. Analysis, weaknesses, limitations and proposed improvements

### 3.1 Confirmed findings (supported by the datasets above)

Platform for all statements: Linux, inotify backend, 2-vCPU cloud VM, local
filesystem, 5 independent repetitions per condition. **These findings do not
transfer automatically to Windows** (see 3.3).

**F1. Every content- or availability-changing operation was recorded and
alerted. No event was lost.** Recall was 1.0 in every condition where each
canary was touched by a single operation (A, B, C, D, E, the F bursts and G):
5,860 positive trials across those conditions. This includes bursts of 500
back-to-back modifications. Event-level completeness was checked directly:
the 2,500 appends of the largest burst produced exactly 5,000 events, which is
the expected `modified` + `closed_write` pair per operation. The recorded
event types matched the operation in 100 % of those trials.

**F2. Canaries are blind to themselves after a rename (false negatives).** In
the chained conditions, the first operation (rename) was always detected.
The follow-up modification or deletion of the *renamed* canary was **never**
detected (recall 0.5 for both conditions, 0/50 follow-up operations). This is
because the registry keys canaries by path and is never updated. After one
rename, the canary stops protecting anything. This is a genuine detection gap.

**F3. 40 % of benign operations raised false alerts (FPR 0.40, precision
0.571, Experiment E).** All 120 false positives came from three operation types,
each alerting in 100 % of its trials:

- `touch_mtime`: timestamp-only change, reported by inotify as `modified`.
- `attr_toggle`: permission or attribute change, reported as `modified`.
- `open_rw_no_write`: opening for writing without writing, reported as
  `closed_write`.

In all three the content hash was unchanged, and the monitor recorded that
(`integrity_changed = false`), but the baseline rule ignores it. Reading,
stat-ing and copying canaries, and any activity on non-canary files, produced
0 alerts in 300 trials.

**F4. Alerts are systematically duplicated.** One operation produced 1.75
alerts on average in Experiment A, and 50 % of positive trials had at least one
duplicate:

- append, overwrite and truncate: 2 alerts each (`modified` + `closed_write`);
- delete-and-recreate: 4 alerts (`deleted`, `replaced`, `modified`,
  `closed_write`);
- 5 rapid appends to one file: about 10 alerts.

**F5. Latency is sub-millisecond for small files, and is dominated by
synchronous re-hashing for large files.** Median latency from operation start
to alert emission was 0.85–1.2 ms for 4 KB–64 KB files. For 16 MB files it rose
to 8.1 ms (p95 17.0 ms). The median in-handler processing time per event grew
from 0.33 ms (4 KB) to 14.0 ms (16 MB), and monitor CPU during operations rose
to about 26 % of a core. File format had no practical effect on latency at
64 KB: medians 1.02–1.07 ms across the four formats, with fully overlapping
distributions (Figure 1).

**F6. Latency grows with burst size, because events are processed serially.**
For back-to-back appends, median latency was 3.6 ms with 10 operations, 10.2 ms
with 100 and 51.5 ms with 500 (p95 139 ms). Each event is hashed in the single
observer thread before the next one is handled, so a queue builds up. Events
were delayed, not lost (see F1).

**F7. The number of canaries has little effect on runtime cost up to 5,000
files.** From 10 to 5,000 canaries:

- idle CPU stayed at about 0.2 % of a core;
- monitor start-up (spawn to ready) went from 0.10 s to 0.16 s;
- detection latency was unchanged (median about 0.85 ms);
- peak RSS grew from 23.0 MiB to 33.9 MiB, mostly the in-memory registry;
- a full integrity scan took 111 ms for 5,000 × 4 KB files.

**F8. Content category had no measurable effect on detection, latency or
verification time (negative result).** Medians were 1.12–1.20 ms with
overlapping per-repetition confidence intervals, and verification time was the
same. Category did strongly affect **generation** time: runs with the table
categories (`spreadsheet`, `inventory`) took about 22 s, against about 4 s for
prose categories. A follow-up timing showed this comes from building DOCX
tables with python-docx (3.2 s against 0.5 s for one 64 KB file; TXT 11 ms
against 3 ms). It is a generator cost, not a monitoring effect.

**F9. Process and user attribution is unavailable.** watchdog does not
expose it, so every one of the 11,820 recorded events reports
`unavailable`.

### 3.2 Measurement caveat discovered during analysis

The `repeat_append_x5` condition reports recall 0.208. **This is an
artifact of the attribution method, not a missed detection.** All 500 expected
events were recorded. However, consecutive appends to the same file were only
0.33 ms apart, which is shorter than the detection latency. All alerts
therefore arrive after the fifth operation and fall into its window. Per-operation
attribution is not identifiable when operations on one file are faster than
the latency. Correct evaluation of rapid same-file sequences needs a sequence-level
unit, for example "was the burst detected, and how quickly after its first
operation". This should be used in v2.0's evaluation.

During analysis it also became clear that the original latency definition used
the time the monitor *received* the event, before hashing. The monitor now
records the alert emission time (`emitted_ts_ns`). For the datasets above,
emission time was reconstructed from two measured values: reception time plus
measured in-handler processing time. All latencies in this report refer to
alert emission, and `delivery_latency_s` in `trials.csv` keeps the reception-based
value. A reproducibility defect was also fixed: openpyxl stamped the save time
into XLSX metadata. Within-run results were unaffected, because baseline hashes
are taken after generation.

### 3.3 Limitations of the research so far

1. **Platform.** The findings above are from Linux. The Windows baseline was run
   afterwards in a Windows 10 VM, and several results differ substantially:
   about 500× higher latency, event loss under bursts, cross-folder moves seen
   as deletions, and fewer false positives. See *Windows findings and platform
   differences* below and `reports/platform_comparison.md`.
2. **Synthetic, single-actor workload.** The test operations are not ransomware.
   Recall of 1.0 means "the monitor records these filesystem operations". It does
   not mean that ransomware would be detected, or detected early enough. No claim
   of pre-encryption detection is made.
3. **Same-host, virtualised timing.** Sub-millisecond latencies sit close to the
   resolution of the method and depend on host load. Experiment B ran partly
   concurrently with a short pytest run, so B's absolute timings carry slightly
   more noise. B's conclusions rest on order-of-magnitude differences.
4. **Ground-truth definition.** Metadata-only changes are labelled benign
   (docs/methodology.md §4). A different definition would change the FPR in F3.
5. **Per-operation attribution** fails for same-file sequences faster than the
   latency (3.2).
6. **Untested event sources:** network shares, cloud-synced folders, removable
   media, and observer buffer overflow on Windows under heavier load.

### 3.4 Proposed improvements for v2.0 (not implemented, awaiting approval)

Ordered by strength of evidence. "Expected benefit" is a **hypothesis** to be
tested in the comparative evaluation, which will use fresh scenarios and seeds.

| # | Change | Evidence | Complexity | Expected benefit (hypothesis) |
|---|---|---|---|---|
| I1 | **Track canary identity across rename/move.** Update the path index when a registered canary is moved, keep the alert, and keep monitoring it at its new path. Optionally also identify canaries by file ID (inode / NTFS file index). | F2 (0/50 follow-ups detected) | Medium | Recall of chained operations from 0.5 toward 1.0 |
| I2 | **Integrity-aware rule with severities.** Raise a high-severity alert only when content or availability changes (hash differs, deleted, renamed, moved, replaced). Record metadata-only and open-without-write events as low-severity *informational* records instead of alerts. | F3 (all 120 FPs had an unchanged hash) | Low | FPR from 0.40 toward 0 on E-type workloads, with recall unchanged. Risk: an attacker who restores the content would not be alerted; this will be measured. |
| I3 | **Alert de-duplication and correlation window.** Merge events for the same canary within a short window (for example 250 ms, to be tuned on separate data) into one *incident* that lists all observed event types. | F4 (1.75 alerts per operation; 4 for delete-recreate) | Low–medium | Alerts per operation toward 1.0, with no loss of information |
| I4 | **Decouple hashing from the observer thread.** Use a bounded worker queue that hashes once per incident. For deletes and renames no hash is needed, so the alert can be emitted first and integrity details attached afterwards. | F5, F6 (16 MB: 14 ms per event; 500-burst p95 139 ms) | Medium | Lower burst and large-file latency; trade-off: one extra record per incident |
| I5 | **Multi-canary correlation (incident level).** Flag an incident when ≥ *k* distinct canaries change within *t* seconds, as a higher-confidence signal than a single change. | Design hypothesis; not directly tested by the baseline | Medium | Fewer false incidents from single accidental touches; needs a new experiment |
| I6 | **Sequence-level evaluation unit**, alongside per-operation metrics. | 3.2 | Low | Valid metrics for rapid same-file sequences |
| I7 | **Periodic integrity sweep** as a backstop for missed or overflowed events. | Linux: no loss. Windows: 6.8 % of events lost in a 500-operation burst (W2) | Low | Recovers changes whose events were lost. Its cost is the measured scan time: 0.11 s on Linux and 89 s on Windows for 5,000 canaries, so the interval must be chosen per platform |
| I8 | Optional correlation with authorized Windows event logs (for example Security 4663 object-access auditing) for process attribution. | F9 | High; needs audit policy changes and admin rights, which require your explicit approval | Process and user attribution where auditing is enabled |

My recommendation, updated with the Windows results: approve **I1–I4, I6 and I7**
as the core of v2.0, and keep I5 as an experimental option. Note that I4 mainly
helps on Linux, because on Windows latency is limited by event delivery (W1),
not by hashing. I8 still needs your separate approval, because it requires
administrator rights and audit-policy changes.

## Windows findings and platform differences (v1.0 baseline)

**Windows setup.** VirtualBox VM `CRAION-Win10` running Windows 10 IoT Enterprise
LTSC 2019 (build 17763), with 2 vCPU and 6 GB RAM. The VM disk is a dynamically
allocated VDI on the host. Python 3.12.8, watchdog 7.1.1 with the native
`WindowsApiObserver` (ReadDirectoryChangesW). Windows Defender real-time
protection was **on**, which is the default configuration. The same CRAION code,
experiment definitions and 5 repetitions per condition were used as on Linux.
The Linux run used watchdog 6.0.0 and Python 3.13.

### Confirmed findings (Windows)

**W1. Events arrive in batches, and latency is about 500× higher than on Linux.**
Median latency from operation start to alert was 577 ms on Windows, against
1.0 ms on Linux (Experiment A). The 95th percentile was 1,256 ms. Almost all of
that is *delivery* delay: the median handler processing time was 0.7 ms per
event. Inter-event gaps show that 92 % of events arrived within 5 ms of the
previous one, separated by pauses of about 0.7 s. So the delay is spread roughly
evenly between 0 and 1.5 s. In addition, for 40 operations across all experiments (A 9, B 2, F 3, G 26)
the first alert arrived more than 5 s after the operation, up to about 7 s.
They are counted as misses under the 5 s deadline, which is why A's recall
is 0.981 and recall under sustained 1 MB load is 0.916.

**W2. Events were lost under bursts.** Of 2,500 back-to-back appends, 171 (6.8 %)
produced no event at all on Windows. Linux lost none (5,000 of 5,000 expected
events). Bursts of 10 and 100 lost nothing.

**W3. A move into another folder is reported only as `deleted`.** All 60 cross-folder
moves in Experiment A were classified as deletions (type-correct 0 % against
100 % on Linux). The destination was not reported. After a move the canary is
therefore lost in the same way as after a rename (F2).

**W4. Fewer duplicate alerts, because Windows has no close-after-write event.**
Windows produced 1.38 alerts per operation, against 1.75 on Linux. Five rapid
appends to one file produced about 1 event in total (51 events for 50 files),
against 10 on Linux, because Windows coalesced them. Every file was still alerted.
`replace_atomic` produced 2 alerts (`deleted` + `replaced`) and `delete_recreate`
produced 3.

**W5. Far fewer false positives on Windows (FPR 0.077 against 0.40), partly by
accident.** On Windows:
- `open_rw_no_write` produced no event at all.
- `attr_toggle` produced an `attrib` event (new in watchdog 7). The v1.0 rule does
  not list that type as alerting, so it did not alert.
- `touch_mtime` produced `modified` in 23 of 40 trials (false alert) and `attrib`
  in 17 (no alert).

The lower FPR is not a property of the detection logic. It comes from what the
OS and library report, and from an unlisted event type. A later watchdog version
could change it.

**W6. The rename blind spot (F2) is the same on Windows.** No follow-up
modification or deletion of a renamed canary produced any event (0 of 100 on
both platforms).

**W7. Monitor resource use is low but higher than on Linux.** Measured over
the monitor's process tree (see the note on the sampler fix below):
- idle CPU was 0.1–0.3 % of one core, as on Linux;
- peak RSS was 23–30 MiB (Linux: 23–34 MiB);
- under sustained load, CPU was 5.7 % (4 KB, 20 ops/s) and 8.7 % (1 MB,
  10 ops/s), about 2–2.5× Linux (2.9 % and 3.6 %), with larger variation
  between repetitions.

**W8. Reading files is about 60× slower in the VM (hypothesis about the cause).**
- Full-file SHA-256 verification took 912 ms per 16 MB canary, against 16 ms on
  Linux.
- Scanning 5,000 × 4 KB canaries took 89 s, against 0.11 s.
- Generating 5,000 TXT canaries took 203 s, against 4 s.

These are measured values. The *cause* is not established. The most likely
candidates are Windows Defender's on-access scanning of newly written files and
virtualised disk I/O.

### Hypotheses (not tested yet)

- **H1.** The batching in W1 comes from the watchdog Windows emitter, Defender's
  filesystem filter or virtualisation. Test by repeating Experiment A on a
  physical Windows machine, and with a Defender exclusion for the research
  folder. The exclusion changes a security setting, so it needs your explicit
  permission.
- **H2.** The loss in W2 is a ReadDirectoryChangesW buffer overflow. Test by
  logging watchdog/OS overflow signals and by varying burst rate.
- **H3.** The slow reads in W8 come from Defender. Test with the same exclusion
  as in H1.

### Consequences for the v2.0 proposals

- **I1 (follow renamed or moved canaries)** matters even more on Windows. A
  cross-folder move gives no destination, so the canary has to be re-identified
  by file ID or by a periodic scan.
- **I7 (periodic integrity sweep)** is now justified by evidence: Windows lost
  6.8 % of events under a burst. A sweep is the only backstop for lost events.
- **I4 (asynchronous hashing)** helps much less on Windows. Handler time is under
  1 ms, while delivery takes about 600 ms. On Windows the delivery path, not
  hashing, limits latency.
- **I2 (integrity-aware rule)** should include `attrib` explicitly as an
  informational type instead of leaving it out by accident.
- The evaluation must use **sequence-level or event-based metrics** wherever
  operations on one canary are closer together than the delivery delay. On
  Windows that is up to 1.5 s, so per-operation attribution produced two
  artifacts, in `repeat_append_x5` and in the chained conditions.

### Measurement correction made during the Windows run

The first Windows run measured CPU and memory of the wrong process. On Windows
a virtual-environment `python.exe` is a launcher that starts the real
interpreter as a child, so the sampler recorded the launcher (2.5 MiB, 0 % CPU).
The sampler now measures the whole process tree (CRAION commit "Fix resource
sampling on Windows"), and Experiment G was re-run on Windows with the fix. Only
the re-run's G data is published. Resource figures for Windows Experiments A–F
come from the first run and are **not valid**, so they are excluded from the
conclusions. Linux was not affected: it ran without a virtual environment, so
the monitor was a single process.
