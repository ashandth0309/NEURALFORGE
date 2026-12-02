# M07 Phase 2 — Real repository benchmark adapter

This package ADDS a real-checkout runner to the verified synthetic Phase 1 files. No M05, M06, or Phase 1 files are replaced. No live benchmark result is asserted in this package.

## Why separate?

Phase 1's 75% is synthetic metadata retrieval. Phase 2 evaluates `search_symbols` against genuine checked-out `.ts`/`.tsx` source, at an exact, full Git commit and with a separately generated index. **The curator must verify every bug report, affected path/symbol, fix commit and license.** A source index alone does not establish ground truth. Ranking does not measure automated bug diagnosis, fixing, or patch quality.

A useful external source for curating real cases is the recent TypeScript bug dataset described by TSBugs Explorer (https://arxiv.org/abs/2611.14940), which reports 633 issues from 16 TypeScript repositories. Confirm the dataset's entries and licenses independently. BugsJS (https://bugsjs.github.io/) covers JavaScript and is incompatible with NEURALFORGE's currently TS/TSX-only indexer; do NOT claim scores on BugsJS without extending the indexer.

## Steps on Windows

1. Put an independently verified, permitted TypeScript repository checkout under an allowed root outside this NEURALFORGE repository, e.g. `C:\NF_BENCH\project`.
2. Checkout the exact buggy revision (40-character SHA). Do not run its dependencies or repository code; review source license and contents. The runner rejects tracked modifications and wrong HEAD commits.
3. With the NEURALFORGE venv active and `apps/web/node_modules/typescript` installed, generate the index (does not execute the target repo code):
   `python -m services.indexer.indexer C:\NF_BENCH\project --allowed-root C:\NF_BENCH --symbols > C:\NF_BENCH\project_index.json`
4. Create `C:\NF_BENCH\cases.json` using `benchmarks/fixtures/real_repo_schema_example.json`, replacing every placeholder with verified data. `checkout` and `index` are paths **relative to** `--allowed-root`.
5. Run `python -m benchmarks.real_repo_benchmark --dataset C:\NF_BENCH\cases.json --allowed-root C:\NF_BENCH --out benchmarks\results\real`.
6. Inspect `raw_results.csv`, `summary.json` and `chart.svg`; keep the CSV for reproducibility. Benchmarks don't execute target repository code and don't clone or checkout repos automatically.

### Example dataset shape (EXAMPLE, NOT VALID REAL GROUND TRUTH)

```json
{
  "schema_version": 2,
  "repositories": [{"id":"sample-project","checkout":"project","index":"project_index.json","commit":"REPLACE_WITH_40_CHAR_GIT_SHA"}],
  "cases": [{"id":"ISSUE-1","repo":"sample-project","query":"functionName","expected_path":"src/module.ts","expected_symbol":"functionName","evidence_url":"https://github.com/ORG/REPO/issues/NUMBER"}]
}
```

## Security / current limitations

- Allows only local paths under the designated root. Repository content is untrusted. Avoid data from unapproved repositories.
- Rejects missing and stale source snapshots using Git HEAD and SHA-256 per file; rejects modified tracked files.
- Does not validate external evidence URLs, independently prove bug causality, or infer defect locations from patches.
- Measures exact/prefix/substring symbol matching; no natural-language semantic search, indexing-time measurement, or repairs.
- Git checkout with dirty *untracked* files may be allowed; indexed inputs are individually hashed, but carefully protect your checkout.
- Does not audit symlinked ancestors under index paths; ensure source checkout and index root are trusted.
- Output paths are user-specified and will be written. Use a dedicated benchmark results directory.

## Verify

`call verify_m07_phase2.cmd` runs 10 local integration tests using a temporary genuine Git repository fixture. This tests correctness of the runner, **not real-world benchmark performance**.
