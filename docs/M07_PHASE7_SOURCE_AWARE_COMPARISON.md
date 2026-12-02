# NEURALFORGE M07 Phase 7 — opt-in source-aware retrieval baseline comparison

This phase tests a **non-production** deterministic lexical ranker against the **same approved dataset** used in Phase 6. Existing `services.indexer.retrieval.search_symbols` is unchanged.

The ranker tokenizes camelCase names, repository-relative paths and UTF-8 source text, scores by simple inverse-document-frequency signals, and uses deterministic tie-breaking. It does **not** run repository code, read fix revisions, use target paths or expected symbols to rank, or make semantic embedding claims. It can be slow on large repositories. Its new result set is bounded to 100 matches, matching the baseline.

The upstream approved Phase 6 dataset must already exist at `C:\NF_BENCH\m07_phase6_results\reviewed_dataset.json`; it was created from the human-reviewed bug evidence. Do not modify it to optimize results. The comparison refuses existing output directories and verifies the pinned source checkout, tracked files and source digests before scoring. No code is written in the Zod checkout.

From the NEURALFORGE root after extraction:

```bat
call verify_m07_phase7.cmd
python -m benchmarks.phase7_hybrid --allowed-root C:\NF_BENCH --dataset C:\NF_BENCH\m07_phase6_results\reviewed_dataset.json --out C:\NF_BENCH\m07_phase7_results
type C:\NF_BENCH\m07_phase7_results\comparison.json
```

Compare `baseline_symbol_name` and `opt_in_source_aware` Hit@1, Hit@3 and MRR, then inspect `baseline_rows.csv` and `source_aware_rows.csv` for each case. Baseline metrics should reproduce Phase 6 for the **description queries**. Record actual differences, including negative or zero improvement, without changing labels, fix or data.

**Limitations:** only two same-repository, same-fix Zod cases; the original baseline has Hit@3 0 and MRR 0. Performance on this dataset does not demonstrate general accuracy, nor production-ready semantic retrieval. Benchmark code remains opt-in. No auto-push or commits.
