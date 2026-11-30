# CRAION v2.0 vs v1.0: comparative evaluation

*Generated 2026-11-30 18:24 UTC from `final/`. Final suite V1–V7 (not used to develop v2.0), base seed 7919, 5 repetitions per condition, identical plans and configuration for both engines. All values are computed from the datasets.*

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


![v2_headline.png](figures/v2_headline.png)

*Headline metrics of v1.0 and v2.0 per platform on the unseen final suite.*


![v2_latency_cdf.png](figures/v2_latency_cdf.png)

*Detection latency CDF of v1.0 and v2.0 (V1, all positive operations).*
