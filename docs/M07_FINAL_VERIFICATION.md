# NEURALFORGE M07 — final Windows verification

This is a **verification-only add-on** to the already installed Phase 1–11 sources. It does not change the M07 ranker, production retrieval, tracked benchmark inputs, or existing scores. No automatic Git commit/push, deletion, npm install, or dependency updates.

## Run from your NEURALFORGE project root

```bat
call verify_m07_final.cmd
```

The command runs all benchmark tests, API/indexer/patcher/validator tests, AST parser smoke test, frontend lint and production build, and both production and full npm audits. A failure or security audit finding sets a nonzero exit code. Running npm audit is read-only; **do not run npm audit fix without reviewing dependency and lockfile changes**.

If dependency packages are missing, run `cd apps\web && npm ci && cd ..\..` first. If any test fails, share its output. npm audit previously reported 1 critical vulnerability after npm ci; that issue requires review before a release-ready claim. Some validation tests may require specific Windows and Docker setup.

## Verified results already produced by the user, to preserve

- `C:\NF_BENCH\m07_phase10_results\comparison.json`: Zod development set, 2 cases; unchanged baseline Hit@3=0; Phase10 AST Hit@3=1, MRR=0.416666; exploratory set.
- `C:\NF_BENCH\m07_phase11_results\comparison.json`: Zustand+Jotai holdout, 2 cases; baseline Hit@3=0; Phase10 AST Hit@3=0.5, MRR=0.267242; no runtime reproduction.

Do not merge results into a 75% population estimate: the tiny sets are selected and do not represent general defect detection. Phase10 ranker is opt-in. M07 milestone completion/production readiness must be reviewed separately from the benchmark tests.

## Git commit planning (after verification)

Group actual implementation by feature; do not stage `C:\NF_BENCH` checkouts, local ZIPs, diagnostic scratch files, or `node_modules`. Use `git status --short` and inspect `git diff --cached` before each commit. Suggested logical units: (1) synthetic measurement runner; (2) pinned-repository validator; (3) curation and operator approval; (4) candidate symbol discovery; (5) Zod measured evaluation; (6) lexical diagnostics and documented failures; (7) AST parser and two-stage retrieval; (8) independent holdout comparison and final evidence. Each grouping must be adjusted to the actual files. Do not force an arbitrary count or commit results that haven't been reproduced.
