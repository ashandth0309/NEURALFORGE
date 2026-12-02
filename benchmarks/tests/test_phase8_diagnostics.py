import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.phase8_diagnostics import _rank_with_components, diagnose, run
from benchmarks.phase7_hybrid import rank_symbols
from benchmarks.real_repo_benchmark import DatasetError
from benchmarks.tests.test_phase7_hybrid import Phase7Tests


class Phase8Tests(Phase7Tests):
    def test_full_rank_agrees_with_phase7(self):
        from benchmarks.phase7_hybrid import build_corpus
        corpus = build_corpus(self.index, self.checkout)
        diagnostic = _rank_with_components(corpus, 'lithuanian undefined number limits')
        self.assertEqual([(r['path'],r['name'],r['score']) for r in diagnostic],
                         [(r['path'],r['name'],r['score']) for r in rank_symbols(corpus,'lithuanian undefined number limits')])

    def test_target_rank_and_evidence(self):
        from benchmarks.real_repo_benchmark import load_cases
        cases, ctx = load_cases(self.dataset, self.root)
        report = diagnose(cases, ctx, self.root)
        self.assertTrue(report[0]['target_exists_in_index'])
        self.assertEqual(report[0]['target_rank_full'], 1)
        self.assertGreater(report[0]['target_score_components']['source_score'], 0)
        self.assertTrue(report[0]['top_competitors'])

    def test_missing_tokens_target_unscored(self):
        from benchmarks.real_repo_benchmark import load_cases
        d=json.loads(self.dataset.read_text()); d['cases'][0]['query']='completely unmatched'
        self.dataset.write_text(json.dumps(d))
        cases,ctx=load_cases(self.dataset,self.root)
        report=diagnose(cases,ctx,self.root)
        self.assertTrue(report[0]['target_exists_in_index'])
        self.assertFalse(report[0]['target_scored'])
        self.assertIsNone(report[0]['target_rank_full'])

    def test_no_overwrite(self):
        out=self.root/'existing';out.mkdir();(out/'keep').write_text('unchanged')
        with self.assertRaises(DatasetError):run(self.root,self.dataset,out)
        self.assertEqual((out/'keep').read_text(),'unchanged')

    def test_output_and_determinism(self):
        out=self.root/'report'
        result=run(self.root,self.dataset,out)
        self.assertEqual(result['status'],'M07_PHASE8_READ_ONLY_DIAGNOSTICS')
        self.assertEqual(result['cases'][0]['target_rank_full'],1)
        self.assertTrue((out/'target_ranks.csv').is_file())
        self.assertEqual(json.loads((out/'diagnostics.json').read_text())['dataset_sha256'],result['dataset_sha256'])
        from benchmarks.real_repo_benchmark import load_cases
        cases,ctx=load_cases(self.dataset,self.root)
        self.assertEqual(diagnose(cases,ctx,self.root),diagnose(cases,ctx,self.root))

    def test_rejects_bad_top(self):
        from benchmarks.real_repo_benchmark import load_cases
        cases,ctx=load_cases(self.dataset,self.root)
        for top in (0,26,True):
            with self.subTest(top=top),self.assertRaises(ValueError):
                diagnose(cases,ctx,self.root,top=top)

    def test_rejects_escape_and_changed_source(self):
        with self.assertRaises((DatasetError,FileNotFoundError)):
            run(self.root,self.dataset,self.root.parent/'elsewhere')
        (self.checkout/'src/lithuanian.ts').write_text('tampered',encoding='utf-8')
        with self.assertRaises(DatasetError):run(self.root,self.dataset,self.root/'report')

if __name__=='__main__':unittest.main()
