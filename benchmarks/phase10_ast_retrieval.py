"""Opt-in, AST-bounded two-stage benchmark retrieval; no use of gold labels in ranking.

Uses the exact pinned repository sources already SHA-verified by M07 load_cases.
Parses TypeScript with locally installed TypeScript compiler, without executing repo code.
"""
from __future__ import annotations
import argparse
import collections
import csv
import json
import math
import os
import subprocess
from pathlib import Path
from benchmarks.phase7_hybrid import terms
from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, FIELDS

SCRIPT = Path(__file__).resolve().parents[1] / 'apps' / 'web' / 'scripts' / 'm07_ast_spans.cjs'
MAX_SOURCE_BYTES = 1_048_576
MAX_BATCH_BYTES = 24_000_000


def ast_corpus(index: list[dict], checkout: Path, *, node: str = 'node') -> list[dict]:
    """Map AST spans to existing index entries (path, kind, name, line) deterministically."""
    requests = []
    total = 0
    for file in index:
        source = (checkout / file['path']).read_bytes()
        if len(source) > MAX_SOURCE_BYTES:
            raise DatasetError('AST source exceeds 1 MiB limit; refusing silent omission')
        total += len(source)
        if total > MAX_BATCH_BYTES:
            raise DatasetError('AST batch exceeds 24 MB; split repository before scoring')
        requests.append({'path':file['path'],'source':source.decode('utf-8-sig', 'replace')})
    try:
        # Force binary pipes: Windows text mode otherwise decodes UTF-8 Node output
        # with the active ANSI code page (often cp1252) in a reader thread.
        result = subprocess.run([node, str(SCRIPT)],
                                input=json.dumps(requests, ensure_ascii=False).encode('utf-8'),
                                capture_output=True, timeout=100, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DatasetError('TypeScript AST parser unavailable or timed out (install apps/web dependencies)') from exc
    if result.returncode:
        raise DatasetError('AST parser failed: ' + result.stderr.decode('utf-8', errors='replace').strip()[:300])
    try:
        docs = json.loads(result.stdout.decode('utf-8', errors='strict'))
    except (ValueError, UnicodeError) as exc:
        raise DatasetError('AST parser returned invalid UTF-8 JSON') from exc
    if not isinstance(docs,list) or len(docs)!=len(index):
        raise DatasetError('AST parser returned incomplete files')
    output = []
    for orig, doc in zip(index, docs):
        if doc.get('path') != orig['path']:
            raise DatasetError('AST parser changed file order')
        by_key = collections.defaultdict(list)
        for item in doc['symbols']:
            by_key[(item['name'],item['kind'],item['line'])].append(item)
        symbols = []
        for sym in orig['symbols']:
            key = (sym['name'],sym['kind'],sym['line'])
            if not by_key[key]:
                raise DatasetError('AST/index declaration mismatch: ' + orig['path'] + ':' + sym['name'])
            item = by_key[key].pop(0)
            symbols.append({'name':sym['name'],'kind':sym['kind'],'line':sym['line'],
                            'text_tokens':collections.Counter(terms(item['text']))})
        output.append({'path':orig['path'],'aliases':doc['aliases'],
                       'path_tokens':set(terms(orig['path'])),
                       'aliases_tokens':set(t for alias in doc['aliases'] for t in terms(alias)),
                       'source_tokens':collections.Counter(t for s in symbols for t in s['text_tokens']),
                       'symbols':symbols})
    return output


def rank_two_stage(corpus:list[dict], query:str, *, file_limit:int=12, result_limit:int=100) -> list[dict]:
    if not isinstance(query,str) or not query.strip() or len(query)>100:
        raise ValueError('Query must have 1-100 characters')
    if type(file_limit) is not int or not 1<=file_limit<=100 or type(result_limit) is not int or not 1<=result_limit<=100:
        raise ValueError('Invalid limits')
    qt=set(terms(query))
    if not qt:return []
    n=max(1,len(corpus))
    df=collections.Counter(t for d in corpus for t in (d['path_tokens'] | d['aliases_tokens'] | set(d['source_tokens'])))
    scored=[]
    for d in corpus:
        score=0.0
        for t in qt:
            freq=df[t]
            idf=math.log(1+(n-freq+0.5)/(freq+0.5)) if freq else 0
            if t in d['aliases_tokens']:score+=8.0*idf
            if t in d['path_tokens']:score+=2.0*idf
            count=d['source_tokens'][t]
            if count:score+=0.4*idf*count/(count+2)
        if score:scored.append((score,d))
    scored.sort(key=lambda x:(-x[0],x[1]['path']))
    candidates=[]
    for fscore,d in scored[:file_limit]:
        for s in d['symbols']:
            name_terms=set(terms(s['name']))
            local_score=sum(1.5 for t in qt if t in name_terms)
            local_score+=sum(0.6*min(1,s['text_tokens'][t]) for t in qt)
            # File selection first, then declaration-local discrimination. No gold labels.
            score=round(fscore+local_score,8)
            candidates.append({'path':d['path'],'name':s['name'],'kind':s['kind'],
                               'line':s['line'],'score':score})
    candidates.sort(key=lambda x:(-x['score'],x['path'],x['line'],x['name']))
    return candidates[:result_limit]


def evaluate(cases:list[dict], ctx:dict, root:Path):
    corpora={rid:ast_corpus(index,root/meta['checkout']) for rid,(meta,index) in ctx['repositories'].items()}
    rows=[]
    for c in cases:
        hits=rank_two_stage(corpora[c['repo']],c['query'])
        rank=next((i for i,h in enumerate(hits,1) if (h['path'],h['name'])==(c['expected_path'],c['expected_symbol'])),None)
        meta,_=ctx['repositories'][c['repo']]
        rows.append({'case_id':c['id'],'repository':c['repo'],'source_commit':meta['commit'],
                     'query':c['query'],'expected_path':c['expected_path'],'expected_symbol':c['expected_symbol'],
                     'rank':rank or '','hit_at_1':int(rank==1),'hit_at_3':int(rank is not None and rank<=3),
                     'reciprocal_rank':round(1/rank,6) if rank else 0.0,'source_evidence':c['evidence_url']})
    n=len(rows)
    return rows,{'dataset_sha256':ctx['dataset_sha256'],'case_count':n,
                 'hit_at_1':sum(r['hit_at_1'] for r in rows)/n,
                 'hit_at_3':sum(r['hit_at_3'] for r in rows)/n,
                 'mrr':round(sum(r['reciprocal_rank'] for r in rows)/n,6),
                 'benchmark_scope':'Opt-in AST-bounded two-stage lexical retrieval; not bug detection'}


def run(root:Path,dataset:Path,out:Path)->dict:
    root=root.resolve(strict=True);dataset=dataset.resolve(strict=True);out=out.resolve()
    if not dataset.is_relative_to(root) or not out.is_relative_to(root):
        raise DatasetError('Benchmark paths outside allowed root')
    if out.exists():raise DatasetError('Output already exists; preserve earlier evidence')
    cases,ctx=load_cases(dataset,root)
    before_rows,before=evaluate_real(cases,ctx)
    after_rows,after=evaluate(cases,ctx,root)
    result={'status':'M07_PHASE10_AST_TWO_STAGE_COMPARISON',
            'dataset_sha256':ctx['dataset_sha256'],
            'baseline_symbol_name':before,'opt_in_ast_two_stage':after,
            'delta':{k:round(after[k]-before[k],6) for k in ('hit_at_1','hit_at_3','mrr')},
            'limitations':'N=2, shared Zod fix, exploratory development set; full TypeScript AST spans, lexical two-stage ranking, not semantic reasoning or production search.'}
    out.mkdir(parents=True,exist_ok=False)
    for name,rows in [('baseline_rows.csv',before_rows),('ast_two_stage_rows.csv',after_rows)]:
        with (out/name).open('x',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--allowed-root',type=Path,required=True)
    a.add_argument('--dataset',type=Path,required=True)
    a.add_argument('--out',type=Path,required=True)
    args=a.parse_args()
    print(json.dumps(run(args.allowed_root,args.dataset,args.out),indent=2))
if __name__=='__main__':main()
