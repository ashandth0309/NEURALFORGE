# NEURALFORGE M07 — Phase 8: Failed-Ranking Diagnostics

## Scope

Read-only, opt-in audit of the **unchanged** Phase 7 source-aware ranking. The command:

- validates the pinned Git revision, clean tracked files, source hashes and curator labels;
- reproduces Phase 7's exact ranked top 100 and refuses divergent score calculations;
- reports **full candidate rank** (including >100) and distinguishes missing target, unscored target and top-100 truncation;
- exposes score contributions from symbol name, source path and source text, plus the first 10 competing declarations;
- writes new `diagnostics.json` and `target_ranks.csv` without overwriting earlier results.

Targets and labels are consulted **only after scores/ranking are computed**. No target-specific boosting or synthetic scores are introduced. The diagnostic is not a semantic bug detector. Production retrieval is not modified.

## Windows commands

From an activated NEURALFORGE project venv, after extracting the Phase 8 ZIP into the project root:

```bat
call verify_m07_phase8.cmd
python -m benchmarks.phase8_diagnostics --allowed-root C:\NF_BENCH --dataset C:\NF_BENCH\m07_phase6_results\reviewed_dataset.json --out C:\NF_BENCH\m07_phase8_diagnostics
notepad C:\NF_BENCH\m07_phase8_diagnostics\diagnostics.json
type C:\NF_BENCH\m07_phase8_diagnostics\target_ranks.csv
```

**Do not rerun with an existing output folder**: choose a new `--out` path to retain audit history. If the command fails, send the exception and `target_ranks.csv` if created. Do not clone Zod again.

## Interpretation

`target_exists_in_index=true` only means the labeled symbol is indexed. `target_scored=false` means the query supplied no positive lexical score for it. `target_rank_full` is the rank among all nonzero-scoring declarations, which may exceed the Phase 7 top-100 window. `target_score_components` reveals the exact name/path/source score; `top_competitors` reveals irrelevant results dominating the ranking. All symbols within a file share the same path and source score, which can cause tie crowding.

Real-world M07 performance currently remains unchanged from Phase 7 (two Zod cases: Hit@1=0, Hit@3=0, MRR=0). Phase 8 does **not** claim an improvement. Additional independent bugs and a holdout evaluation are needed before generalizing performance.
