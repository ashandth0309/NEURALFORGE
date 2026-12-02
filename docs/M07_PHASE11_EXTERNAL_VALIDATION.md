# M07 Phase 11 — Independent repository validation

This is a small, external-repository test of the **unchanged Phase 10 AST two-stage ranker**. Do not tune the ranker using these cases before measuring them. The previously reported Zod Hit@3 of 100% came from **two non-independent development cases**, and is not a general accuracy estimate.

## Frozen candidates and evidence

- **Zustand PR #3583**: `https://github.com/pmndrs/zustand/pull/3583`; fix `e33b194cb216f400bd5a54f8e428103d449b1c64`; expected source `src/middleware/persist.ts`, expected top-level symbol `persistImpl`; query: `persist migration fails when storage returns promise like thenable`.
- **Jotai PR #3403**: `https://github.com/pmndrs/jotai/pull/3403`; fix `6d1093bd200be6aa05976a85287bd3f3b9b98f3f`; expected source `src/react/useAtomValueRaw.ts`, expected top-level symbol `createState`; query: `hidden React Activity component misses updated atom value after resubscribe`.

The public fix commits and modified TypeScript files were checked, but actual behavior before/after each fix has NOT been reproduced. The dataset preparation verifies the pinned buggy parent, changed files, clean checkout, symbol presence, and source SHA-256, and will fail rather than silently omit an invalid case.

## Windows commands (NEURALFORGE repo root, .venv active)

```bat
call verify_m07_phase11.cmd

rem Clone EACH external repository just once:
git clone --filter=blob:none --no-checkout https://github.com/pmndrs/zustand.git C:\NF_BENCH\zustand
git clone --filter=blob:none --no-checkout https://github.com/pmndrs/jotai.git C:\NF_BENCH\jotai

rem Check out the vulnerable parent before each upstream fix:
git -C C:\NF_BENCH\zustand checkout --detach e33b194cb216f400bd5a54f8e428103d449b1c64~1
git -C C:\NF_BENCH\jotai checkout --detach 6d1093bd200be6aa05976a85287bd3f3b9b98f3f~1

rem Index ONLY; do not execute code or install dependencies in cloned repositories:
python -m services.indexer.indexer C:\NF_BENCH\zustand --allowed-root C:\NF_BENCH --symbols > C:\NF_BENCH\zustand_index.json
python -m services.indexer.indexer C:\NF_BENCH\jotai --allowed-root C:\NF_BENCH --symbols > C:\NF_BENCH\jotai_index.json

rem Verify evidence and freeze the independent dataset:
python -m benchmarks.phase11_holdout prepare --allowed-root C:\NF_BENCH

rem Compare the unmodified Phase 10 ranker and original name search:
python -m benchmarks.phase11_holdout score --allowed-root C:\NF_BENCH

type C:\NF_BENCH\m07_phase11_results\comparison.json
```

Do not rerun clones if the directories exist. Existing dataset and output directories are intentionally not overwritten. All external test material lives separately inside `C:\NF_BENCH`; never `git add` these repositories to NEURALFORGE.

The two cases are curated and not a statistically representative benchmark. The only honest scores are those produced on your own pinned Windows checkout. If indexing rejects repository size, returns a missing symbol, or the AST parser reports a mismatch, share the error without modifying the ground-truth labels. Benchmark retrieval is not automatic defect detection.
