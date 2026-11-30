# v2.0 work status (paused 2026-12-01 00:58, UTC+4)

Branch: `develop-v2`. `main` holds v1.0.1. `v1.0.0` is tagged.

## Done
- v2.0 engine (I1–I4, I7), I6 metrics, final suite V1–V7, Streamlit dashboard.
  Tests: 42 pass on Linux. On Windows, 41/43 passed with the earlier test
  versions; the 2 failures were test-design issues, since fixed and passing on
  Linux, not yet re-run on Windows.
- Linux final evaluation, v1 and v2: `results/final/linux/{v1,v2}`.
- Windows final evaluation, v2: `results/final/windows/v2` (complete).
- `reports/v2_comparison.md` generated (Linux; Windows v2 alone is analysed).
- Docs: `docs/v2_changes.md`, `docs/methodology.md` §8, README and CHANGELOG
  updated for 2.0.0.

## In progress when paused
- **Windows v1 final evaluation.** The first v1 run aborted in V3 (monitor start
  timeout); V1 and V2 from it are valid. The re-run of V3–V7 (with the
  startup-retry fix, commit 09cda5f) was at V7 `idle_2000` rep 3/5. The VM
  script `vm_run_v1_rest.ps1` finishes by itself and copies the results to
  `Downloads\craion-share\final-windows\v1` on the host. The VM is
  `CRAION-Win10`, and the code in the VM is at `C:\craion-v2\craion`.

## To do when resuming
1. Check `Downloads\craion-share\run_v1_rest.log` ends with `=== DONE ===`
   (otherwise re-run `vm_run_v1_rest.ps1` in the VM). Copy `final-windows\v1`
   (without `raw/`) to `results/final/windows/v1`.
2. `craion compare-engines` to regenerate `reports/v2_comparison.md` with Windows.
3. Write `docs/v2_findings.md`: confirmed findings, trade-offs and negative
   results. Windows v2 issues found so far (from data, not yet compared with
   Windows v1):
   - **Startup integrity check.** It takes about 18 ms per file on Windows and
     runs in the monitor process. With 1,000–2,000 canaries it overlaps the
     whole run, holds about 73 % CPU, and starves the observer: in V4
     `burst_1000` only 16 change events reached v2, and the sweep recovered
     750 changes late.
   - **`save_identical`.** It raises a false alert in 97.5 % of trials on
     Windows: the atomic replace is reported as `deleted` (alerted at once)
     before `replaced` (correctly info).
   - **Late delivery.** Windows events sometimes arrive more than 1.5 s late,
     beyond the V3 gap, so per-operation attribution misassigns them. Use the
     *covered* metric (0.97 for follow-ups).
   - Proposed fixes for a later v2.1, to be validated on **new** scenarios, not
     on this data: throttled or low-priority startup check, or a separate
     process; short deferral of deletion alerts to absorb atomic replaces.
4. Re-run pytest on Windows with the fixed tests; it is part of
   `vm_run_v1_rest.ps1` and its result is in the same log.
5. Commit, push `develop-v2`, merge to `main` with your approval, and tag
   `v2.0.0` (the user creates the tag in GitHub Releases).
