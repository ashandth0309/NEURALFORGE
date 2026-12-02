import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from benchmarks.phase9_locality import localized_corpus,rank_local,run
from benchmarks.real_repo_benchmark import DatasetError

class Phase9Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.repo=self.root/'demo';(self.repo/'src').mkdir(parents=True)
        src=self.repo/'src'/'locale.ts'
        src.write_text('export const unrelatedDate = 10;\n'+('const x = 0;\n'*25)+'export function error() { return "undefined number"; }\n',encoding='utf8')
        other=self.repo/'src'/'date.test.ts';other.write_text('export const date = "number";\n',encoding='utf8')
        subprocess.run(['git','init','-q',str(self.repo)],check=True)
        subprocess.run(['git','-C',str(self.repo),'add','.'],check=True)
        subprocess.run(['git','-C',str(self.repo),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','init'],check=True)
        sha=subprocess.check_output(['git','-C',str(self.repo),'rev-parse','HEAD'],text=True).strip()
        self.index=[{'path':'src/locale.ts','sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                     'symbols':[{'name':'unrelatedDate','kind':'variable','line':1},{'name':'error','kind':'function','line':27}]},
                    {'path':'src/date.test.ts','sha256':hashlib.sha256(other.read_bytes()).hexdigest(),
                     'symbols':[{'name':'date','kind':'variable','line':1}]}]
        (self.root/'index.json').write_text(json.dumps(self.index),encoding='utf8')
        self.ds=self.root/'cases.json'
        self.ds.write_text(json.dumps({'schema_version':2,'repositories':[{'id':'demo','checkout':'demo','commit':sha,'index':'index.json'}],
                         'cases':[{'id':'case','repo':'demo','query':'undefined number','expected_path':'src/locale.ts','expected_symbol':'error','evidence_url':'https://example.org/bug'}]}),encoding='utf8')
    def test_local_window_not_whole_file(self):
        c=localized_corpus(self.index,self.repo)
        syms=c[0]['symbols']
        self.assertNotIn('undefined',syms[0]['context_terms'])
        self.assertIn('undefined',syms[1]['context_terms'])
    def test_rank_relevant_function(self):
        c=localized_corpus(self.index,self.repo)
        self.assertEqual(rank_local(c,'undefined number')[0]['name'],'error')
    def test_deterministic(self):
        c=localized_corpus(self.index,self.repo)
        self.assertEqual(rank_local(c,'undefined number'),rank_local(c,'undefined number'))
    def test_bad_limit(self):
        with self.assertRaises(ValueError):rank_local([],'test',True)
    def test_bad_query(self):
        with self.assertRaises(ValueError):rank_local([],'q'*101)
    def test_detect_modified_source(self):
        (self.repo/'src/locale.ts').write_text('modified',encoding='utf8')
        with self.assertRaises(DatasetError):localized_corpus(self.index,self.repo)
    def test_eval_and_preserve(self):
        out=self.root/'results';result=run(self.root,self.ds,out)
        self.assertEqual(result['opt_in_local_window']['hit_at_1'],1)
        self.assertEqual(result['baseline_symbol_name']['hit_at_1'],0)
        with self.assertRaises(DatasetError):run(self.root,self.ds,out)
        self.assertTrue((out/'comparison.json').exists())
    def test_reject_external_dataset(self):
        with self.assertRaises((DatasetError,FileNotFoundError)):
            run(self.root,self.root.parent/'not-here.json',self.root/'result')

if __name__=='__main__':unittest.main()
