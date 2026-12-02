# M07 Phase 4 — Candidate discovery for real TypeScript defects

**Status:** candidate-discovery software tested on local Git fixture. **No real-world repository scored.** Requires Phase 1, 2, and 3 packages already installed. Do not treat a modified source path or a symbol name as proof of a defect.

## Evidence leads (not benchmark data)

Public upstream example to investigate: TypeScript [issue #65433](https://github.com/microsoft/TypeScript/issues/65433), reporting an incorrect semicolon-insertion diagnostic involving nonstandard newline characters. A fix reference is visible on the issue, but **the exact full fix commit, buggy parent, and fault-associated symbol have not been verified by this package**. Locate them and review actual source/diff before approving a case. Do not paste any guessed SHA or symbol.

## Run an actual candidate check (requires local Git clone and trusted source review)

1. Place an externally reviewed TS repository at `C:\NF_BENCH\project` and find its **full 40-character fix SHA** in its Git history. Ensure it is a single-parent commit.
2. Checkout the parent in detached mode. Do not run `npm install` or scripts from target source.
3. Generate the NEURALFORGE source index from the pinned buggy revision (see `docs/M07_PHASE3_CURATION.md`). Place the index at `C:\NF_BENCH\index.json`.
4. Run the command below, replacing `FIX_SHA` with the verified full SHA:

```bat
python -m benchmarks.phase4_candidates --allowed-root C:\NF_BENCH --checkout project --index index.json --fix-commit FIX_SHA --issue-url https://github.com/microsoft/TypeScript/issues/65433 --out C:\NF_BENCH\candidates.json
```

The command verifies the Git parent/HEAD, tracked-file cleanliness, index hashes, symlink containment, and lists changed `.ts`/`.tsx` paths with symbols already in the buggy revision's index. **Candidate-only** output; no score or auto-approval.

Next manually read the issue and source diff. If evidence points to a *specific* indexed symbol, run Phase 3 `prepare`, review and explicitly approve its attestation, then run Phase 3 `run-reviewed` to generate CSV, JSON and SVG. If the evidence is ambiguous, mark pending and do not score.

## Verification

Run `call verify_m07_phase4.cmd` from the NEURALFORGE project root. This exercises the Phase 4 local Git fixture plus the preexisting Phase 1–3 tests; it does not fetch live repositories.

## Known limitations

- GitHub URLs are validated syntactically, not fetched or authenticated.
- Changed-file symbols may be unrelated to the fix; the tool does not infer precise line-level edits.
- It runs Git metadata inspection on existing local clones only, with no source execution.
- Benchmark results still require independently reviewed fault labels and real pinned checkouts.
