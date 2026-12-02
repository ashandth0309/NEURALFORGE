# M07 Phase 5 — Zod real-source bug candidates

**Status:** public issue/fix evidence verified; local buggy-parent evaluation **not yet run**. This package is not a measured benchmark and does not automatically approve labels.

## Public evidence

- Upstream `colinhacks/zod` fix commit `4fb18a3eef81c50d77194607bcbc1e76a9a48487` (Nov 13, 2026): https://github.com/colinhacks/zod/commit/4fb18a3eef81c50d77194607bcbc1e76a9a48487
- https://github.com/colinhacks/zod/issues/6655 — Lithuanian `lt` locale wrongly appended `undefined` to bounds; source fix changes `packages/zod/src/v4/locales/lt.ts`.
- https://github.com/colinhacks/zod/issues/6656 — Armenian `hy` locale used `issue.values[1]` instead of `[0]`; source fix changes `packages/zod/src/v4/locales/hy.ts`.
- Both are real TypeScript source changes, unlike microsoft/TypeScript issue #65433, whose referenced fix was in Go files (ineligible for this TS indexer).

**Do not assert the exact indexed symbol from the commit message alone.** The CLI defaults to candidate `error`, but the buggy-parent AST index must contain it; the curator must review the specific source and issue. If `error` isn't indexed, use Phase 4 candidate discovery and choose a grounded symbol.

## Windows CMD — reproduce against pinned buggy revision

Run the following from your **NEURALFORGE root** with active `.venv`. Place all external checkouts in `C:\NF_BENCH`, not inside this repository. No third-party package installation or source execution is required. Inspect the Zod license and upstream source before cloning.

```bat
mkdir C:\NF_BENCH
git clone --filter=blob:none --no-checkout https://github.com/colinhacks/zod.git C:\NF_BENCH\zod
git -C C:\NF_BENCH\zod rev-parse --verify 4fb18a3eef81c50d77194607bcbc1e76a9a48487^{commit}
git -C C:\NF_BENCH\zod rev-list --parents -n 1 4fb18a3eef81c50d77194607bcbc1e76a9a48487
git -C C:\NF_BENCH\zod checkout --detach 4fb18a3eef81c50d77194607bcbc1e76a9a48487~1
git -C C:\NF_BENCH\zod status --porcelain --untracked-files=no
python -m services.indexer.indexer C:\NF_BENCH\zod --allowed-root C:\NF_BENCH --symbols > C:\NF_BENCH\zod_index.json
python -m benchmarks.phase5_zod_cases --allowed-root C:\NF_BENCH --checkout zod --index zod_index.json --out zod_reviews
```

**Caution:** `git clone` requires internet; review the command before running. For existing `C:\NF_BENCH\zod`, skip cloning and inspect its Git status and refs instead. The indexer caps files at 1,000 and skips files over 1 MiB. If Zod exceeds those limits, stop and report that limitation rather than changing bounds unnoticed.

The result should be `C:\NF_BENCH\zod_reviews\zod-6655.review.json` and `zod-6656.review.json` with `review_status: pending`. If it rejects `error`, inspect the index for the affected `.ts` files, then rerun with an actually indexed declaration name.

## Curator review and final scoring

Check the issues and patch. Ensure chosen symbol is fault-associated (not merely in a changed file). For each draft, set a precise `review_note` (30+ chars), then change `review_status` to `approved` **only if justified**. Invoke separately:

```bat
python -m benchmarks.phase3_curator run-reviewed --allowed-root C:\NF_BENCH --review C:\NF_BENCH\zod_reviews\zod-6655.review.json --out C:\NF_BENCH\result_6655
python -m benchmarks.phase3_curator run-reviewed --allowed-root C:\NF_BENCH --review C:\NF_BENCH\zod_reviews\zod-6656.review.json --out C:\NF_BENCH\result_6656
```

Each output contains a CSV, JSON, SVG, reviewed dataset and curator attestation. These will be **two one-case symbol-localization demonstrations**; do not represent them as robust bug-finding accuracy or combine them with synthetic scores. The symbol-name query may be unusually favorable and must be disclosed.

## Windows verification

Run `call verify_m07_phase5.cmd` from the NEURALFORGE root. This verifies tooling and previous benchmark tests only; actual Zod checkout and index are separate.
