# NEURALFORGE — M07 Phase 10: AST-bounded two-stage retrieval

## Why
Phase 6/7/9 Zod bug-description retrieval had Hit@1 = 0, Hit@3 = 0, MRR = 0 on two reviewed cases. Phase 8 found target symbol ranks of 2,776 (lt.ts:error) and 168 (hy.ts:error). All past results are preserved. The previous file-wide scorer assigned unrelated declaration names the same source context, while 18-line windows could miss function bodies.

## Implementation

- `apps/web/scripts/m07_ast_spans.cjs`: parses TypeScript source via the locally installed `typescript` compiler (`ts.createSourceFile`). Extracts top-level function, class, interface, type, enum and variable declaration spans, including entire variable initializer functions. No `require()` of target repository code. Input: JSON array `{path,source}` on stdin. Output: array `{path,aliases,symbols}`; symbol records include declaration text and original source line. An optional *general-purpose* `Intl.DisplayNames` alias maps locale filenames such as `locales/lt.ts` to English language display names, without reading any benchmark labels.
- `benchmarks/phase10_ast_retrieval.py`: validates pinned Git checkout and SHA-256-indexed source through existing `load_cases`, checks AST spans match the index, first ranks candidate files using path terms, locale aliases and content, then ranks declarations with lexical signals from their actual AST spans. Query, source and index are the only ranking inputs. Labels are checked **after** ranking. Does not change production search.
- `benchmarks/tests/test_phase10_ast_retrieval.py`: tests AST boundaries, safe nonexecution, language aliasing, lexical file-first ranking, deterministic output, invalid inputs and output preservation.

## Setup and Windows verification

Run from the NEURALFORGE repository root, in `.venv`:

```bat
call verify_m07_phase10.cmd
```

The verification script expects `apps\web\node_modules\typescript`. If absent, install dependencies in the **NEURALFORGE web app only** using:

```bat
cd apps\web
npm ci
cd ..\..
call verify_m07_phase10.cmd
```

Do not run `npm install` in the cloned Zod checkout. This benchmark **parses source only**, and does not build, import or execute Zod code.

Once tests pass, run with existing pinned Zod and reviewed cases:

```bat
python -m benchmarks.phase10_ast_retrieval --allowed-root C:\NF_BENCH --dataset C:\NF_BENCH\m07_phase6_results\reviewed_dataset.json --out C:\NF_BENCH\m07_phase10_results

type C:\NF_BENCH\m07_phase10_results\comparison.json
```

If `m07_phase10_results` already exists, choose a new output folder instead of deleting earlier results.

## Interpretation

The **new retrieval scores are unknown until you execute the command on your pinned Windows checkout**. Do not claim Phase 10 improves retrieval based only on unit tests. We have not performed a held-out evaluation. These two Zod issues share a fix commit; they are a **development pilot**, not independent or representative evidence of production accuracy.

The algorithm is lexical (no embeddings, no semantic reasoning), and file-level signals can still outrank correct declarations. AST spans follow the original indexer's *top-level* symbol coverage; nested methods are not indexed in this experimental stage. The input size is limited to 1 MiB per source file and 24 MB per request; the tool rejects over-limit content rather than silently skipping it.
