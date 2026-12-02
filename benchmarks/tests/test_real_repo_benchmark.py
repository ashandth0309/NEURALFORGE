import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from benchmarks.real_repo_benchmark import DatasetError, load_cases, evaluate_real, write_real

class RealRepoBenchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'tiny'
        self.repo.mkdir()
        subprocess.run(['git','init','-q',str(self.repo)], check=True, capture_output=True)
        (self.repo/'src').mkdir()
        src = self.repo/'src'/'logic.ts'
        src.write_text('export function calculateTotal(x: number) { return x + 1; }\n', encoding='utf-8')
        subprocess.run(['git','-C',str(self.repo),'add','src/logic.ts'], check=True, capture_output=True)
        subprocess.run(['git','-C',str(self.repo),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Add source'], check=True, capture_output=True)
        self.commit = subprocess.check_output(['git','-C',str(self.repo),'rev-parse','HEAD'], text=True).strip()
        self.index = self.root/'tiny_index.json'
        self.index.write_text(json.dumps([{'path':'src/logic.ts','sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'symbols':[{'name':'calculateTotal','kind':'function','line':1}]}]))
        self.dataset = self.root/'cases.json'
        self.data = {'schema_version':2,'repositories':[{'id':'tiny','checkout':'tiny','index':'tiny_index.json','commit':self.commit}], 'cases':[{'id':'test-1','repo':'tiny','query':'calculateTotal','expected_path':'src/logic.ts','expected_symbol':'calculateTotal','evidence_url':'https://example.org/issue/1'}]}
        self.save()
    def save(self): self.dataset.write_text(json.dumps(self.data), encoding='utf-8')
    def test_success_and_exports(self):
        cases,ctx=load_cases(self.dataset,self.root)
        rows,summary=evaluate_real(cases,ctx)
        self.assertEqual(summary['hit_at_1'],1)
        out=self.root/'results'
        write_real(rows,summary,out)
        for name in ['raw_results.csv','summary.json','chart.svg']: self.assertTrue((out/name).is_file())
        self.assertNotIn('<script', (out/'chart.svg').read_text())
    def test_wrong_commit_fails(self):
        self.data['repositories'][0]['commit']='0'*40;self.save()
        with self.assertRaises(DatasetError): load_cases(self.dataset,self.root)
    def test_dirty_tracked_file_fails(self):
        (self.repo/'src'/'logic.ts').write_text('export const wrong = true;')
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_stale_index_fails(self):
        self.index.write_text(self.index.read_text().replace('calculateTotal','calculateTota2'))
        self.data['cases'][0]['expected_symbol']='calculateTota2';self.save()
        cases,ctx=load_cases(self.dataset,self.root)
        self.assertEqual(evaluate_real(cases,ctx)[1]['hit_at_1'],0)
    def test_missing_expected_symbol_fails(self):
        self.data['cases'][0]['expected_symbol']='unknown';self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_parent_path_rejected(self):
        self.data['repositories'][0]['checkout']='../tiny';self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_path_symlink_rejected(self):
        self.data['cases'][0]['expected_path']='../bad.ts';self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_duplicate_id_fails(self):
        self.data['cases'].append(dict(self.data['cases'][0]));self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_unpinned_commit_fails(self):
        self.data['repositories'][0]['commit']='main';self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
    def test_no_evidence_fails(self):
        self.data['cases'][0].pop('evidence_url');self.save()
        with self.assertRaises(DatasetError):load_cases(self.dataset,self.root)
if __name__ == '__main__':unittest.main()
