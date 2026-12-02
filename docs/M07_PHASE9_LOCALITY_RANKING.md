# M07 Phase 9 — Declaration-local ranking experiment

Phase 8 established Zod #6655 `lt.ts:error` ranked 2776 and #6656 `hy.ts:error` ranked 168. The Phase 7 ranker assigned entire-file score to all symbols, with broad terms such as `date` and `literal` dominating. Phase 9 isolates text within 18 lines after each indexed declaration, using general lexical IDF, symbol and path terms. No case-specific aliases, paths, boosts, labels or fix metadata are used during scoring.

This is an **opt-in benchmark prototype**, not a change to production search. The 18-line heuristic is **not** a correct AST range: nested functions, long bodies, overloads, adjacent declarations and multiline docs can cause errors. It uses pinned SHA-verified TypeScript source and never executes target code.

Run from repository root with active .venv:

```bat
call verify_m07_phase9.cmd
python -m benchmarks.phase9_locality --allowed-root C:\NF_BENCH --dataset C:\NF_BENCH\m07_phase6_results\reviewed_dataset.json --out C:\NF_BENCH\m07_phase9_results
type C:\NF_BENCH\m07_phase9_results\comparison.json
```

The output directory MUST NOT exist. Results are baseline-vs-prototype on **the same two non-independent curated bugs**. Report zero improvements if observed, and preserve Phase 6–8 as immutable evidence. Next engineering step: source span extraction using a TS parser and evaluation on held-out repositories.
