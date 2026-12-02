"""Prepare independently reviewable Zod locale bug cases; never auto-approve.

Requires a clean checkout of the pinned fix's buggy parent, a matching TS index,
and pre-existing Phase 3 curation code. No target code is executed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmarks.phase3_curator import inspect_case
from benchmarks.real_repo_benchmark import DatasetError, _rel_dir

REPO = 'colinhacks/zod'
FIX = '4fb18a3eef81c50d77194607bcbc1e76a9a48487'
CASES = (
    ('zod-6655', 'https://github.com/colinhacks/zod/issues/6655', 'packages/zod/src/v4/locales/lt.ts'),
    ('zod-6656', 'https://github.com/colinhacks/zod/issues/6656', 'packages/zod/src/v4/locales/hy.ts'),
)


def prepare(allowed_root: Path, checkout: str, index: str, out: Path, symbol: str = 'error') -> list[Path]:
    """Produce pending review drafts atomically, refusing existing output files."""
    if not symbol or len(symbol) > 100:
        raise DatasetError('Invalid target symbol')
    root = allowed_root.resolve(strict=True)
    output = (root / _rel_dir(str(out).replace("\\", "/"))).resolve(strict=False)
    if not output.is_relative_to(root):
        raise DatasetError('Draft output must be within allowed root')
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise DatasetError('Draft output must be absent or empty')
    # Inspect *both* cases before writing either file, to avoid partial approval data.
    drafts = []
    for case_id, url, path in CASES:
        drafts.append((case_id, inspect_case(root, checkout, index, 'zod', case_id, FIX, url, symbol, path, symbol)))
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    for case_id, draft in drafts:
        dest = output / (case_id + '.review.json')
        with dest.open('x', encoding='utf-8') as f:
            json.dump(draft, f, indent=2, sort_keys=True)
            f.write('\n')
        paths.append(dest)
    return paths


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--allowed-root', type=Path, required=True)
    p.add_argument('--checkout', default='zod')
    p.add_argument('--index', default='zod_index.json')
    p.add_argument('--out', type=Path, default=Path('zod_reviews'))
    p.add_argument('--symbol', default='error', help='Candidate symbol; verify it in buggy checkout index')
    a = p.parse_args()
    paths = prepare(a.allowed_root, a.checkout, a.index, a.out, a.symbol)
    print(json.dumps({'status': 'pending_human_review_not_scored', 'fix_commit': FIX, 'drafts': [str(x) for x in paths]}, indent=2))


if __name__ == '__main__':
    main()
