# M07 Phase 6 — Real Zod retrieval evaluation

This adds **no simulated scoring**. Run against the already cloned, pinned buggy Zod checkout under `C:\NF_BENCH\zod`. The earlier review drafts are preserved untouched.

## Scope and evidence

- Source: `colinhacks/zod`, pinned buggy parent `b539e16671e0aa7aa1739a2b1102cc26ed5267ee`
- Fix: `4fb18a3eef81c50d77194607bcbc1e76a9a48487` (verified in local Git diff)
- #6655: `packages/zod/src/v4/locales/lt.ts`, `error` symbol; removes `${sizing?.unit}` from `too_big` / `too_small` fallbacks
- #6656: `packages/zod/src/v4/locales/hy.ts`, `error` symbol; fixes `issue.values[1]` to `issue.values[0]`

**The real benchmark uses natural-language issue descriptions.** It separately reports an exact-symbol control query, `error`. Never mix the controls into primary metrics. The current `services.indexer.retrieval.search_symbols` only matches symbol names with exact, prefix or substring logic. It cannot semantically interpret a bug description; primary scores might be 0. That is a finding, not an infrastructure test failure.

## Run (CMD, inside NEURALFORGE activated .venv)

```
call verify_m07_phase6.cmd
python -m benchmarks.phase6_zod_evaluate prepare --allowed-root C:\NF_BENCH
```

The `prepare` command creates *new* files in `C:\NF_BENCH\zod_description_reviews` and does not change the earlier `zod_reviews`. It refuses to overwrite existing drafts. Read the new two drafts and ensure the cited issues and diff lines agree with what you reviewed.

**Only after inspecting the fixes and accepting the precise issue-to-symbol evidence**, explicitly attest:

```
python -m benchmarks.phase6_zod_evaluate attest --allowed-root C:\NF_BENCH --confirm-reviewed-diffs
python -m benchmarks.phase6_zod_evaluate score --allowed-root C:\NF_BENCH
```

The attestation command revalidates pinned Git revision, clean source, indexed symbol, source hashes and fingerprint before approving both new drafts. It refuses missing/mismatched approval. Results are written to:

```
C:\NF_BENCH\m07_phase6_results\comparison.json
C:\NF_BENCH\m07_phase6_results\description_queries\raw_results.csv
C:\NF_BENCH\m07_phase6_results\description_queries\summary.json
C:\NF_BENCH\m07_phase6_results\description_queries\chart.svg
C:\NF_BENCH\m07_phase6_results\name_control\raw_results.csv
C:\NF_BENCH\m07_phase6_results\name_control\summary.json
C:\NF_BENCH\m07_phase6_results\name_control\chart.svg
C:\NF_BENCH\m07_phase6_results\curator_attestations.json
```

Show the comparison result with `type C:\NF_BENCH\m07_phase6_results\comparison.json`.

## Limitations

- `N=2` bugs, same upstream repository and same fix commit: this is a **small, correlated pilot evaluation**, not robust accuracy evidence.
- Human-curated fix-linked labels do not prove automatic defect finding.
- Indexed symbol retrieval uses literal names only. Description-query accuracy is not equivalent to semantic retrieval.
- Do not execute the third-party application as part of this benchmark. Git metadata and source hashes are read-only checks.
- Never push `C:\NF_BENCH` or the clone into the NEURALFORGE Git repository.
