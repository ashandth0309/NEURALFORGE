# M07 — Reproducible symbol-localization benchmark

This implements the **benchmark-and-chart** acceptance step in PROJECT ASCEND Volume 01, milestone 07. It deliberately tests the current deterministic `search_symbols` capability rather than claiming the system can automatically detect or fix bugs.

## Input and ground truth

`fixtures/known_bugs.json` contains 12 synthetic cases across 3 invented TypeScript repository snapshots. Each case has a human-selected defect-bearing **symbol** and query. The fixtures do **not** include executable repositories, compiled programs, real bug reports, or verified patches. Consequently results apply **only to synthetic symbol metadata**, not real-world bug localization or software repair. Three semantic-style queries intentionally fail to show current limitations.

## Reproduce on Windows (repository root, active .venv)

```bat
python -m unittest benchmarks.tests.test_benchmark -v
python -m benchmarks.run_benchmark --repetitions 20
```

Outputs in `benchmarks/results/`:
- `raw_results.csv`: per-case ground truth, rank, hit@1/hit@3, reciprocal rank, measured median latency.
- `summary.json`: aggregate metrics and SHA-256 of the fixture input.
- `chart.svg`: standalone vector metric chart viewable in any browser.

Timing depends on host performance; do not compare CPU or Python builds without recording environment and repetitions. Ranking metrics are deterministic; latency metrics are not. No repository code is executed, no Docker access is required, and results are not AI benchmarks.

## Metric definitions

`hit@k` = share of cases with the expected `(path, symbol)` in the first `k` search results; `MRR` = mean of `1/rank` for found cases, otherwise 0. `latency_ms` = median time of repeated in-process retrieval calls, not API or indexing end-to-end latency.

## Limitations and M08 follow-up

This dataset contains **synthetic metadata**, not genuine known-bug repositories as the long-term handbook requires. For full M07 research-level acceptance: add real permissively licensed bug repositories pinned to exact commits with independently verified ground truth, end-to-end indexing and parser accuracy, baselines, and reproducible environments. Do not interpret a 75% hit@1 here as real bug-finding accuracy. Review license/privacy before adding real repos. No new production endpoint or write capability is introduced.

## Safe integration into the M06 branch

The release ZIP is **additive only** and contains no M05/M06 paths. Extract into `C:\Users\Ashandth\Documents\PROJECT_ASCEND\NEURALFORGE` while on branch `feat/neuralforge-m06-m08`. Run `call verify_m07.cmd` in the active `.venv`, then inspect the CSV and SVG before staging individual logical commits.

Suggested genuine commits: (1) fixture ground truth, (2) benchmark engine, (3) evaluation tests, (4) generated result artifacts, (5) verification and documentation. Do not commit until local verification confirms this package works on Windows.
