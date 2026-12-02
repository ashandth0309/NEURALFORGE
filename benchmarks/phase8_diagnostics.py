"""M07 Phase 8: read-only diagnostic of source-aware lexical retrieval.

No algorithm changes, ground-truth-based boosting, repository code execution,
network access, or overwrites. Label data is used ONLY after ranking for audit.
"""
from __future__ import annotations
import argparse
import collections
import csv
import json
import math
from pathlib import Path

from benchmarks.real_repo_benchmark import DatasetError, load_cases
from benchmarks.phase7_hybrid import build_corpus, terms, rank_symbols, MAX_RESULTS


def _rank_with_components(corpus: list[dict], query: str) -> list[dict]:
    """Mirror Phase 7 scoring, preserving the full ranking before top-100 truncation."""
    if not isinstance(query, str) or not query.strip() or len(query) > 100:
        raise ValueError('Query must contain 1-100 characters')
    q = set(terms(query))
    if not q:
        return []
    n = len(corpus)
    df = collections.Counter(t for doc in corpus for t in (set(doc['source_terms']) | set(doc['path_terms'])))
    rows = []
    for doc in corpus:
        path_tokens = sorted(q & set(doc['path_terms']))
        source_tokens = sorted(q & set(doc['source_terms']))
        path_score = sum(3 * math.log(1 + (n - df[t] + .5) / (df[t] + .5)) for t in path_tokens)
        source_score = sum(math.log(1 + (n - df[t] + .5) / (df[t] + .5)) *
                           doc['source_terms'][t] / (doc['source_terms'][t] + 4.0) for t in source_tokens)
        for sym in doc['symbols']:
            name_tokens = sorted(q & set(terms(sym['name'])))
            name_score = 6 * len(name_tokens) + (100 if sym['name'].casefold() == query.casefold().strip() else 0)
            score = round(name_score + path_score + source_score, 8)
            if score:
                rows.append({'path': doc['path'], 'name': sym['name'], 'kind': sym['kind'], 'line': sym['line'],
                             'score': score, 'name_score': round(name_score, 8),
                             'path_score': round(path_score, 8), 'source_score': round(source_score, 8),
                             'name_matches': name_tokens, 'path_matches': path_tokens,
                             'source_matches': source_tokens})
    rows.sort(key=lambda row: (-row['score'], row['path'], row['line'], row['name']))
    return rows


def diagnose(cases: list[dict], ctx: dict, root: Path, top: int = 10) -> list[dict]:
    if type(top) is not int or not 1 <= top <= 25:
        raise ValueError('Top must be 1-25')
    corpora = {}
    for repo_id, (meta, index) in ctx['repositories'].items():
        corpora[repo_id] = build_corpus(index, root / meta['checkout'])
    report = []
    for case in cases:
        corpus = corpora[case['repo']]
        ranked = _rank_with_components(corpus, case['query'])
        # Refuse a divergent diagnostic implementation instead of silently reporting false ranks.
        expected_top = rank_symbols(corpus, case['query'], limit=MAX_RESULTS)
        if [(x['path'], x['line'], x['name'], x['score']) for x in ranked[:MAX_RESULTS]] != [
            (x['path'], x['line'], x['name'], x['score']) for x in expected_top
        ]:
            raise RuntimeError('Diagnostic score differs from the existing Phase 7 ranker')
        all_symbols = [(doc['path'], sym['name']) for doc in corpus for sym in doc['symbols']]
        target = (case['expected_path'], case['expected_symbol'])
        target_positions = [i for i, row in enumerate(ranked, 1) if (row['path'], row['name']) == target]
        file_rows = [(i, row) for i, row in enumerate(ranked, 1) if row['path'] == case['expected_path']]
        target_rows = [row for row in ranked if (row['path'], row['name']) == target]
        target_score = target_rows[0] if target_rows else None
        report.append({
            'case_id': case['id'], 'query': case['query'], 'query_tokens': sorted(set(terms(case['query']))),
            'expected_path': case['expected_path'], 'expected_symbol': case['expected_symbol'],
            'target_exists_in_index': target in all_symbols,
            'target_scored': bool(target_rows),
            'target_rank_full': target_positions[0] if target_positions else None,
            'target_rank_within_top_100': target_positions[0] if target_positions and target_positions[0] <= MAX_RESULTS else None,
            'target_score_components': target_score and {k: target_score[k] for k in
                ('score','name_score','path_score','source_score','name_matches','path_matches','source_matches')},
            'expected_file_first_rank': file_rows[0][0] if file_rows else None,
            'expected_file_ranked_symbols': len(file_rows),
            'scored_candidates': len(ranked),
            'top_competitors': [{k: r[k] for k in ('path','name','kind','line','score','name_score',
                                                  'path_score','source_score','name_matches','path_matches','source_matches')}
                                for r in ranked[:top]],
        })
    return report


def run(root: Path, dataset: Path, out: Path, top: int = 10) -> dict:
    root = root.resolve(strict=True)
    dataset = dataset.resolve(strict=True)
    out = out.resolve()
    if not dataset.is_relative_to(root) or not out.is_relative_to(root):
        raise DatasetError('Dataset and output must be inside allowed root')
    if out.exists():
        raise DatasetError('Output already exists; preserve earlier diagnostics')
    cases, ctx = load_cases(dataset, root)
    details = diagnose(cases, ctx, root, top=top)
    result = {'status': 'M07_PHASE8_READ_ONLY_DIAGNOSTICS',
              'dataset_sha256': ctx['dataset_sha256'], 'case_count': len(details),
              'ranking_algorithm': 'UNCHANGED_PHASE7', 'result_limit': MAX_RESULTS,
              'cases': details,
              'limitations': 'Ground truth used for auditing ranks only; no ranking changes. Two Zod cases are not independent.'}
    out.mkdir(parents=True, exist_ok=False)
    (out/'diagnostics.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    with (out/'target_ranks.csv').open('x', encoding='utf-8', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=['case_id','target_exists_in_index','target_scored',
               'target_rank_full','target_rank_within_top_100','expected_file_first_rank',
               'expected_file_ranked_symbols','scored_candidates'])
        writer.writeheader()
        writer.writerows([{k: x.get(k) for k in writer.fieldnames} for x in details])
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--allowed-root', type=Path, required=True)
    ap.add_argument('--dataset', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--top', type=int, default=10)
    args = ap.parse_args()
    result = run(args.allowed_root, args.dataset, args.out, args.top)
    # Concise console output; detailed scores retained in diagnostics.json.
    print(json.dumps({'status':result['status'], 'dataset_sha256':result['dataset_sha256'],
        'cases':[{k:v for k,v in c.items() if k in ('case_id','target_exists_in_index',
        'target_scored','target_rank_full','target_rank_within_top_100','expected_file_first_rank',
        'scored_candidates')} for c in result['cases']]}, indent=2))

if __name__ == '__main__':
    main()
