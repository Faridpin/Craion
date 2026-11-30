# v2.0 work status

**Complete (2026-12-01).** On branch `develop-v2`, awaiting approval to merge
into `main` and the `v2.0.0` tag (created by the repository owner in GitHub
Releases).

- v2.0 engine (I1–I4, I7), I6 metrics, final suite V1–V7, Streamlit dashboard.
- Final evaluation complete on Linux and Windows, both engines:
  `results/final/{linux,windows}/{v1,v2}`.
- Report: `reports/v2_comparison.md`. Findings: `docs/v2_findings.md`.
  Rationale for each change: `docs/v2_changes.md`.
- Tests: 43 (42 + 1 Streamlit AppTest that is skipped when Streamlit is not
  installed). Windows: 42/43 passed with the final code; the remaining
  dashboard timing test was fixed afterwards and passes on Linux.

Possible next step: v2.1, using the hypotheses in `docs/v2_findings.md`. It
needs a new, unseen scenario set for its evaluation.
