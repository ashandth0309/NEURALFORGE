"""Preregistered M07 validation using two external TypeScript repositories.

Never clones, runs target code, or changes existing benchmark outputs.
"""
import argparse
import csv
import json
import subprocess
from pathlib import Path
from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, FIELDS
from benchmarks.phase10_ast_retrieval import evaluate as evaluate_ast

CASES = (
    dict(id='zustand-3583',repo='zustand',fix='e33b194cb216f400bd5a54f8e428103d449b1c64',
         evidence_url='https://github.com/pmndrs/zustand/pull/3583',
         expected_path='src/middleware/persist.ts',expected_symbol='persistImpl',
         query='persist migration fails when storage returns promise like thenable'),
    dict(id='jotai-3403',repo='jotai',fix='6d1093bd200be6aa05976a85287bd3f3b9b98f3f',
         evidence_url='https://github.com/pmndrs/jotai/pull/3403',
         expected_path='src/react/useAtomValueRaw.ts',expected_symbol='createState',
         query='hidden React Activity component misses updated atom value after resubscribe'),
)

def git(path,*args):
    try:
        p=subprocess.run(['git','-C',str(path),*args],capture_output=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as e:
        raise DatasetError('Cannot inspect Git repository') from e
    if p.returncode:
        raise DatasetError('Git inspection failed: '+p.stderr.decode('utf-8','replace')[:200])
    return p.stdout.decode('utf-8','replace').strip()

def inside(path,root):
    p=path.resolve()
    if not p.is_relative_to(root):raise DatasetError('Path outside allowed root')
    return p

def prepare(root,dataset):
    root=root.resolve(strict=True);dataset=inside(dataset,root)
    if dataset.exists():raise DatasetError('Dataset already exists; preserve it')
    audit=[];data={'schema_version':2,'repositories':[],'cases':[]}
    for case in CASES:
        checkout=inside(root/case['repo'],root)
        if not checkout.is_dir():raise DatasetError('Clone missing: '+case['repo'])
        if git(checkout,'status','--porcelain','--untracked-files=no'):
            raise DatasetError('Dirty tracked files: '+case['repo'])
        fix=git(checkout,'rev-parse','--verify',case['fix']+'^{commit}')
        parents=git(checkout,'rev-list','--parents','-n','1',fix).split()
        if fix!=case['fix'] or len(parents)!=2:raise DatasetError('Unexpected fix commit')
        parent=parents[1]
        if git(checkout,'rev-parse','HEAD')!=parent:
            raise DatasetError('Checkout must be buggy parent: '+case['repo']+' '+parent)
        changed=git(checkout,'diff','--name-only',parent,fix,'--',case['expected_path']).splitlines()
        if changed!=[case['expected_path']]:raise DatasetError('Fix does not touch labeled file')
        index_path=inside(root/(case['repo']+'_index.json'),root)
        indexed=json.loads(index_path.read_text(encoding='utf-8'))
        if not any(f['path']==case['expected_path'] and any(s['name']==case['expected_symbol'] for s in f['symbols']) for f in indexed):
            raise DatasetError('Labeled symbol absent from index: '+case['id'])
        data['repositories'].append({'id':case['repo'],'checkout':case['repo'],
                                     'commit':parent,'index':case['repo']+'_index.json'})
        data['cases'].append({k:case[k] for k in ('id','repo','query','expected_path','expected_symbol','evidence_url')})
        audit.append({'id':case['id'],'fix':fix,'buggy_parent':parent,'changed_path':case['expected_path'],
                      'symbol':case['expected_symbol'],'evidence':case['evidence_url'],
                      'status':'DIFF_AND_INDEX_CONFIRMED_NOT_RUNTIME_REPRODUCED'})
    tmp=dataset.with_suffix('.pending.json')
    if tmp.exists():raise DatasetError('Pending dataset exists')
    try:
        tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        load_cases(tmp,root)
        tmp.rename(dataset)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    evidence=dataset.with_name(dataset.stem+'_evidence.json')
    if evidence.exists():raise DatasetError('Evidence file exists')
    evidence.write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    return {'status':'M07_PHASE11_CASES_PREPARED','cases':len(CASES),'dataset':str(dataset),
            'warning':'Scores not measured; runtime bug reproduction not performed'}

def score(root,dataset,out):
    root=root.resolve(strict=True);dataset=dataset.resolve(strict=True);out=inside(out,root)
    if not dataset.is_relative_to(root) or out.exists():raise DatasetError('Unsafe input or output exists')
    cases,ctx=load_cases(dataset,root)
    if {c['id'] for c in cases}!={c['id'] for c in CASES} or len(cases)!=len(CASES):
        raise DatasetError('Unexpected held-out cases')
    for c in cases:
        expected=next(x for x in CASES if x['id']==c['id'])
        if any(c[k]!=expected[k] for k in ('repo','query','expected_path','expected_symbol','evidence_url')):
            raise DatasetError('Frozen case modified')
    oldrows,old=evaluate_real(cases,ctx)
    newrows,new=evaluate_ast(cases,ctx,root)
    summary={'status':'M07_PHASE11_EXTERNAL_COMPARISON','dataset_sha256':ctx['dataset_sha256'],
             'baseline_symbol_name':old,'opt_in_ast_two_stage':new,
             'delta':{k:round(new[k]-old[k],6) for k in ('hit_at_1','hit_at_3','mrr')},
             'limitations':'N=2, externally sourced curated fixes, no runtime reproduction. Not population-level accuracy. Unchanged Phase10 ranker.'}
    out.mkdir(parents=True,exist_ok=False)
    for name,rows in [('baseline_rows.csv',oldrows),('ast_two_stage_rows.csv',newrows)]:
        with (out/name).open('x',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    (out/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','score'])
    p.add_argument('--allowed-root',type=Path,required=True)
    p.add_argument('--dataset',type=Path,default=Path('C:/NF_BENCH/m07_phase11_holdout.json'))
    p.add_argument('--out',type=Path,default=Path('C:/NF_BENCH/m07_phase11_results'))
    a=p.parse_args();print(json.dumps((prepare(a.allowed_root,a.dataset) if a.action=='prepare' else score(a.allowed_root,a.dataset,a.out)),indent=2))
if __name__=='__main__':main()
