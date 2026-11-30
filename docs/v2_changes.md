# CRAION v2.0: changes and their rationale

v2.0 is a second detection engine (`monitoring.engine: v2`). The v1.0 engine is
unchanged and still selectable (`--engine v1`), so both versions stay
independently reproducible from the same code base. The `v1.0.0` tag also
preserves the original baseline exactly.

Each change below is tied to a measured weakness of the baseline. The measured
effect of each change is reported in `reports/v2_comparison.md`, from the final
evaluation suite V1–V7 (new scenarios and seeds, not used to develop v2).

## I1: Follow canaries across rename and move

- **Problem.** The registry identified canaries by their original path. After a
  rename or move, later changes to that canary produced no event at all: 0 of
  100 follow-up operations were seen, on Linux and on Windows (baseline F2,
  W3, W6). On Windows a move into another folder is reported only as a
  deletion, with no destination.
- **Why.** An attacker or a careless user can disable a canary with a single
  rename. Every later change then goes unnoticed.
- **How.** `monitoring/tracker.py` keeps each canary's *current* path and its
  file identity `(st_dev, st_ino)`; on NTFS, `st_ino` is the file index.
  - **Rename or move events** update the current path.
  - **Windows moves** arrive as a deletion plus a creation. A creation is
    matched to a canary only if all three hold: the file identity matches, the
    canary was reported deleted within the last 10 s, and the size matches.
    The last two conditions guard against Linux reusing inode numbers.

## I2: Integrity-aware severities

- **Problem.** Every change alerted, including metadata-only changes with an
  unchanged hash. That gave an FPR of 0.40 on Linux (F3). On Windows the FPR
  was lower (0.077), but only because of which events the OS and the library
  happen to report (W5).
- **Why.** False alarms erode trust in the alerts. The monitor already knew the
  content was unchanged, because it records `integrity_changed`, but the
  baseline rule ignored that.
- **How.** `detection/rules_v2.py` assigns severities:
  - **high:** the content changed, or the canary was deleted, renamed, moved,
    replaced or went missing;
  - **medium:** the content could not be verified (e.g. the file was locked);
  - **info:** metadata-only change, or a replacement with byte-identical
    content. Info is logged but raises no alert.

  `attrib` events (Windows, watchdog 7) are handled explicitly.
- **Known trade-off.** A change that is fully reverted before CRAION hashes the
  file is classified as info.

## I3: Incident correlation and de-duplication

- **Problem.** One operation produced 1.75 alerts on average on Linux, and up
  to 4 for delete-and-recreate (F4).
- **How.** `detection/incidents.py` merges events for the same canary into one
  incident while they arrive less than `correlation_window_s` (1.0 s) apart.
  - **The first alert-worthy event** raises the alert immediately, so there is
    no added latency.
  - **Later events** in the same incident are logged with the incident id but
    raise no new alert.
  - **An incident with only info events** escalates once, when its first
    alert-worthy event arrives.

  The 1.0 s window is longer than the time between the related events of one
  operation (milliseconds on Linux; one delivery batch on Windows).

## I4: Asynchronous, coalesced hashing

- **Problem.** Hashing ran synchronously in the observer thread. A queue built
  up under bursts (Linux, 500 appends: p95 139 ms) and on large files (16 MB:
  14 ms per event) (F5, F6).
- **How.** The observer thread only classifies events and updates the tracker,
  then hands work to `hash_workers` (2) background threads.
  - **Ordering:** jobs for one canary always go to the same worker.
  - **Coalescing:** a pending content job for a canary absorbs later content
    events for it, so the file is hashed once.
  - **No hashing needed:** deletions, renames and moves are alerted without
    hashing.
- **Expectation, from the baseline data.** Gains on Linux. Little effect on
  Windows latency, which is limited by event delivery (W1), not by hashing.

## I6: Sequence-level and event-based evaluation

- **Problem.** Per-operation attribution splits time at the start of the next
  operation on the same canary. That fails when operations are closer together
  than the delivery delay. It produced two artifacts in the baseline: recall
  0.21 for `repeat_append_x5`, and misattributed rename alerts on Windows.
- **How.** The analysis adds four metrics: *covered*, *expected type observed*,
  *eventually alerted* and *sequence-level* detection (`docs/methodology.md`
  §8). Per-operation metrics are still reported, unchanged.

## I7: Startup integrity check and periodic sweep

- **Problem.** Windows lost 6.8 % of events in a 500-operation burst (W2).
  Changes made while the monitor is not running are never seen by an
  event-based monitor.
- **How.**
  - **At startup,** every canary is fully hashed and compared with the
    registry.
  - **Every `sweep_interval_s` (30 s),** each canary is stat-ed. It is re-hashed
    only if its size or modification time changed.
  - **A difference** that no earlier event or sweep already reported raises an
    alert (`source: sweep` or `startup`).
- **Known limitation.** A change that restores both the size and the
  modification time is caught only by the startup check, not by the stat-based
  periodic sweep.

## Unchanged by design

- **Process and user attribution** remain *unavailable*. Correlating with
  Windows audit logs (I8) needs administrator rights and audit-policy changes,
  so it was not implemented without explicit approval.
- **Detection only.** There is no blocking, quarantine or other response
  action.
