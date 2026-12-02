"""M07 Phase 7 opt-in, deterministic source-aware benchmark ranking.

Uses only the already verified pinned checkout, index, and user query. Never reads
fix commits, issue descriptions, gold labels or benchmark expected paths for scoring.
Does not change production search_symbols() or execute target code.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import math
import re
from pathlib import Path

from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, FIELDS
from services.indexer.retrieval import validate_index

TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9]*")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
STOP = frozenset('the a an and or of in at to for from with by as is are was were be been not when than then its it this that on into between instead values value message messages bug error errors issue validation displays display expected actual incorrectly incorrect'.split())
MAX_SOURCE_BYTES = 512_000
MAX_RESULTS = 100


def terms(text: str) -> list[str]:
    """Simple general-purpose normalized lexical tokens, no bug-specific aliases."""
    raw = CAMEL.sub(' ', text.replace('_', ' ').replace('-', ' '))
    return [t for t in (m.group().lower() for m in TOKEN.finditer(raw)) if len(t) >= 2 and t not in STOP]


def build_corpus(index: list[dict], checkout: Path) -> list[dict]:
    validate_index(index)
    root = checkout.resolve(strict=True)
    result = []
    for f in index:
        src = (root / f['path']).resolve(strict=True)
        if not src.is_relative_to(root) or src.is_symlink() or not src.is_file():
            raise DatasetError('Unsafe indexed source location')
        raw = src.read_bytes()
        if len(raw) > MAX_SOURCE_BYTES:
            # File is still indexed and verified upstream, but content is not scanned.
            content = ''
        else:
            if hashlib.sha256(raw).hexdigest() != f['sha256']:
                raise DatasetError('Source changed since the pinned index was generated')
            content = raw.decode('utf-8', 'replace')
        result.append({'path': f['path'], 'symbols': f['symbols'],
                       'path_terms': collections.Counter(terms(f['path'])),
                       'source_terms': collections.Counter(terms(content))})
    return result


def rank_symbols(corpus: list[dict], query: str, limit: int = MAX_RESULTS) -> list[dict]:
    if not isinstance(query, str) or not query.strip() or len(query) > 100:
        raise ValueError('Query must contain 1-100 characters')
    if type(limit) is not int or not 1 <= limit <= MAX_RESULTS:
        raise ValueError('Result limit must be 1-100')
    qt = set(terms(query))
    if not qt:
        return []
    doc_count = len(corpus)
    df = collections.Counter(t for doc in corpus for t in (set(doc['source_terms']) | set(doc['path_terms'])))
    ranked = []
    for doc in corpus:
        path_score = 0.0
        source_score = 0.0
        for t in qt:
            idf = math.log(1 + (doc_count - df[t] + 0.5) / (df[t] + 0.5)) if df[t] else 0.0
            path_score += (3.0 * idf) if t in doc['path_terms'] else 0.0
            freq = doc['source_terms'].get(t, 0)
            source_score += idf * (freq / (freq + 4.0)) if freq else 0.0
        for sym in doc['symbols']:
            name = sym['name']
            nt = set(terms(name))
            name_score = 6.0 * sum(1 for t in qt if t in nt)
            if name.casefold() == query.casefold().strip():
                name_score += 100.0
            total = round(name_score + path_score + source_score, 8)
            if total:
                ranked.append({'path': doc['path'], 'name': name, 'kind': sym['kind'],
                               'line': sym['line'], 'score': total})
    ranked.sort(key=lambda m: (-m['score'], m['path'], m['line'], m['name']))
    return ranked[:limit]


def evaluate(cases: list[dict], context: dict, root: Path) -> tuple[list[dict], dict]:
    corpora = {}
    for rid, (meta, index) in context['repositories'].items():
        corpora[rid] = build_corpus(index, root / meta['checkout'])
    rows = []
    for c in cases:
        hits = rank_symbols(corpora[c['repo']], c['query'])
        rank = next((i for i, h in enumerate(hits, 1) if h['path'] == c['expected_path'] and h['name'] == c['expected_symbol']), None)
        meta, _ = context['repositories'][c['repo']]
        rows.append({'case_id': c['id'], 'repository': c['repo'], 'source_commit': meta['commit'],
                     'query': c['query'], 'expected_path': c['expected_path'], 'expected_symbol': c['expected_symbol'],
                     'rank': rank or '', 'hit_at_1': int(rank == 1), 'hit_at_3': int(rank is not None and rank <= 3),
                     'reciprocal_rank': round(1/rank, 6) if rank else 0.0, 'source_evidence': c['evidence_url']})
    n = len(rows)
    return rows, {'dataset_sha256': context['dataset_sha256'], 'case_count': n,
                  'hit_at_1': sum(r['hit_at_1'] for r in rows)/n,
                  'hit_at_3': sum(r['hit_at_3'] for r in rows)/n,
                  'mrr': round(sum(r['reciprocal_rank'] for r in rows)/n, 6),
                  'benchmark_scope': 'Opt-in lexical source/path/symbol retrieval on pinned, curator-reviewed source. Not semantic bug detection.'}


def run(root: Path, dataset: Path, out: Path) -> dict:
    root = root.resolve(strict=True)
    dataset = dataset.resolve(strict=True)
    out = out.resolve()
    if not dataset.is_relative_to(root) or not out.is_relative_to(root):
        raise DatasetError('Input and output must be inside the allowed benchmark root')
    if out.exists():
        raise DatasetError('Output exists: preserve previous benchmark results')
    cases, ctx = load_cases(dataset, root)  # verifies pinned Git head, clean files, source hashes and labels
    old_rows, old = evaluate_real(cases, ctx)
    new_rows, new = evaluate(cases, ctx, root)
    result = {'status': 'M07_PHASE7_PINNED_RETRIEVAL_COMPARISON',
              'dataset_sha256': ctx['dataset_sha256'],
              'baseline_symbol_name': old, 'opt_in_source_aware': new,
              'delta': {k: round(new[k] - old[k], 6) for k in ('hit_at_1', 'hit_at_3', 'mrr')},
              'limitations': 'Two curated Zod cases share one fix; do not generalize. Ranking reads source text and paths, not model semantics. Production retrieval remains unchanged.'}
    out.mkdir(parents=True, exist_ok=False)
    for fname, rows in [('baseline_rows.csv', old_rows), ('source_aware_rows.csv', new_rows)]:
        with (out / fname).open('x', encoding='utf-8', newline='') as fp:
            writer = csv.DictWriter(fp, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    (out / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--allowed-root', type=Path, required=True)
    ap.add_argument('--dataset', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(run(a.allowed_root, a.dataset, a.out), indent=2))

if __name__ == '__main__':
    main()
