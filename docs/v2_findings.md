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
