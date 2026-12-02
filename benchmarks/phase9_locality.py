"""M07 Phase 9: opt-in declaration-local lexical ranking (no label leakage).

Ranking uses query text, verified source at pinned revision, and indexed symbols.
It never consults expected_paths, issue URLs, fix commits, or review labels to rank.
The declared start line and a fixed local line window are only an approximate
lexical context, not reliable AST function boundaries.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
from benchmarks.phase7_hybrid import build_corpus, terms, MAX_RESULTS, MAX_SOURCE_BYTES
from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, FIELDS

WINDOW_LINES = 18

def localized_corpus(index: list[dict], checkout: Path) -> list[dict]:
    """Build trustworthy local windows from the same pinned, SHA-verified index."""
    base = build_corpus(index, checkout)
    root = checkout.resolve(strict=True)
    result = []
    for doc in base:
        source = (root / doc['path']).resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            raise DatasetError('Unsafe source path')
        payload = source.read_bytes()
        original = next(f for f in index if f['path'] == doc['path'])
        if hashlib.sha256(payload).hexdigest() != original['sha256']:
            raise DatasetError('Indexed source hash mismatch')
        if len(payload) > MAX_SOURCE_BYTES:
            lines = []
        else:
            lines = payload.decode('utf-8', 'replace').splitlines()
        symbols = []
        for sym in doc['symbols']:
            start = sym['line'] - 1
            # Never score unrelated whole-file text for this symbol.
            window = '\n'.join(lines[start:start+WINDOW_LINES]) if start < len(lines) else ''
            symbols.append({**sym, 'context_terms': collections.Counter(terms(window))})
        result.append({'path':doc['path'],'path_terms':doc['path_terms'],'symbols':symbols})
    return result

def rank_local(corpus: list[dict], query: str, limit: int = MAX_RESULTS) -> list[dict]:
    if not isinstance(query,str) or not query.strip() or len(query)>100:
        raise ValueError('Query must be 1-100 characters')
    if type(limit) is not int or not 1<=limit<=MAX_RESULTS:
        raise ValueError('Limit must be 1-100')
    qt=set(terms(query))
    if not qt:
        return []
    candidates=[(d,s) for d in corpus for s in d['symbols']]
    n=len(candidates)
    df=collections.Counter(t for d,s in candidates for t in (set(terms(s['name'])) | set(d['path_terms']) | set(s['context_terms'])))
    rows=[]
    for d,s in candidates:
        name_tokens=set(terms(s['name']))
        path_tokens=set(d['path_terms'])
        context=s['context_terms']
        name_score=path_score=context_score=0.0
        for token in qt:
            freq=df[token]
            idf=math.log(1+(n-freq+0.5)/(freq+0.5)) if freq else 0.0
            if token in name_tokens: name_score+=2.25*idf
            if token in path_tokens: path_score+=0.85*idf
            if token in context: context_score+=idf*context[token]/(context[token]+1.8)
        if s['name'].casefold()==query.casefold().strip():
            name_score+=30
        score=round(name_score+path_score+context_score,8)
        if score:
            rows.append({'path':d['path'],'name':s['name'],'kind':s['kind'],'line':s['line'],'score':score})
    rows.sort(key=lambda x:(-x['score'],x['path'],x['line'],x['name']))
    return rows[:limit]

def evaluate(cases:list[dict],ctx:dict,root:Path)->tuple[list[dict],dict]:
    corpora={rid:localized_corpus(index,root/meta['checkout']) for rid,(meta,index) in ctx['repositories'].items()}
    rows=[]
    for c in cases:
        ranked=rank_local(corpora[c['repo']],c['query'])
        rank=next((i for i,h in enumerate(ranked,1) if (h['path'],h['name'])==(c['expected_path'],c['expected_symbol'])),None)
        meta,_=ctx['repositories'][c['repo']]
        rows.append({'case_id':c['id'],'repository':c['repo'],'source_commit':meta['commit'],'query':c['query'],
                     'expected_path':c['expected_path'],'expected_symbol':c['expected_symbol'],
                     'rank':rank or '','hit_at_1':int(rank==1),'hit_at_3':int(rank is not None and rank<=3),
                     'reciprocal_rank':round(1/rank,6) if rank else 0.0,'source_evidence':c['evidence_url']})
    n=len(rows)
    return rows,{'dataset_sha256':ctx['dataset_sha256'],'case_count':n,'hit_at_1':sum(r['hit_at_1'] for r in rows)/n,
                 'hit_at_3':sum(r['hit_at_3'] for r in rows)/n,'mrr':round(sum(r['reciprocal_rank'] for r in rows)/n,6),
                 'benchmark_scope':'Opt-in declaration-window lexical retrieval; pinned real source, no model semantics or bug detection'}

def run(root:Path,dataset:Path,out:Path)->dict:
    root=root.resolve(strict=True);dataset=dataset.resolve(strict=True);out=out.resolve()
    if not dataset.is_relative_to(root) or not out.is_relative_to(root):
        raise DatasetError('Paths must remain inside allowed root')
    if out.exists():raise DatasetError('Output already exists; cannot overwrite benchmark evidence')
    cases,ctx=load_cases(dataset,root)
    baseline_rows,baseline=evaluate_real(cases,ctx)
    local_rows,local=evaluate(cases,ctx,root)
    result={'status':'M07_PHASE9_PINNED_LOCALITY_COMPARISON','dataset_sha256':ctx['dataset_sha256'],
            'baseline_symbol_name':baseline,'opt_in_local_window':local,
            'delta':{k:round(local[k]-baseline[k],6) for k in ('hit_at_1','hit_at_3','mrr')},
            'limitations':'Two non-independent reviewed Zod bugs; 18-line windows approximate symbols, not AST spans. Do not claim generalization or production improvement.'}
    out.mkdir(parents=True,exist_ok=False)
    for fname,rows in [('baseline_rows.csv',baseline_rows),('local_window_rows.csv',local_rows)]:
        with (out/fname).open('x',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--allowed-root',type=Path,required=True)
    ap.add_argument('--dataset',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    print(json.dumps(run(a.allowed_root,a.dataset,a.out),indent=2))
if __name__=='__main__':main()
