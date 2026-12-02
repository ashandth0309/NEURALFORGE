"""M07 Phase 4: safely shortlist indexed symbols in TS files changed by a pinned fix.

This is candidate discovery, not bug ground truth or benchmark evaluation.
Runs git metadata commands only; never executes code from the target repository.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.real_repo_benchmark import DatasetError, HEX40, _git, _rel_dir, load_cases
from benchmarks.phase3_curator import _changes, _verified_url


def discover(allowed_root: Path, checkout: str, index: str, fix_commit: str, issue_url: str) -> dict:
    root = allowed_root.resolve(strict=True)
    if not root.is_dir() or not HEX40.fullmatch(fix_commit):
        raise DatasetError('Expected directory and full 40-hex fix commit')
    _verified_url(issue_url)
    repo = (root / _rel_dir(checkout)).resolve(strict=True)
    if not repo.is_relative_to(root) or not repo.is_dir():
        raise DatasetError('Repository escapes allowed root')
    if _git('rev-parse', '--verify', fix_commit + '^{commit}', cwd=repo) != fix_commit:
        raise DatasetError('Unknown fix commit')
    parents = _git('rev-list', '--parents', '-n', '1', fix_commit, cwd=repo).split()
    if len(parents) != 2:
        raise DatasetError('Fix commit requires exactly one parent')
    buggy = parents[1]
    if _git('rev-parse', 'HEAD', cwd=repo) != buggy:
        raise DatasetError('Repository must be pinned at buggy parent')
    # Use Phase 2 validation for source hashes, pristine checkout and index containment.
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        probe = Path(folder) / 'probe.json'
        # Phase 2 requires at least one case; pick a real symbol from the untrusted index
        # only after ensuring that index is within the allowed root.
        from benchmarks.real_repo_benchmark import _rel_dir as checked_rel
        source_index = (root / checked_rel(index)).resolve(strict=True)
        if not source_index.is_relative_to(root) or source_index.stat().st_size > 20_000_000:
            raise DatasetError('Invalid index location or size')
        indexed = json.loads(source_index.read_text(encoding='utf-8'))
        first = next(((f, s) for f in indexed for s in f.get('symbols', []) if isinstance(s, dict) and isinstance(s.get('name'), str)), None)
        if not first:
            raise DatasetError('Index contains no symbols')
        f, s = first
        dataset = {'schema_version': 2, 'repositories': [{'id': 'probe', 'checkout': checkout, 'index': index, 'commit': buggy}], 'cases': [{'id': 'probe', 'repo': 'probe', 'query': s['name'], 'expected_path': f['path'], 'expected_symbol': s['name'], 'evidence_url': issue_url}]}
        probe.write_text(json.dumps(dataset), encoding='utf8')
        _, ctx = load_cases(probe, root)
    files = ctx['repositories']['probe'][1]
    changed = _changes(repo, buggy, fix_commit)
    candidates = [{'path': f['path'], 'symbols': sorted(set(s['name'] for s in f['symbols']))} for f in files if f['path'] in changed and f['path'].endswith(('.ts', '.tsx'))]
    return {'schema_version': 1, 'status': 'candidate_only_unreviewed', 'fix_commit': fix_commit, 'buggy_parent': buggy, 'issue_url': issue_url, 'changed_typescript_paths': sorted(p for p in changed if p.endswith(('.ts', '.tsx'))), 'indexed_candidates': sorted(candidates, key=lambda c:c['path']), 'warning': 'Changed files and indexed symbols are NOT proof of a bug location. Human review required before scoring.'}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('allowed-root', 'checkout', 'index', 'fix-commit', 'issue-url', 'out'):
        ap.add_argument('--' + key, required=True)
    a = ap.parse_args()
    dest = Path(a.out)
    if dest.exists():
        raise DatasetError('Refusing to overwrite candidate report')
    result = discover(Path(a.allowed_root), a.checkout, a.index, a.fix_commit, a.issue_url)
    dest.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print('M07_PHASE4_CANDIDATES_ONLY_NOT_SCORED')
    print(json.dumps({'changed_ts_files':len(result['changed_typescript_paths']), 'indexed_candidate_files':len(result['indexed_candidates'])}))


if __name__ == '__main__':
    main()
