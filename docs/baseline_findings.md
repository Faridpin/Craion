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
