# CRAION v1.0 — Platform comparison (Linux vs Windows)

*Generated 2026-11-30 16:44 UTC from `Linux`: `baseline`, `Windows`: `baseline-windows`. Same CRAION code, same experiment definitions, 5 repetitions per condition.*

## Platforms

| property | Linux | Windows |
|---|---|---|
| OS | Linux 6.18.44-fc-v819 (Linux-6.18.44-fc-v819-x86_64-with-glibc2.39) | Windows 10 (Windows-10-10.0.17763-SP0) |
| CPU / RAM | 2 vCPU / 7.84 GB | 2 vCPU / 6.0 GB |
| Python | 3.13.18 | 3.12.8 |
| watchdog | 6.0.0 | 7.1.1 |

## Key metrics

| metric | Linux | Windows |
|---|---|---|
| A: recall (single-op trials) | 1 | 0.981 |
| A: alerts after deadline (5 s) | 0 | 10 |
| A: median latency op start→alert (ms) | 1.043 | 576.955 |
| A: p95 latency op start→alert (ms) | 1.637 | 1,256 |
| A: median event delivery delay (ms) | 0.263 | 576.955 |
| A: median handler processing per event (ms) | 0.342 | 0.688 |
| A: mean alerts per operation | 1.75 | 1.379 |
| A: cross-folder move classified as 'moved' | 1 | 0 |
| E: false-positive rate | 0.4 | 0.0767 |
| E: precision | 0.571 | 0.874 |
| F: events recorded / ops, burst of 500 | 2 | 0.932 |
| F: burst-500 ops with no event at all | 0 | 171 |
| F: burst-500 p95 latency (ms) | 139.293 | 3,272 |
| F: events for follow-up ops on renamed canaries (of 100) | 0 | 0 |
| F: events for 5 rapid appends × 50 files | 500 | 51 |
| B: SHA-256 verification per 16 MB file (ms) | 15.522 | 912.148 |
| C: full scan of 5,000 × 4 KB canaries (s) | 0.112 | 89.17 |
| C: canary generation, 5,000 × 4 KB TXT (s) | 4.062 | 203.155 |


![compare_latency_cdf.png](figures/compare_latency_cdf.png)

*Empirical CDF of latency from test-operation start to first alert (Experiment A, all formats and operations), per platform.*


![compare_false_positives.png](figures/compare_false_positives.png)

*Share of benign trials that raised at least one alert, per benign operation and platform (Experiment E).*


![compare_resources.png](figures/compare_resources.png)

*Monitor CPU and peak memory during idle monitoring and sustained load (Experiment G), per platform; mean over repetitions.*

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
