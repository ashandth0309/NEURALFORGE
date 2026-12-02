import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from benchmarks.phase7_hybrid import terms, rank_symbols, build_corpus, evaluate, run
from benchmarks.real_repo_benchmark import DatasetError, load_cases

class Phase7Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.checkout = self.root / 'demo'
        self.checkout.mkdir()
        (self.checkout/'src').mkdir()
        a = self.checkout/'src'/'lithuanian.ts'
        a.write_text('export const calculateLimits = () => "undefined number date";\n',encoding='utf-8')
        b = self.checkout/'src'/'other.ts'
        b.write_text('export const randomUtility = () => "other";\n',encoding='utf-8')
        subprocess.run(['git','init','-q',str(self.checkout)],check=True)
        subprocess.run(['git','-C',str(self.checkout),'add','.'],check=True)
        subprocess.run(['git','-C',str(self.checkout),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Initial'],check=True)
        sha=subprocess.check_output(['git','-C',str(self.checkout),'rev-parse','HEAD'],text=True).strip()
        self.index=[{'path':'src/lithuanian.ts','sha256':hashlib.sha256(a.read_bytes()).hexdigest(),'symbols':[{'name':'calculateLimits','kind':'variable','line':1}]},
                    {'path':'src/other.ts','sha256':hashlib.sha256(b.read_bytes()).hexdigest(),'symbols':[{'name':'randomUtility','kind':'variable','line':1}]}]
        (self.root/'index.json').write_text(json.dumps(self.index))
        self.dataset=self.root/'cases.json'
        self.dataset.write_text(json.dumps({'schema_version':2,'repositories':[{'id':'demo','checkout':'demo','commit':sha,'index':'index.json'}],
                           'cases':[{'id':'case','repo':'demo','query':'lithuanian undefined number limits','expected_path':'src/lithuanian.ts','expected_symbol':'calculateLimits','evidence_url':'https://example.org/issue'}]}))
    def test_tokenizes_camel_case(self):
        self.assertIn('limits',terms('calculateLimits'))
    def test_ranks_relevant_source(self):
        corpus=build_corpus(self.index,self.checkout)
        self.assertEqual(rank_symbols(corpus,'lithuanian undefined number limits')[0]['path'],'src/lithuanian.ts')
    def test_deterministic(self):
        corpus=build_corpus(self.index,self.checkout)
        self.assertEqual(rank_symbols(corpus,'lithuanian number'),rank_symbols(corpus,'lithuanian number'))
    def test_invalid_query(self):
        with self.assertRaises(ValueError): rank_symbols([], 'x'*101)
    def test_invalid_limit(self):
        with self.assertRaises(ValueError): rank_symbols([], 'ok', True)
    def test_changed_source_refused(self):
        (self.checkout/'src/lithuanian.ts').write_text('modified')
        with self.assertRaises(DatasetError): build_corpus(self.index,self.checkout)
    def test_successful_comparison(self):
        result=run(self.root,self.dataset,self.root/'phase7_results')
        self.assertEqual(result['baseline_symbol_name']['hit_at_1'],0)
        self.assertEqual(result['opt_in_source_aware']['hit_at_1'],1)
        self.assertTrue((self.root/'phase7_results/comparison.json').exists())
    def test_preserves_existing_result(self):
        out=self.root/'old';out.mkdir();(out/'marker').write_text('safe')
        with self.assertRaises(DatasetError):run(self.root,self.dataset,out)
        self.assertEqual((out/'marker').read_text(),'safe')
    def test_rejects_dataset_outside_root(self):
        outside=Path(self.temp.name).parent/'bad-dataset.json'
        with self.assertRaises((DatasetError,FileNotFoundError)):run(self.root,outside,self.root/'out')
    def test_rejects_dirty_repo(self):
        (self.checkout/'src/lithuanian.ts').write_text('modified')
        with self.assertRaises(DatasetError):run(self.root,self.dataset,self.root/'out')

if __name__ == '__main__': unittest.main()
