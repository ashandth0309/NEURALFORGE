# M07 Phase 3 — Pinned fix evidence and curator review

**Status:** tool implementation + local test cases, **not** completed real-world benchmarking. No externally sourced bug cases or scores are shipped.

Requires Phase 1 + Phase 2 files already unpacked in the NEURALFORGE workspace. The original indexer handles `.ts` and `.tsx`, not plain `.js`. Run all commands in your Python venv. No repo code is executed by the curator.

## Select a real bug

Choose an open-source TypeScript repository with a publicly documented issue and a **single-parent fix commit** modifying a `.ts`/`.tsx` source path. Independently verify its license, issue, patch and affected symbol. Work in a separate allowed root, e.g. `C:\NF_BENCH`. **Do not commit or execute the third-party repository.**

Use Git to fetch the repository only after reviewing its source and license, then find the fix's *parent*. Example placeholders (`<...>` must be replaced):

```bat
git -C C:\NF_BENCH\project rev-parse <FIX_SHA>^
git -C C:\NF_BENCH\project checkout --detach <BUGGY_PARENT_SHA>
python -m services.indexer.indexer C:\NF_BENCH\project --allowed-root C:\NF_BENCH --symbols > C:\NF_BENCH\index.json
```

The indexer uses the workspace's TypeScript symbol extractor and may require `apps/web/node_modules/typescript` from local `npm ci`; do not execute scripts from untrusted target repos.

## Prepare a candidate

Run from the NEURALFORGE root (replace placeholders):

```bat
python -m benchmarks.phase3_curator prepare --allowed-root C:\NF_BENCH --checkout project --index index.json --repo-id PROJECT --case-id ISSUE-123 --fix-commit <FULL_40_CHARACTER_SHA> --issue-url https://github.com/ORG/REPO/issues/123 --query <SYMBOL_NAME> --expected-path src/example.ts --expected-symbol <SYMBOL_NAME> --draft C:\NF_BENCH\review.json
```

This checks: Git fix commit exists; exactly one parent; HEAD equals buggy parent; changed files include expected path; Phase 2 index hashes match the buggy checkout; indexed symbol exists. Output is **pending**; no score generated.

## Curator review and evaluation

Open `C:\NF_BENCH\review.json`, independently read the issue and diff, then fill in `review_note` describing why the **specific symbol** is fault-associated (minimum 30 characters). Set `review_status` to `approved` **only if the evidence actually supports the label**. Approval is a curator attestation, **not programmatic proof**. If uncertain, leave pending.

```bat
python -m benchmarks.phase3_curator run-reviewed --allowed-root C:\NF_BENCH --review C:\NF_BENCH\review.json --out C:\NF_BENCH\results
```

Outputs: `raw_results.csv`, `summary.json`, `chart.svg`, `reviewed_dataset.json`, `curator_attestation.json`. The underlying metric is **symbol-name retrieval** (Hit@1, Hit@3, MRR). It does not evaluate automated bug detection or patch quality. The result is a one-case demonstration until multiple independently reviewed cases are added. Do not extrapolate percentages from one case.

## Windows validation

`call verify_m07_phase3.cmd` tests the curator (10 tests), Phase 2 runner (10 tests), Phase 1 (8 tests), and indexer tests. These are software checks, not performance scores on external repositories.

## Limitations

- Git URLs are not retrieved or checked by these scripts; reviewers must verify external source provenance.
- Detecting a changed source *file* does not prove a particular indexed symbol was the defect location. Human review required.
- Review documents can be edited by operators; this is auditable attestation, not tamper-proof certification.
- Some real bug fixes modify multiple files or merge commits. Such cases are intentionally rejected in this phase.
- The curated `--out` is a local writable directory. Keep it away from source trees.
- Never state real bug-finding accuracy based on the 12 synthetic benchmark cases or the local Git test fixture.
