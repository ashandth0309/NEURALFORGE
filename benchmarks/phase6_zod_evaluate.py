"""M07 Phase 6: evidence-reviewed Zod retrieval baseline, without target-code execution.

The main benchmark uses issue-description queries. A separate named-symbol control
shows the difference between lexical symbol lookup and natural-language retrieval.
Scores must be generated locally against the pinned Zod checkout and index.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from benchmarks.phase3_curator import inspect_case, finalize
from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, write_real

FIX = '4fb18a3eef81c50d77194607bcbc1e76a9a48487'
BUGS = (
    ('zod-6655', 'https://github.com/colinhacks/zod/issues/6655',
     'packages/zod/src/v4/locales/lt.ts',
     'Lithuanian validation messages append undefined for number and date limits',
     'Issue #6655 documents the Lithuanian size-message bug. In the pinned buggy lt.ts error function, both too_big and too_small fallback branches append ${sizing?.unit}; fix 4fb18a3 removes the interpolation at both branches.'),
    ('zod-6656', 'https://github.com/colinhacks/zod/issues/6656',
     'packages/zod/src/v4/locales/hy.ts',
     'Armenian single-value validation displays undefined instead of expected literal',
     'Issue #6656 documents an incorrect Armenian single-value message. In pinned buggy hy.ts error function, issue.values[1] is read when only one item exists; fix 4fb18a3 changes it to issue.values[0].'),
)

def _drafts(root: Path, out: Path) -> list[Path]:
    out = out.resolve()
    if not out.is_relative_to(root.resolve()):
        raise DatasetError('Output must remain inside allowed root')
    if out.exists() and any(out.iterdir()):
        raise DatasetError('Output directory must be absent or empty; existing reviews are never overwritten')
    reviewed = []
    for cid, url, path, query, note in BUGS:
        draft = inspect_case(root, 'zod', 'zod_index.json', 'zod', cid, FIX, url, query, path, 'error')
        reviewed.append((cid, draft))
    out.mkdir(parents=True, exist_ok=True)
    result = []
    for cid, draft in reviewed:
        path = out / f'{cid}.review.json'
        with path.open('x', encoding='utf-8') as f:
            json.dump(draft, f, indent=2, sort_keys=True)
            f.write('\n')
        result.append(path)
    return result

def _attest(root: Path, reviews: Path) -> list[str]:
    """Require deliberate operator confirmation; revalidate every candidate before writing."""
    root, reviews = root.resolve(), reviews.resolve()
    if not reviews.is_relative_to(root):
        raise DatasetError('Reviews must be inside allowed root')
    approved = []
    for cid, _, _, _, note in BUGS:
        path = reviews / f'{cid}.review.json'
        doc = json.loads(path.read_text(encoding='utf-8'))
        if doc.get('review_status') != 'pending':
            raise DatasetError('Expected pending review: ' + cid)
        candidate = dict(doc, review_status='approved', review_note=note)
        # Validate against current pinned repository and immutable review fingerprint.
        finalize(candidate, root)
        approved.append((path, candidate))
    for path, candidate in approved:
        path.write_text(json.dumps(candidate, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return [str(path) for path, _ in approved]

def _score(root: Path, reviews: Path, out: Path) -> dict:
    root, reviews, out = root.resolve(), reviews.resolve(), out.resolve()
    if not reviews.is_relative_to(root) or not out.is_relative_to(root):
        raise DatasetError('Reviews and outputs must remain inside the allowed root')
    if out.exists() and any(out.iterdir()):
        raise DatasetError('Results output must be absent or empty')
    combined = None
    attestations = []
    for cid, _, _, _, _ in BUGS:
        doc = json.loads((reviews / f'{cid}.review.json').read_text(encoding='utf-8'))
        dataset, attestation = finalize(doc, root)
        if dataset['cases'][0]['id'] != cid:
            raise DatasetError('Review file does not match expected case')
        if combined is None:
            combined = {'schema_version': 2, 'repositories': dataset['repositories'], 'cases': []}
        elif combined['repositories'] != dataset['repositories']:
            raise DatasetError('Repository evidence does not match')
        combined['cases'] += dataset['cases']
        attestations.append(attestation)
    out.mkdir(parents=True, exist_ok=True)
    dataset_file = out / 'reviewed_dataset.json'
    dataset_file.write_text(json.dumps(combined, indent=2) + '\n', encoding='utf-8')
    cases, context = load_cases(dataset_file, root)
    rows, summary = evaluate_real(cases, context)
    write_real(rows, summary, out / 'description_queries')
    # Explicit, separate diagnostic control: exact known declaration name.
    control = json.loads(json.dumps(combined))
    for c in control['cases']:
        c['query'] = 'error'
    control_file = out / 'name_control_dataset.json'
    control_file.write_text(json.dumps(control, indent=2) + '\n', encoding='utf-8')
    control_cases, control_ctx = load_cases(control_file, root)
    control_rows, control_summary = evaluate_real(control_cases, control_ctx)
    write_real(control_rows, control_summary, out / 'name_control')
    (out / 'curator_attestations.json').write_text(json.dumps(attestations, indent=2) + '\n', encoding='utf-8')
    result = {'status': 'REAL_REPOSITORY_RETRIEVAL_EVALUATED',
              'primary_description_queries': summary, 'name_match_control': control_summary,
              'limitations': 'Lexical name-matching only; N=2, same repository and same fix, non-independent cases. Not semantic bug detection.'}
    (out / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    pr = sub.add_parser('prepare', help='Write pending drafts using meaningful bug-description queries')
    pr.add_argument('--allowed-root', type=Path, required=True)
    pr.add_argument('--out', type=Path, default=Path('C:/NF_BENCH/zod_description_reviews'))
    at = sub.add_parser('attest', help='Approve reviewed changes ONLY after personally examining the issue and two git diffs')
    at.add_argument('--allowed-root', type=Path, required=True)
    at.add_argument('--reviews', type=Path, default=Path('C:/NF_BENCH/zod_description_reviews'))
    at.add_argument('--confirm-reviewed-diffs', action='store_true', required=True)
    sc = sub.add_parser('score', help='Score only after explicit human attestation of reviewed drafts')
    sc.add_argument('--allowed-root', type=Path, required=True)
    sc.add_argument('--reviews', type=Path, default=Path('C:/NF_BENCH/zod_description_reviews'))
    sc.add_argument('--out', type=Path, default=Path('C:/NF_BENCH/m07_phase6_results'))
    a = p.parse_args()
    if a.command == 'prepare':
        print(json.dumps({'status': 'PENDING_HUMAN_REVIEW', 'drafts': [str(x) for x in _drafts(a.allowed_root, a.out)]}, indent=2))
    elif a.command == 'attest':
        print(json.dumps({'status': 'OPERATOR_ATTESTED', 'reviews': _attest(a.allowed_root, a.reviews)}, indent=2))
    else:
        print(json.dumps(_score(a.allowed_root, a.reviews, a.out), indent=2))

if __name__ == '__main__':
    main()
