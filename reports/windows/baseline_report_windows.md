# CRAION v1.0 — Baseline Experimental Report

*Generated 2026-11-30 16:44 UTC from the datasets in `results/baseline-windows`. All numbers below are computed from recorded measurements; none are estimated or hand-entered.*

> **Scope.** These are synthetic filesystem experiments on disposable, harmless files. They measure the behaviour of the CRAION monitor; they do **not** establish effectiveness against real ransomware, and no pre-encryption detection claim is made.

## 1. Experimental platform

| property | value |
|---|---|
| OS / platform | Windows 10 (Windows-10-10.0.17763-SP0) |
| CPU (logical / physical) | 2 / 2 |
| RAM | 6.0 GB |
| Python | 3.12.8 (CPython) |
| CRAION | 1.0.0 |
| watchdog / psutil | 7.1.1 / 7.2.2 |
| reportlab / python-docx / openpyxl | 5.1.2 / 1.2.0 / 3.1.5 |
| pandas / matplotlib | 3.1.1 / 3.11.2 |

Methodology, ground-truth labels and metric definitions: see `docs/methodology.md`. Unit of classification: one labelled synthetic operation (*trial*). Latency is measured from wall-clock timestamps (`time.time_ns()`) taken by the harness around each operation and by the monitor when it processes the event. Intervals `± x` are 95% Student-t confidence half-widths across independent repetitions.

## 2. Results

### Experiment A — File format comparison (PDF/DOCX/XLSX/TXT, 64 KB, 'report' content, all 8 test operations)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all_formats | 480 | 471 | 9 | 0 | 0 | 1 | 0.981 | n/a | 608.776 | 576.955 | 1,256 | 1.384 | 0.875 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| all_formats | append | 60 | 1 | 0.967 | 1 | 1 | 1 | 629.141 | modified |
| all_formats | delete | 60 | 1 | 0.95 | 1 | 1 | 1 | 594.506 | deleted |
| all_formats | delete_recreate | 60 | 1 | 1 | 3 | 3 | 1 | 517.697 | deleted; modified; replaced |
| all_formats | move | 60 | 1 | 0.983 | 1 | 1 | 0 | 625.01 | deleted |
| all_formats | overwrite_prefix | 60 | 1 | 1 | 1 | 1 | 1 | 569.64 | modified |
| all_formats | rename | 60 | 1 | 0.967 | 1 | 1 | 1 | 666.024 | renamed |
| all_formats | replace_atomic | 60 | 1 | 0.983 | 2 | 2 | 1 | 598.397 | deleted; replaced |
| all_formats | truncate | 60 | 1 | 1 | 1.033 | 1.033 | 1 | 476.963 | modified |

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
| size_4KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 738.08 | 720.285 | 1,373 | 1.25 | 1 |
| size_64KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 842.968 | 697.114 | 1,732 | 1.25 | 1 |
| size_1024KB | 80 | 77 | 3 | 0 | 0 | 1 | 0.963 | n/a | 752.07 | 735.392 | 1,377 | 1.234 | 0.988 |
| size_16384KB | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 844.031 | 797.656 | 1,742 | 1.25 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| size_4KB | 3.948 ± 0.064 | 7.87 ± 0.96 | 0.75 ± 0.36 | 11.996 ± 5.78 | 178.038 ± 13.32 | 0.677 | 1.488 |
| size_64KB | 59.51 ± 0.16 | 18.058 ± 19.08 | 1.25 ± 1.1 | 19.999 ± 17.58 | 217.051 ± 191.27 | 0.838 | 3.24 |
| size_1024KB | 950.216 ± 2.53 | 196.156 ± 339.94 | 83.857 ± 226.14 | 1,342 ± 3,618 | 808.667 ± 582.2 | 1.304 | 10.918 |
| size_16384KB | 15,201 ± 39.66 | 2,482 ± 483.38 | 912.148 ± 867.85 | 14,594 ± 13,886 | 549.247 ± 390.38 | 3.6 | 103.494 |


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
| qty_10 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 1,324 | 999.288 | 3,273 | 1 | 1 |
| qty_100 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 884.279 | 862.231 | 1,313 | 1 | 1 |
| qty_1000 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 669.818 | 590.216 | 1,335 | 1 | 1 |
| qty_5000 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 744.885 | 702.913 | 1,236 | 1 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| qty_10 | 3.942 ± 0.055 | 35.586 ± 41.54 | 16.807 ± 36.16 | 168.073 ± 361.58 | 714.424 ± 515.31 | 1.093 | 6.201 |
| qty_100 | 3.937 ± 0.036 | 33.991 ± 12.91 | 46.984 ± 54.95 | 4,698 ± 5,495 | 551.016 ± 320.71 | 1.221 | 5.843 |
| qty_1000 | 3.938 ± 0.011 | 45.305 ± 17.36 | 9.04 ± 5.67 | 9,040 ± 5,666 | 562.521 ± 483.45 | 1.797 | 7.332 |
| qty_5000 | 3.939 ± 0.0033 | 40.631 ± 4.15 | 17.834 ± 6.66 | 89,170 ± 33,283 | 947.103 ± 614.31 | 1.424 | 6.823 |

Monitor process resources during the idle phase (before operations):

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|


![C_time_vs_quantity.png](figures/C_time_vs_quantity.png)

*Figure 7. Full SHA-256 integrity-scan time and monitor start-up time vs number of canaries (Experiment C, mean ± SD).*

### Experiment D — Content category comparison (TXT and DOCX, 64 KB)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| content_report | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 611.999 | 591.625 | 1,163 | 1.5 | 1 |
| content_contract | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 535.288 | 521.512 | 1,012 | 1.5 | 1 |
| content_spreadsheet | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 570.864 | 578.07 | 983.139 | 1.5 | 1 |
| content_memo | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 652.714 | 660.694 | 1,123 | 1.5 | 1 |
| content_inventory | 80 | 80 | 0 | 0 | 0 | 1 | 1 | n/a | 589.272 | 576.03 | 1,086 | 1.5 | 1 |

| condition | mean size KiB | gen. ms/file | verify ms/file | verify all ms | monitor ready ms | handler median ms | handler p95 ms |
|---|---|---|---|---|---|---|---|
| content_report | 57.218 ± 0.083 | 877.041 ± 101.79 | 103.369 ± 100.72 | 1,654 ± 1,612 | 476.747 ± 87.56 | 2.627 | 7.315 |
| content_contract | 57.115 ± 0.045 | 1,156 ± 295.7 | 28.728 ± 69.27 | 459.648 ± 1,108 | 781.446 ± 881.18 | 2.146 | 7.85 |
| content_spreadsheet | 58.324 ± 0.035 | 4,260 ± 371.97 | 136.015 ± 263.63 | 2,176 ± 4,218 | 842.244 ± 1,076 | 3.133 | 10.258 |
| content_memo | 57.508 ± 0.12 | 881.592 ± 116.14 | 4.249 ± 1 | 67.977 ± 15.93 | 561.318 ± 100.92 | 2.119 | 6.991 |
| content_inventory | 58.462 ± 0.0087 | 4,165 ± 156.32 | 3.598 ± 1.48 | 57.563 ± 23.7 | 1,971 ± 4,026 | 2.065 | 6.662 |


![D_generation_by_category.png](figures/D_generation_by_category.png)

*Figure 8. Mean generation time per canary by content category (Experiment D, mean ± SD over repetitions). Includes the iterative size-targeting search.*

### Experiment E — False-positive analysis (mixed benign and test operations, all formats)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mixed_benign_and_test | 460 | 160 | 0 | 23 | 277 | 0.874 | 1 | 0.0767 | 594.965 | 619.42 | 1,072 | 1.381 | 0.875 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| mixed_benign_and_test | append | 20 | 1 | 1 | 1 | 1 | 1 | 738.918 | modified |
| mixed_benign_and_test | attr_toggle | 40 | 0 | 0 | 1.025 | 0 | nan | nan | attrib |
| mixed_benign_and_test | copy_out | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_create | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_delete | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | decoy_modify | 20 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | delete | 20 | 1 | 1 | 1 | 1 | 1 | 615.695 | deleted |
| mixed_benign_and_test | delete_recreate | 20 | 1 | 1 | 3 | 3 | 1 | 586.273 | deleted; modified; replaced |
| mixed_benign_and_test | move | 20 | 1 | 1 | 1 | 1 | 0 | 429.196 | deleted |
| mixed_benign_and_test | open_rw_no_write | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | overwrite_prefix | 20 | 1 | 1 | 1 | 1 | 1 | 638.611 | modified |
| mixed_benign_and_test | read_full | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | rename | 20 | 1 | 1 | 1 | 1 | 1 | 507.413 | renamed |
| mixed_benign_and_test | replace_atomic | 20 | 1 | 1 | 2 | 2 | 1 | 647.591 | deleted; replaced |
| mixed_benign_and_test | stat_only | 40 | 0 | 0 | 0 | 0 | nan | nan | nan |
| mixed_benign_and_test | touch_mtime | 40 | 0 | 0.575 | 1 | 0.575 | nan | nan | attrib; modified |
| mixed_benign_and_test | truncate | 20 | 1 | 1 | 1.05 | 1.05 | 1 | 413.244 | modified |

</details>


![E_alert_rate_by_op.png](figures/E_alert_rate_by_op.png)

*Figure 9. Share of trials raising at least one alert, per operation (Experiment E, all formats, all repetitions). Orange bars above 0% are false positives.*

### Experiment F — Monitoring reliability (bursts, chained and repeated operations)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| burst_10 | 50 | 50 | 0 | 0 | 0 | 1 | 1 | n/a | 1,423 | 1,429 | 1,567 | 1 | 1 |
| burst_100 | 500 | 500 | 0 | 0 | 0 | 1 | 1 | n/a | 758.566 | 738.845 | 1,270 | 1 | 1 |
| burst_500 | 2500 | 2326 | 174 | 0 | 0 | 1 | 0.93 | n/a | 1,093 | 710.438 | 3,272 | 1 | 0.932 |
| chained_rename_then_append | 100 | 50 | 50 | 0 | 0 | 1 | 0.5 | n/a | 589.468 | 640.555 | 995.76 | 1 | 0 |
| chained_rename_then_delete | 100 | 50 | 50 | 0 | 0 | 1 | 0.5 | n/a | 781.414 | 859.855 | 1,384 | 1 | 0 |
| repeat_append_x5 | 250 | 149 | 101 | 0 | 0 | 1 | 0.596 | n/a | 1,352 | 1,147 | 2,398 | 1.034 | 0.596 |

<details><summary>Per-operation breakdown</summary>

| condition | op | n | label | alert_rate | mean_events | mean_alerts | type_correct_rate | latency_median_ms | observed_types |
|---|---|---|---|---|---|---|---|---|---|
| burst_10 | append | 50 | 1 | 1 | 1 | 1 | 1 | 1,405 | modified |
| burst_100 | append | 500 | 1 | 1 | 1 | 1 | 1 | 719.83 | modified |
| burst_500 | append | 2500 | 1 | 0.93 | 0.932 | 0.932 | 0.932 | 692.691 | modified |
| chained_rename_then_append | append | 50 | 1 | 1 | 1 | 1 | 0 | 639.413 | renamed |
| chained_rename_then_append | rename | 50 | 1 | 0 | 0 | 0 | 0 | nan | nan |
| chained_rename_then_delete | delete | 50 | 1 | 1 | 1 | 1 | 0 | 859.855 | renamed |
| chained_rename_then_delete | rename | 50 | 1 | 0 | 0 | 0 | 0 | nan | nan |
| repeat_append_x5 | append | 250 | 1 | 0.596 | 0.616 | 0.616 | 0.596 | 1,147 | modified |

</details>


![F_burst_latency.png](figures/F_burst_latency.png)

*Figure 10. Detection latency vs number of back-to-back modifications (Experiment F).*

### Experiment G — Resource consumption (idle and sustained load)

Repetitions per condition: **5**; detection deadline 5.0 s; observer: auto.

| condition | trials | TP | FN | FP | TN | precision | recall | FPR | lat. mean ms | lat. median ms | lat. p95 ms | alerts / detected op | type correct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| idle_10 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| idle_1000 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| idle_5000 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| load_4KB_20ops_s | 1000 | 995 | 5 | 0 | 0 | 1 | 0.995 | n/a | 670.506 | 488.129 | 2,156 | 1.003 | 1 |
| load_1MB_10ops_s | 250 | 229 | 21 | 0 | 0 | 1 | 0.916 | n/a | 1,190 | 1,026 | 2,554 | 1 | 1 |

Monitor process resources during the idle phase (before operations):

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| idle_10 | 0.317 ± 0.88 | 11.1 | 23.167 ± 0.087 | 23.289 |
| idle_1000 | 0.144 ± 0.26 | 12.5 | 24.519 ± 0.15 | 24.633 |
| idle_5000 | 0.263 ± 0.47 | 18.3 | 29.891 ± 0.083 | 29.973 |
| load_4KB_20ops_s | 0.444 ± 0.75 | 12.5 | 23.622 ± 0.085 | 23.711 |
| load_1MB_10ops_s | 0.148 ± 0.41 | 11.1 | 23.252 ± 0.09 | 23.348 |

Monitor process resources while test operations were running:

| condition | CPU % mean | CPU % max | RSS MiB mean | RSS MiB max |
|---|---|---|---|---|
| load_4KB_20ops_s | 5.648 ± 1.43 | 100 | 23.658 ± 0.081 | 24.473 |
| load_1MB_10ops_s | 8.692 ± 4.43 | 100.3 | 23.356 ± 0.086 | 24.391 |


![G_cpu.png](figures/G_cpu.png)

*Figure 11. Mean CPU utilisation of the monitor process (% of one logical core) during idle monitoring and sustained modification load (Experiment G, mean ± SD over repetitions).*


![G_rss.png](figures/G_rss.png)

*Figure 12. Peak resident memory of the monitor process (Experiment G, mean ± SD over repetitions).*

## 3. Analysis, weaknesses, limitations and proposed improvements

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
