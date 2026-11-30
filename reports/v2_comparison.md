# CRAION v2.0 vs v1.0: comparative evaluation

*Generated 2026-11-30 21:29 UTC from `final/`. Final suite V1–V7 (not used to develop v2.0), base seed 7919, 5 repetitions per condition, identical plans and configuration for both engines. All values are computed from the datasets.*

## Linux

Platform: Linux-6.18.44-fc-v880-x86_64-with-glibc2.39, 2 vCPU, 7.84 GB, Python 3.13.18, watchdog 6.0.0.

| metric | v1.0 | v2.0 |
|---|---|---|
| V1 recall (per op) | 1 | 1 |
| V1 covered (event-based) | 1 | 1 |
| V1 alerts per operation | 1.75 | 1 |
| V1 median latency (ms) | 1.075 | 1.004 |
| V1 p95 latency (ms) | 1.969 | 2.284 |
| V1 move classified correctly | 1 | 1 |
| V2 false-positive rate | 0.492 | 0 |
| V2 precision | 0.5 | 1 |
| V2 recall | 1 | 1 |
| V2 false alerts, save_identical | 1 | 0 |
| V3 first step detected | 1 | 1 |
| V3 follow-up step detected (own alert) | 0 | 1 |
| V3 follow-up step covered | 0 | 1 |
| V4 burst 1000: detected ≤5 s | 1 | 1 |
| V4 burst 1000: eventually alerted | 1 | 1 |
| V4 burst 1000: median latency (ms) | 82.27 | 18.013 |
| V4 burst 1000: p95 latency (ms) | 261.068 | 71.426 |
| V4 burst 250: detected ≤5 s | 1 | 1 |
| V4 burst 250: eventually alerted | 1 | 1 |
| V4 burst 250: median latency (ms) | 35.007 | 8.739 |
| V4 burst 250: p95 latency (ms) | 87.31 | 38.824 |
| V4 200 renames: detected ≤5 s | 1 | 1 |
| V4 200 renames: eventually alerted | 1 | 1 |
| V4 200 renames: median latency (ms) | 3.08 | 0.354 |
| V4 200 renames: p95 latency (ms) | 13.853 | 3.602 |
| V5 4MB: median latency (ms) | 3.141 | 4.106 |
| V5 4MB: alerts per op | 1.5 | 1 |
| V5 32MB: median latency (ms) | 20.774 | 21.384 |
| V5 32MB: alerts per op | 1.5 | 1 |
| V6 offline changes detected | 0 | 1 |
| V6 offline reads falsely alerted | 0 | 0 |
| V7 idle 2000: CPU % (one core) | 0.181 | 3.9 |
| V7 idle 2000: CPU % after first 1 s | 0.179 | 0.225 |
| V7 idle 2000: peak RSS (MiB) | 27.31 | 28.253 |
| V7 load 30/s: CPU % (one core) | 3.536 | 3.17 |
| V7 load 30/s: peak RSS (MiB) | 23.766 | 24.454 |
| V7 monitor ready after spawn, 2000 canaries (s) | 0.125 | 0.131 |
| V4 alerts raised by sweep | n/a | 0 |

## Windows

Platform: Windows-10-10.0.17763-SP0, 2 vCPU, 6.0 GB, Python 3.12.8, watchdog 7.1.1.

| metric | v1.0 | v2.0 |
|---|---|---|
| V1 recall (per op) | 0.95 | 1 |
| V1 covered (event-based) | 0.95 | 1 |
| V1 alerts per operation | 1.384 | 1 |
| V1 median latency (ms) | 770.273 | 577.785 |
| V1 p95 latency (ms) | 3,134 | 1,964 |
| V1 move classified correctly | 0 | 1 |
| V2 false-positive rate | 0.185 | 0.12 |
| V2 precision | 0.714 | 0.795 |
| V2 recall | 0.938 | 0.944 |
| V2 false alerts, save_identical | 0.975 | 0.975 |
| V3 first step detected | 0.853 | 0.884 |
| V3 follow-up step detected (own alert) | 0.0875 | 0.847 |
| V3 follow-up step covered | 0.0875 | 0.969 |
| V4 burst 1000: detected ≤5 s | 0.131 | 0.156 |
| V4 burst 1000: eventually alerted | 0.549 | 0.834 |
| V4 burst 1000: median latency (ms) | 3,054 | 3,806 |
| V4 burst 1000: p95 latency (ms) | 4,873 | 4,810 |
| V4 burst 250: detected ≤5 s | 0.587 | 0.622 |
| V4 burst 250: eventually alerted | 0.93 | 1 |
| V4 burst 250: median latency (ms) | 2,755 | 3,211 |
| V4 burst 250: p95 latency (ms) | 4,818 | 4,849 |
| V4 200 renames: detected ≤5 s | 0.997 | 0.999 |
| V4 200 renames: eventually alerted | 1 | 0.999 |
| V4 200 renames: median latency (ms) | 1,335 | 1,493 |
| V4 200 renames: p95 latency (ms) | 2,923 | 2,382 |
| V5 4MB: median latency (ms) | 925.329 | 1,088 |
| V5 4MB: alerts per op | 1.017 | 1 |
| V5 32MB: median latency (ms) | 1,103 | 691.003 |
| V5 32MB: alerts per op | 1.05 | 0.967 |
| V6 offline changes detected | 0 | 1 |
| V6 offline reads falsely alerted | 0 | 0 |
| V7 idle 2000: CPU % (one core) | 0.179 | 77.005 |
| V7 idle 2000: CPU % after first 1 s | 0.132 | 73.297 |
| V7 idle 2000: peak RSS (MiB) | 26.051 | 27.868 |
| V7 load 30/s: CPU % (one core) | 25.445 | 12.325 |
| V7 load 30/s: peak RSS (MiB) | 24.591 | 25.228 |
| V7 monitor ready after spawn, 2000 canaries (s) | 1.116 | 1.419 |
| V4 alerts raised by sweep | n/a | 5 |


![v2_headline.png](figures/v2_headline.png)

*Headline metrics of v1.0 and v2.0 per platform on the unseen final suite.*


![v2_latency_cdf.png](figures/v2_latency_cdf.png)

*Detection latency CDF of v1.0 and v2.0 (V1, all positive operations).*

## Findings: v2.0 compared with v1.0

Final suite V1–V7: 5 repetitions per condition, base seed 7919, identical
plans and configuration for both engines. None of these scenarios were used
to develop v2.0.

- **Linux:** cloud VM, 2 vCPU, inotify.
- **Windows:** Windows 10 LTSC 2019 VM in VirtualBox, 2 vCPU, 6 GB RAM,
  Defender on, ReadDirectoryChangesW.

**What the results cover.** Synthetic filesystem operations only. The results
compare the two engines under controlled conditions. They do not establish
effectiveness against real ransomware.

### Confirmed improvements (both platforms unless stated)

| improvement | evidence (v1 → v2) |
|---|---|
| **I1. Following renamed or moved canaries** | V3 follow-up step covered: Linux 0 → 1.00; Windows 0.09 → 0.97. Cross-folder move classified correctly: Windows 0 → 1.00, via file-ID matching. |
| **I2. Fewer false positives** | V2 FPR: Linux 0.49 → 0.00 (precision 0.50 → 1.00); Windows 0.185 → 0.12 (precision 0.71 → 0.79). Recall unchanged. |
| **I3. One alert per operation** | V1 alerts per operation: Linux 1.75 → 1.00; Windows 1.38 → 1.00. |
| **I4. Faster under load (Linux)** | V4 1,000-append burst: median latency 82 → 18 ms, p95 261 → 71 ms. 200 renames: median 3.1 → 0.35 ms. Windows load at 30 ops/s: monitor CPU 25 % → 12 % (fewer hashes, thanks to coalescing). |
| **I7. Offline changes and lost events** | V6 changes made while the monitor was stopped: 0 → 1.00 on both platforms, with 0 false alerts on files that were only read. Windows bursts, eventually alerted: 1,000 appends 0.55 → 0.83; 250 appends 0.93 → 1.00 (sweep). |

### Trade-offs and negative results

1. **The startup integrity check is expensive on Windows.** v2 hashes every
   canary when it starts.
   - On Linux, 2,000 canaries take about 0.3 s. Steady idle CPU afterwards:
     0.23 % (v1: 0.18 %).
   - On Windows, the same check runs throughout the 10 s idle measurement:
     **73 % CPU against 0.13 % for v1**. This matches the baseline measurement
     of about 18 ms per file read on Windows (W8).
   - Effect on burst event loss: **not established.** v1 lost about as many
     events in the same bursts (see 3).
2. **False alerts on identical saves remain on Windows.** `save_identical`
   raised false alerts in 97.5 % of trials with both engines on Windows
   (Linux v2: 0 %). Windows reports the atomic replacement as `deleted` first,
   and v2 alerts on deletions at once. The following `replaced` event was
   correctly identified as byte-identical (info). This is most of Windows v2's
   remaining FPR of 0.12.
3. **Windows event loss in large bursts is a platform limit, not fixed by v2.**
   Within the 5 s deadline, only 13 % (v1) and 16 % (v2) of a 1,000-append
   burst were alerted, and 59 % / 62 % of a 250-append burst. The v2 sweep
   recovers most changes later (see I7), but after the deadline.
4. **Small latency costs on Linux.** p95 latency for single operations was
   2.0 → 2.3 ms; median on 4 MB files was 3.1 → 4.1 ms. This is the hand-off
   to the hashing worker.
5. **Windows latency stays in the hundreds of milliseconds.** Medians were
   577–1,100 ms for both engines, set by event delivery (W1). v2 lowered the
   V1 median (770 → 578 ms) and p95 (3,134 → 1,964 ms), but did not change the
   order of magnitude.

### Measurement notes

- **First Windows v1 run aborted.** The monitor failed to start once (no
  `ready` within 20 s) during V3. The harness now retries a failed start once
  and records it (`monitor_startup_retries`: 0 in all re-run conditions). V1–V2
  for Windows v1 come from the first run, V3–V7 from the re-run, with the same
  seed and code apart from the retry.
- **VM sleep during one repetition.** The VM slept for about 15 min during
  canary generation of V7 `idle_2000` repetition 4 (Windows v1). Generation
  time is inflated (852 s). The monitor window was not affected: the largest
  sampling gap was 0.53 s.
- **Per-operation attribution on Windows.** V3 per-operation numbers on Windows
  are lowered by events delivered later than the 1.5 s gap between steps. The
  *covered* metric does not depend on that gap.
- **Tests on Windows.** With the final code, 42 of 43 tests passed. The failure
  was a fixed 1 s wait in a dashboard test, too short for Windows delivery. It
  now waits for the alert. The dashboard rendering test (Streamlit AppTest)
  passed on Windows.

### Hypotheses for a possible v2.1 (not implemented, not evaluated)

These come from the final-suite data. Under the methodology, they must be
validated on **new** scenarios before any claim is made.

- **Throttle the startup check.** Rate-limit or lower the priority of the
  startup check, or run it in a separate process, and make it configurable per
  platform. Expected: Windows idle CPU close to v1, without losing V6
  detection.
- **Briefly defer deletion alerts.** Hold a deletion alert for up to the
  correlation window. If an identical replacement arrives in that time,
  downgrade it to info. Expected: Windows `save_identical` FPR toward 0, at a
  cost of up to 1 s extra latency for real deletions.
- **Shorter sweep interval on Windows.** Recovers lost burst events sooner,
  at a measurable CPU cost.
